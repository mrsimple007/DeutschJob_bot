"""Telegram side of website application forms (webfill.py): the "🤖 Fill the website form" button, the preview
with ✅ Submit / ✖ Skip, and auto mode for profiles where it is switched on (WEBFILL: off | test | all).

Auto mode submits by itself only when every required field was filled from the candidate's facts with no doubt
(webfill's auto_ok), never in DRY_RUN, and only inside the work window. Otherwise the candidate gets the preview.
Answer values are never logged."""
import asyncio, html, re
from pathlib import Path

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup

import db, letters, sheets, sites, sources, storage, webfill
from db import arun, now_iso
from i18n import t, of as ui_of
from config import WEBFILL, DRY_RUN, log

esc = lambda x: html.escape(str(x if x is not None else ""))
PORTAL_RE = re.compile(r"Portal:\s*(https?://\S+)")
_owner_of_sid: dict = {}                 # sid -> (pid, refnr, mode) for the Submit / Skip buttons


_DESC_URL_RE = re.compile(r"(?:https?://|\bwww\.)[^\s<>\"'()\[\]]+", re.I)
_APPLYISH = re.compile(r"karriere|career|jobs?\b|bewerb|apply|stellen|recruit|personio|softgarden|dvinci|rexx|"
                       r"smartrecruiters|workday|successfactors|join\.com|recruitee|greenhouse|lever\.co", re.I)
_NOT_APPLY = re.compile(r"arbeitsagentur\.de|facebook|instagram|linkedin|xing|twitter|x\.com|youtube|tiktok|"
                        r"google\.|maps\.|wikipedia|\.(pdf|jpe?g|png|gif)(\?|$)", re.I)


def link_in_text(text: str) -> str:
    """The employer's application / career link written in an ad's text, or ''."""
    for m in _DESC_URL_RE.finditer(text or ""):
        u = m.group(0).rstrip(".,;:!?")
        if u.lower().startswith("www."):
            u = "https://" + u
        if _NOT_APPLY.search(u):
            continue
        if _APPLYISH.search(u):
            return u                                   # only application-like links: a homepage is not worth a run
    return ""


def apply_url(job: dict) -> str:
    """Where to apply on the web: NAV's application link, the job's own link (unless it is the Bundesagentur page,
    which needs a BA login), or an application link written in the ad. '' = no web route."""
    u = job.get("apply_url") or ""
    if re.match(r"^https?://", u):
        return u
    u = job.get("url") or ""
    if u and "arbeitsagentur.de" not in u and job.get("source") != "nav":
        return u
    found = link_in_text(job.get("description") or "")
    if found:
        return found
    return u if job.get("source") == "nav" and u else ""      # NAV ad page: its "Søk her" button leads on


def allowed(user: dict) -> bool:
    if WEBFILL == "all":
        return True
    if WEBFILL == "test":
        return sources.is_test(user)
    return False


def fill_button(user: dict, refnr: str, pid: int, portal: bool = False):
    """The button for a job's draft / portal reply, or None when not allowed for this profile."""
    if not allowed(user):
        return None
    from autopilot import cb
    return B(t(ui_of(user), "wf.btn_portal" if portal else "wf.btn_fill"), callback_data=cb("wfgo", refnr, pid))


def _docs_sync(user: dict, job: dict, letter: dict) -> dict:
    """Blocking. Files for upload fields: {"letter": [...], "cv": [...], "attachments": [...]} as (name, bytes, mime)."""
    profile = user.get("profile") or {}
    name = letters.safe_name(profile.get("full_name") or "")
    docs = {"letter": [], "cv": [], "attachments": []}
    try:
        docs["letter"].append((f"{letters.file_word(letter, 'letter')}_{name}.pdf",
                               letters.letter_pdf(profile, job, letter), "application/pdf"))
    except Exception:
        log.warning("[webfill] letter PDF failed for %s", job.get("refnr"), exc_info=True)
    ext = Path(user["cv_path"]).suffix or ".pdf"
    docs["cv"].append((f"{letters.file_word(letter, 'cv')}_{name}{ext}", storage.download_cv(user["cv_path"]),
                       storage.cv_mime(ext)))
    for a in user.get("attachments") or []:
        docs["attachments"].append((a["name"], storage.download(a["key"]), a.get("mime") or "application/octet-stream"))
    return docs


