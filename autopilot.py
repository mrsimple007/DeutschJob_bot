"""Auto mode: scheduled scan (find -> filter -> letter -> queue), send worker, admin digest."""
import asyncio, html, random
from datetime import datetime, timedelta, timezone

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
import sheets
import db, mailer
from db import arun
from jobs import is_bad_email
import sites, sources
import i18n
from i18n import t
from llm import write_letter_sync, letter_lang, LETTER_LANGS
from letters import job_url
from matching import quick_info
from config import (TZ, WORK_START, WORK_END, CANCEL_WINDOW_MIN, JITTER_MAX_MIN, SEND_BATCH,
                    SEND_GAP, EMPLOYER_COOLDOWN_DAYS, DRY_RUN, ALLOW_SHARED_SENDER, ADMIN_IDS,
                    TEST_PROFILE_IDS, WEBFILL_PER_SCAN, log)

_web_tasks: set = set()                  # background website-form runs (kept referenced until done)

esc = lambda x: html.escape(str(x if x is not None else ""))


def who_tag(u) -> str:
    """'👤 Name' line so the owner of several profiles knows which candidate a message is about."""
    return f"👤 <b>{esc(db.profile_name(u))}</b>\n"


def job_line(job: dict, letter, ui=None) -> str:
    """'🔗 Job ad · 🇬🇧 English letter' line for Telegram messages (HTML), in the interface language `ui`."""
    code = (letter or {}).get("lang") or "de"
    return (f'🔗 <a href="{esc(job_url(job))}">{t(ui, "job_ad")}</a> · '
            f'{i18n.letter_label(code if code in LETTER_LANGS else "de", ui)} {t(ui, "letter_word")}')


def cb(action: str, refnr: str, pid: int) -> str:
    """Callback data carrying the profile id (Telegram limit 64 bytes; old format as fallback)."""
    s = f"{action}:{refnr}@{pid}"
    return s if len(s.encode()) <= 64 else f"{action}:{refnr}"


def in_work_window() -> bool:
    now = datetime.now(TZ)
    return now.weekday() < 5 and WORK_START <= now.hour < WORK_END


async def notify_admins(ctx, text: str):
    for aid in ADMIN_IDS:
        try:
            await ctx.bot.send_message(aid, text, parse_mode="HTML")
        except Exception:
            log.warning("[admin] could not notify %s", aid)


# ------------------------------------------------------------------ scan
async def scan_all(ctx: ContextTypes.DEFAULT_TYPE):
    users = await arun(db.list_auto_users)
    log.info("[auto] scan_all: %d user(s) with auto mode", len(users))
    for u in users:
        try:
            await scan_user(ctx, u)
        except Exception:
            log.exception("[auto] scan failed for user %s", u["tg_id"])


async def scan_user(ctx: ContextTypes.DEFAULT_TYPE, u: dict, immediate: bool = False) -> dict:
    uid, profile = u["tg_id"], u["profile"]
    st = dict(total=0, known=0, no_email=0, link_only=0, cooldown=0, letter_failed=0, queued=0, web=0, note="",
              countries=sources.countries(u), by={})
    web_cands = []                                    # no email, but an application page on the web
    queued_refs = []
    if not (db.has_sender(u) or DRY_RUN or ALLOW_SHARED_SENDER):
        st["note"] = "no sender connected"
        return st
    remaining = u["daily_limit"] - await arun(db.count_auto_today, uid)
    if remaining <= 0:
        st["note"] = "daily limit reached"
        return st

    jobs = await sources.find_for_user(u)      # Bundesagentur (+ Arbeitnow, link-only) and/or NAV Norway
    known = set(await arun(db.known_refnrs, uid))
    bounced = await arun(db.bad_emails)              # addresses that bounced before (reply tracking)
    st["total"] = len(jobs)
    cands = []
    for j in jobs:
        by = st["by"].setdefault(j.get("country") or "de", {"found": 0, "with_email": 0, "queued": 0})
        by["found"] += 1
        if j.get("source") == "arbeitnow":           # no email: only the website form route
            st["link_only"] += 1
            if j["refnr"] not in known and j.get("url"):
                quick_info(profile, j)
                web_cands.append(j)
            continue
        if j["refnr"] in known:
            st["known"] += 1
            continue
        if not j.get("email") or is_bad_email(j["email"]) or j["email"].lower() in bounced:
            st["no_email"] += 1
            quick_info(profile, j)                    # web route checked later (webfill_bot.apply_url)
            web_cands.append(j)
            continue
        by["with_email"] += 1
        quick_info(profile, j)          # only used for sorting
        cands.append(j)
    cands.sort(key=lambda j: j["score"], reverse=True)

    log.info("[auto] user %s funnel: %s", uid, st)

    recent = await arun(db.recent_employers, uid, EMPLOYER_COOLDOWN_DAYS)
    for job in cands:
        if remaining <= 0:
            break
        ekey = db.employer_key(job["employer"])
        if ekey in recent:
            st["cooldown"] += 1
            continue
        try:
            letter = await asyncio.to_thread(write_letter_sync, profile, job, u.get("note"), None, letter_lang(u))
        except Exception:
            log.exception("[auto] letter failed for %s", job["refnr"])
            st["letter_failed"] += 1
            continue
        delay = timedelta(0) if immediate else timedelta(
            minutes=CANCEL_WINDOW_MIN + random.uniform(0, JITTER_MAX_MIN))
        send_after = datetime.now(timezone.utc) + delay
        row = await arun(db.insert_queued, uid, job, letter, send_after)
        if not row:
            continue
        remaining -= 1
        recent.add(ekey)                        # one application per employer per scan, too
        st["queued"] += 1
        st["by"][job.get("country") or "de"]["queued"] += 1
        queued_refs.append(job["refnr"])
        sheets.fire(uid, job["refnr"])
        await notify_queued(ctx, u, job, letter, send_after)
    st["refnrs"] = queued_refs
    # website application forms (pilot, webfill_bot.allowed): in the work window or on ⚡ Run now
    if remaining > 0 and web_cands and (immediate or in_work_window()):
        import webfill_bot                            # imported here: only needed when there are website jobs
        target = min(remaining, WEBFILL_PER_SCAN)          # forms to fill; more sites are tried (many block)
        if webfill_bot.allowed(u) and target > 0:
            web_cands = [j for j in web_cands if webfill_bot.apply_url(j)]   # BA page only = needs a BA login
            web_cands.sort(key=lambda j: j["score"], reverse=True)
            one_each = []
            for job in web_cands:
                ekey = db.employer_key(job["employer"])
                if ekey in recent:
                    continue
                recent.add(ekey)
                one_each.append(job)
            await sites.load()
            picked, dropped = webfill_bot.pick(one_each, target)     # skips sites that keep blocking
            st["web_known_bad"] = sum(dropped.values())
            if picked:
                st["web"] = target
                t = asyncio.get_running_loop().create_task(webfill_bot.auto_run(ctx.bot, u, picked, target=target))
                _web_tasks.add(t)
                t.add_done_callback(_web_tasks.discard)
    return st