def _job_line(job: dict) -> str:
    return f"{esc(job.get('title'))} · {esc(job.get('employer'))}"


def _preview_text(res: dict, job: dict, ui) -> str:
    rows = [f"{'•' if sure else '🤔'} {esc(lab[:50])}: <code>{esc(shown)}</code>" for lab, shown, sure in res["filled"][:40]]
    text = t(ui, "wf.preview", job=_job_line(job), n=len(res["filled"]), filled="\n".join(rows) or "—")
    if res["missing"]:
        text += t(ui, "wf.missing", list="\n".join(f"• {esc(x[:60])}" for x in res["missing"][:20]))
    if res["unsure"]:
        text += t(ui, "wf.unsure", list="\n".join(f"• {esc(x[:60])}" for x in res["unsure"][:20]))
    text += t(ui, "wf.cant") if res["missing"] else t(ui, "wf.ready")
    return text[:4000]


def _preview_kb(res: dict, ui, url: str) -> InlineKeyboardMarkup:
    rows = []
    if not res["missing"]:
        rows.append([B(t(ui, "wf.btn_submit"), callback_data=f"wfok:{res['sid']}")])
    rows.append([B(t(ui, "wf.btn_open"), url=url), B(t(ui, "wf.btn_skip"), callback_data=f"wfno:{res['sid']}")])
    return InlineKeyboardMarkup(rows)


async def _send_shot(bot, chat: int, shot: bytes, caption: str = ""):
    if not shot:
        return
    try:                                          # tall pages are refused as photos: send them as a file then
        await bot.send_photo(chat, shot, caption=caption[:1000] or None)
    except Exception:
        try:
            await bot.send_document(chat, shot, filename="form.jpg", caption=caption[:1000] or None)
        except Exception:
            log.warning("[webfill] could not send the screenshot", exc_info=True)


def _blocked_text(reason: str, ui) -> str:
    return t(ui, {"login": "wf.login", "captcha": "wf.captcha", "no_form": "wf.no_form", "bot_check": "wf.bot_check",
                  "geo": "wf.geo"}.get(reason, "wf.no_submit"))


async def run_one(bot, user: dict, job: dict, letter: dict, url: str, mode: str, quiet: bool = False) -> str:
    """Prepare one form and, in auto mode, submit when allowed. Sends the messages.
    quiet: batch runs (auto mode, /webtest) report blocked / failed sites only in the summary, not one by one.
    Returns 'sent' | 'wait' | 'blocked:<reason>' | 'failed'."""
    from autopilot import in_work_window
    pid, chat, ui = user["tg_id"], db.chat_id(user), ui_of(user)
    docs = await asyncio.to_thread(_docs_sync, user, job, letter)
    try:
        res = await webfill.prepare(url, user.get("profile") or {}, letter, job, user.get("note") or "", docs, pid)
    except webfill.Blocked as e:
        await sites.record(url, e.reason, e.url)
        if not quiet:
            kb = InlineKeyboardMarkup([[B(t(ui, "wf.btn_open"), url=e.url or url)]])
            await bot.send_message(chat, f"{_job_line(job)}\n{_blocked_text(e.reason, ui)}", parse_mode="HTML",
                                   reply_markup=kb)
        await arun(db.set_status, pid, job["refnr"], "skipped" if quiet or mode == "auto" else "draft", ["draft"],
                   error=f"website: {e.reason}")
        return f"blocked:{e.reason}"
    except Exception as e:
        log.warning("[webfill] %s failed: %s", job["refnr"], type(e).__name__, exc_info=True)
        await sites.record(url, "failed")
        if not quiet:
            kb = InlineKeyboardMarkup([[B(t(ui, "wf.btn_open"), url=url)]])
            await bot.send_message(chat, f"{_job_line(job)}\n{t(ui, 'wf.failed')}", parse_mode="HTML", reply_markup=kb)
        if quiet or mode == "auto":
            await arun(db.set_status, pid, job["refnr"], "skipped", ["draft"], error="website: failed")
        return "failed"
    await sites.record(url, "ok", res.get("url") or url, sites.ats_of(res.get("url") or url))
    _owner_of_sid[res["sid"]] = (pid, job["refnr"], mode)
    if mode == "auto" and res["auto_ok"] and not DRY_RUN and in_work_window():
        out = await webfill.submit(res["sid"], pid)
        _owner_of_sid.pop(res["sid"], None)
        if out["ok"] is not False:
            await _mark_sent(pid, job)
            await _send_shot(bot, chat, out["screenshot"], "")
            await bot.send_message(chat, t(ui, "wf.auto_sent", job=_job_line(job))
                                   + ("" if out["ok"] else "\n" + t(ui, "wf.sent_unclear", job="")),
                                   parse_mode="HTML", disable_web_page_preview=True)
            return "sent"
        await _send_shot(bot, chat, out["screenshot"])
        await bot.send_message(chat, t(ui, "wf.sent_err", job=_job_line(job)), parse_mode="HTML",
                               reply_markup=InlineKeyboardMarkup([[B(t(ui, "wf.btn_open"), url=out["url"] or url)]]))
        return "failed"
    await _send_shot(bot, chat, res["screenshot"])
    await bot.send_message(chat, _preview_text(res, job, ui) + (t(ui, "wf.dry") if DRY_RUN else ""),
                           parse_mode="HTML", reply_markup=_preview_kb(res, ui, res["url"] or url),
                           disable_web_page_preview=True)
    return "wait"


async def _mark_sent(pid: int, job: dict):
    rows = await arun(db.set_status, pid, job["refnr"], "applied_manual", ["draft"], sent_at=now_iso(), error=None)
    if rows:
        sheets.fire(pid, job["refnr"])


# ------------------------------------------------------------------ buttons
async def on_webfill(update, ctx):
    """wfgo:<refnr>@<pid> (fill), wfok:<sid> (submit), wfno:<sid> (skip)."""
    from handlers import current_pid, owned_profile
    q = update.callback_query
    action, _, arg = q.data.partition(":")
    owner = q.from_user.id
    if action in ("wfok", "wfno"):
        info = _owner_of_sid.get(arg)
        p = await owned_profile(owner, info[0]) if info else None
        ui = ui_of(p) if p else None
        if not info or not p:
            await q.answer(t(ui, "wf.expired"), show_alert=True)
            return
        await q.answer()
        try:
            await q.edit_message_reply_markup(None)
        except Exception:
            pass
        pid, refnr, _mode = info
        job = await arun(db.get_job, refnr) or {"refnr": refnr}
        if action == "wfno":
            _owner_of_sid.pop(arg, None)
            await webfill.close_session(arg)
            await q.message.reply_text(t(ui, "wf.skipped"))
            return
        msg = await q.message.reply_text(t(ui, "wf.sending"))
        out = await webfill.submit(arg, pid)
        _owner_of_sid.pop(arg, None)
        if out.get("expired"):
            await msg.edit_text(t(ui, "wf.expired"))
            return
        await _send_shot(ctx.bot, q.message.chat_id, out["screenshot"])
        if out["ok"] is False:
            await msg.edit_text(t(ui, "wf.sent_err", job=_job_line(job)), parse_mode="HTML",
                                reply_markup=InlineKeyboardMarkup([[B(t(ui, "wf.btn_open"), url=out["url"] or job.get("url") or "https://www.arbeitsagentur.de")]]))
            return
        await _mark_sent(pid, job)
        await msg.edit_text(t(ui, "wf.sent_ok" if out["ok"] else "wf.sent_unclear", job=_job_line(job)), parse_mode="HTML")
        return

    # wfgo: fill the website form of a job (its draft letter, or the letter of a sent application for a portal reply)
    ref, _, pid_s = arg.partition("@")
    pid = int(pid_s) if pid_s.lstrip("-").isdigit() else await current_pid(update, ctx)
    p = await owned_profile(owner, pid)
    if not p:
        await q.answer()
        return
    ui = ui_of(p)
    if not allowed(p):
        await q.answer(t(ui, "wf.off"), show_alert=True)
        return
    if webfill._lock.locked():
        await q.answer(t(ui, "wf.busy"), show_alert=True)
        return
    await q.answer()
    job = await arun(db.get_job, ref)
    app = await arun(db.get_app, pid, ref)
    if not job or not app or not app.get("letter"):
        await q.message.reply_text(t(ui, "dr.no_draft"))
        return
    url = apply_url(job) or job.get("url") or letters.job_url(job)
    m = PORTAL_RE.search(app.get("reply_summary") or "")
    if m:                                             # employer replied "apply on our portal" with a link
        url = m.group(1)
    note = await q.message.reply_text(t(ui, "wf.working"))
    try:
        await run_one(ctx.bot, p, job, app["letter"], url, "manual")
    finally:
        try:
            await note.delete()
        except Exception:
            pass