async def notify_queued(ctx, u, job, letter, send_after):
    uid = u["tg_id"]
    when = send_after.astimezone(TZ).strftime("%H:%M")
    ui = i18n.of(u)
    text = (f"{who_tag(u)}{t(ui, 'nt.queued')}\n{esc(job['title'])} · {esc(job['employer'])}\n"
            f"{job_line(job, letter, ui)}\n"
            f"{t(ui, 'nt.when', when=when, start=WORK_START, end=WORK_END)}\n\n"
            f"<b>{esc(letter['subject'])}</b>\n\n{esc(letter['body'])}"
            + (f"\n\n{t(ui, 'nt.email_text')}\n{esc(letter['email'])}" if letter.get("email") else ""))
    kb = InlineKeyboardMarkup([[InlineKeyboardButton(t(ui, "dr.btn_cancel"),
                                                     callback_data=cb("cancel", job["refnr"], uid))]])
    try:
        await ctx.bot.send_message(db.chat_id(u), text[:4000], parse_mode="HTML", reply_markup=kb,
                                   disable_web_page_preview=True)
    except Exception:
        log.exception("[auto] could not notify user %s", uid)

import smtplib

RETRY_DELAY_MIN = 15
MAX_RETRIES = 6                      # ~1.5 h of outage before giving up
_retries: dict = {}                  # app_id -> attempts (in memory, resets on restart; fine)


def is_transient(e: Exception) -> bool:
    """Network down, DNS, timeout, dropped connection. NOT auth errors or refused recipients."""
    if isinstance(e, (smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError, TimeoutError)):
        return True
    return isinstance(e, OSError) and not isinstance(e, smtplib.SMTPException)


async def requeue(row: dict, err) -> bool:
    when = datetime.now(timezone.utc) + timedelta(minutes=RETRY_DELAY_MIN + random.uniform(0, 5))
    return await arun(db.set_status, row["tg_id"], row["refnr"], "queued", ["sending"],
                      error=str(err)[:500], send_after=when.isoformat())


async def send_now(ctx: ContextTypes.DEFAULT_TYPE, uid: int, refnrs: list) -> int:
    """Run now: send ONLY this user's just-queued applications, immediately, at any hour.
    Each row is claimed queued -> sending first, so a cancel or the regular worker can't double-send."""
    sent = 0
    for refnr in refnrs:
        rows = await arun(db.set_status, uid, refnr, "sending", ["queued"])
        if not rows:
            continue                     # cancelled, or already picked up by send_due
        if sent:
            await asyncio.sleep(random.uniform(*SEND_GAP))
        result = await send_one(ctx, rows[0])
        if result == "transient":
            break                        # network down: the rest stay queued for the regular worker
        sent += result == "ok"
    return sent