# ------------------------------------------------------------------ auto mode
REASON_LABEL = {"login": "login", "captcha": "CAPTCHA", "bot_check": "bot check / blocked", "geo": "country block",
                "no_form": "no form found", "no_submit": "no send button", "incomplete": "form not finished",
                "failed": "error", "gone": "job ad removed", "unreachable": "site down"}


async def auto_run(bot, user: dict, jobs: list, preview: bool = False, target: int = None):
    """Background: website forms one after another, until `target` forms are filled (default: all jobs).
    Each site is checked first: site memory (sites.verdict), a plain HTTP check (webfill.precheck, ~1 s), then the
    browser (webfill.probe: no AI, no letter); the letter is written only for sites with a usable form. preview=True (/webtest): never submits by itself; every form comes back with ✅ Submit / ✖ Skip."""
    from collections import Counter
    from llm import write_letter_sync, letter_lang
    mode = "manual" if preview else "auto"
    target = target or len(jobs)
    pid = user["tg_id"]
    counts, reasons, tried, known = Counter(), Counter(), 0, 0
    await sites.load()
    for job in jobs:
        if counts["sent"] + counts["wait"] >= target:
            break
        url = apply_url(job) or job.get("url")
        if sites.verdict(url):                          # learnt during this run (e.g. a second job on that site)
            known += 1
            continue
        tried += 1
        try:
            pre = await webfill.precheck(url)
            form_url = await webfill.probe(url)
        except webfill.Blocked as e:
            reasons[e.reason] += 1
            await sites.record(url, e.reason, e.url)
            await arun(db.upsert_app, pid, job, status="skipped", mode=mode, error=f"website: {e.reason}")
            continue
        except Exception as e:
            log.warning("[webfill] probe %s failed: %s", job["refnr"], type(e).__name__)
            reasons["failed"] += 1
            await sites.record(url, "failed")
            await arun(db.upsert_app, pid, job, status="skipped", mode=mode, error="website: failed")
            continue
        ats = sites.ats_of(form_url) or pre.get("ats")
        if ats:
            log.info("[webfill] %s: form on %s (%s)", job["refnr"], sites.host(form_url), ats)
        try:
            letter = await asyncio.to_thread(write_letter_sync, user["profile"], job, user.get("note"), None,
                                             letter_lang(user))
        except Exception:
            log.warning("[webfill] letter failed for %s", job["refnr"], exc_info=True)
            reasons["failed"] += 1
            continue
        row = await arun(db.upsert_app, pid, job, status="draft", mode=mode, letter=letter, error=None)
        if not row:
            continue
        try:
            out = await run_one(bot, user, job, letter, form_url, mode, quiet=True)
        except Exception:
            log.exception("[webfill] run failed for %s", job["refnr"])
            out = "failed"
        if out.startswith("blocked:"):
            reasons[out.split(":", 1)[1]] += 1
        elif out == "failed":
            reasons["failed"] += 1
        else:
            counts[out] += 1
    blocked = sum(reasons.values())
    log.info("[webfill] run for %s: tried %d, sent %d, waiting %d, skipped %s, known-bad sites not tried %d", pid,
             tried, counts["sent"], counts["wait"], dict(reasons), known)
    if tried:
        lines = [t(ui_of(user), "wf.auto_summary", sent=counts["sent"], wait=counts["wait"], blocked=blocked)]
        if reasons:
            lines.append("Skipped: " + ", ".join(f"{n} {REASON_LABEL.get(r, r)}" for r, n in reasons.most_common()))
        if counts["sent"] + counts["wait"] < target:
            lines.append(f"Tried {tried} website jobs; {counts['sent'] + counts['wait']} of {target} forms could be "
                         "filled. Run /webtest again later for more.")
        try:
            await bot.send_message(db.chat_id(user), "\n".join(lines))
        except Exception:
            pass
    return counts, reasons


def pick(cands: list, target: int) -> tuple:
    """Batch-run candidates (already sorted by score, one per employer): sites that keep failing are dropped, sites
    that worked before come first, at most TRY_FACTOR per wanted form. Call sites.load() first.
    Returns (picked, {reason: n} of the dropped)."""
    kept, dropped = sites.order([j for j in cands if apply_url(j)], apply_url)
    return kept[:min(MAX_TRIES, TRY_FACTOR * target)], dropped


# ------------------------------------------------------------------ /webtest: try N website jobs, preview only
WEBTEST_MAX = 10
TRY_FACTOR, MAX_TRIES = 4, 40          # sites tried per wanted form, at most
_webtest_running: set = set()


async def webtest_cmd(update, ctx):
    """/webtest [N]: fills the website forms of N (default 5, max 10) new jobs without email for the active
    profile, one after another. Nothing is submitted without a ✅ Submit tap."""
    from handlers import current_pid
    from matching import quick_info
    say = update.effective_message.reply_text
    pid = await current_pid(update, ctx)
    user = await arun(db.get_user, pid)
    if not user or not user.get("profile") or not user.get("cv_path"):
        return await say("Send your CV first.")
    if not allowed(user):
        why = ("WEBFILL is off in .env." if WEBFILL == "off" else
               f"This profile ({pid}) is not in TEST_PROFILE_IDS in .env. Add it or your Telegram account id there "
               "(comma-separated; an account covers all its profiles), or set "
               "WEBFILL=all, then restart the bot.")
        return await say(f"Website forms are not on for this profile.\n{why}")
    if pid in _webtest_running or webfill._lock.locked():
        return await say(t(ui_of(user), "wf.busy"))
    arg = (ctx.args or ["5"])[0]
    n = max(1, min(WEBTEST_MAX, int(arg) if arg.isdigit() else 5))
    msg = await say(f"🔎 Looking for jobs that are applied for on a website ({db.profile_name(user)})…")
    try:
        jobs = await sources.find_for_user(user)
    except Exception as e:
        return await msg.edit_text(f"Search failed: {type(e).__name__}")
    known = set(await arun(db.known_refnrs, pid))
    cands, employers = [], set()
    for j in jobs:
        if j["refnr"] in known or j.get("email") or not apply_url(j):
            continue
        ekey = db.employer_key(j.get("employer"))
        if ekey in employers:
            continue
        employers.add(ekey)
        quick_info(user["profile"], j)
        cands.append(j)
    cands.sort(key=lambda j: j.get("score", 0), reverse=True)
    await sites.load()
    picked, dropped = pick(cands, n)                              # many sites block: try more to fill n forms
    skipped = (f" {sum(dropped.values())} skipped: their site blocked or had no form the last times."
               if dropped else "")
    if not picked:
        return await msg.edit_text(f"No new website jobs found among {len(jobs)} jobs.{skipped} Try another city or "
                                   "job title, or /webtest later.")
    await msg.edit_text(f"🤖 Found {len(cands)} website jobs.{skipped} I check them one by one and fill the first {n} that "
                        f"have a usable form (I may try up to {len(picked)}; sites with login, CAPTCHA or no form are "
                        "skipped). Each filled form comes back with a screenshot and ✅ Submit / ✖ Skip: nothing is "
                        "sent without your tap.")
    log.info("[webfill] /webtest for %s: target %d, %d candidate(s) of %d", pid, n, len(picked), len(cands))
    _webtest_running.add(pid)

    async def run():
        try:
            await auto_run(ctx.bot, user, picked, preview=True, target=n)
        finally:
            _webtest_running.discard(pid)

    t_ = asyncio.get_running_loop().create_task(run())
    _webtest_tasks.add(t_)
    t_.add_done_callback(_webtest_tasks.discard)


_webtest_tasks: set = set()