async def send_due(ctx: ContextTypes.DEFAULT_TYPE):
    if not in_work_window():
        return
    rows = await arun(db.claim_due, SEND_BATCH)
    for i, row in enumerate(rows):
        if i:
            await asyncio.sleep(random.uniform(*SEND_GAP))
        if await send_one(ctx, row) == "transient":
            # network is down: put the rest of the claimed batch back instead of failing them
            for rest in rows[i + 1:]:
                await requeue(rest, "network unavailable, batch postponed")
            break


async def send_one(ctx, row: dict) -> str:
    """Returns 'ok', 'transient' or 'failed'."""
    uid, refnr, app_id = row["tg_id"], row["refnr"], row["id"]
    who = "?"
    delivered = False
    user = None
    job = {"refnr": refnr}                                   # replaced by the stored job below (for the link)
    try:
        user = await arun(db.get_user, uid)
        if not user or not user.get("profile") or not user.get("cv_path"):
            raise RuntimeError("user, profile or CV missing")
        who = (user["profile"].get("full_name") or str(uid))
        job = (await arun(db.get_job, refnr)) or {"refnr": refnr, "title": row["title"],
                                                  "employer": row["employer"]}
        job["email"] = row["to_email"]
        files = await asyncio.to_thread(mailer.application_files, user, job, row["letter"])
        sent_to, msg_id = await asyncio.to_thread(mailer.send, user, job, row["letter"], files)
        delivered = True                                     # mail is out; never retry after this point
        await arun(db.mark_sent, app_id, row["to_email"], msg_id)
        sheets.fire(uid, refnr)
        _retries.pop(app_id, None)
        ui = i18n.of(user)
        extra = t(ui, "dr.dry") if DRY_RUN else ""
        msg = (t(ui, "nt.sent", job=f"{esc(row['title'])} · {esc(row['employer'])}") + f"\n→ {esc(sent_to)}{extra}\n"
               f"{job_line(job, row.get('letter'), ui)}")
        status = "ok"
    except Exception as e:
        n = _retries.get(app_id, 0) + 1
        if not delivered and is_transient(e) and n <= MAX_RETRIES:
            _retries[app_id] = n
            log.warning("[auto] transient error for application %s (attempt %d/%d): %r -> requeued",
                        app_id, n, MAX_RETRIES, e)
            if await requeue(row, e):
                return "transient"                           # silent: no user/admin spam
        log.exception("[auto] send failed for application %s", app_id)
        _retries.pop(app_id, None)
        ui = i18n.of(user)
        if delivered:   # mail went out but DB update failed: don't mark failed (would invite a resend)
            msg = (t(ui, "nt.sent", job=f"{esc(row['title'])} · {esc(row['employer'])}") + "\n"
                   f"{job_line(job, row.get('letter'), ui)}")
            status = "ok"
        else:
            await arun(db.mark_failed, app_id, str(e))
            msg = (t(ui, "nt.failed", job=f"{esc(row['title'])} · {esc(row['employer'])}")
                   + f"\n{esc(str(e)[:200])}\n{job_line(job, row.get('letter'), ui)}")
            if uid not in TEST_PROFILE_IDS:                  # test profiles: owner's chat only
                await notify_admins(ctx, f"⚠️ <b>Send failed</b> for {esc(who)} ({uid})\n"
                                         f"{esc(row['title'])} · {esc(row['employer'])}\n{esc(str(e)[:300])}")
            status = "failed"
    try:
        if db.chat_id(user):
            await ctx.bot.send_message(db.chat_id(user), who_tag(user) + msg, parse_mode="HTML",
                                       disable_web_page_preview=True)
    except Exception:
        log.warning("[auto] could not notify user %s", uid)
    return status

# ------------------------------------------------------------------ admin digest
def fmt_stats_line(r: dict) -> str:
    last = str(r["last_sent"])[:16].replace("T", " ") if r.get("last_sent") else "-"
    return (f"👤 <b>{esc(r.get('name') or r['tg_id'])}</b> ({r['tg_id']}) · auto {'ON' if r['auto_on'] else 'off'}\n"
            f"   sender: {esc(r.get('sender') or 'none')}\n"
            f"   today {r['sent_today']} · total {r['sent_total']} · queued {r['queued']} · "
            f"failed {r['failed']} · web {r['web_applied']} · last {last}\n"
            f"   🎉 interviews {r.get('interviews') or 0} · ❌ rejections {r.get('rejections') or 0} · "
            f"⚠️ bounced {r.get('bounced') or 0}")


async def daily_digest(ctx: ContextTypes.DEFAULT_TYPE):
    if not ADMIN_IDS:
        return
    rows = [r for r in await arun(db.client_stats) if r["tg_id"] not in TEST_PROFILE_IDS]
    if not rows:
        return
    total = sum(r["sent_today"] for r in rows)
    body = "\n\n".join(fmt_stats_line(r) for r in rows)
    await notify_admins(ctx, f"📊 <b>Daily summary</b>: {total} application(s) sent today\n\n{body}"[:4000])