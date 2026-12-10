"""Telegram commands and buttons. All state lives in Supabase."""
import asyncio, html, re, tempfile
from pathlib import Path

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
import sheets
import db, mailer, storage, crypto
from db import arun, now_iso
import sources
from llm import parse_cv_sync, write_letter_sync, letter_docx, GeminiBusy, letter_lang, LETTER_LANGS
from matching import quick_info
from autopilot import fmt_stats_line
from config import (MAX_SHOW, DRY_RUN, ALLOW_SHARED_SENDER, ADMIN_IDS, EMAIL_RE,
                    CANCEL_WINDOW_MIN, WORK_START, WORK_END, MAX_PROFILES, USER_WAIT_S, COUNTRIES, log, step)
import autopilot
from autopilot import cb, job_line
import replies
import letters
import i18n
from i18n import t
from telegram.error import BadRequest
from collections import defaultdict
DONE_STATES = ("sent", "queued", "sending", "applied_manual")
STATUS_ICON = {"draft": "📝", "queued": "⏳", "sending": "📤", "sent": "✅", "failed": "⚠️",
               "cancelled": "✖", "applied_manual": "✅"}
OUTCOME_ICON = {"interview": "🎉", "portal": "🌐", "rejected": "❌", "acknowledged": "📨", "other": "✉️",
                "bounced": "⚠️"}
import math
from telegram import BotCommand, BotCommandScopeChat

def esc(x) -> str:
    return html.escape(str(x if x is not None else ""))

B = InlineKeyboardButton
ADMIN_PAGE = 8
CITIES = ["Berlin", "Hamburg", "München", "Köln", "Frankfurt", "Stuttgart",
          "Düsseldorf", "Dortmund", "Essen", "Leipzig", "Bremen", "Dresden",
          "Hannover", "Nürnberg"]

MAX_DAILY = 60                 # schema.sql section 13 allows up to 60
LIMITS = (5, 15, 30, MAX_DAILY)   # daily limit buttons
_running: set = set()          # profiles with a ⚡ Run scan in progress (double taps start only one)


def is_admin(uid: int) -> bool:
    return uid in ADMIN_IDS


# ------------------------------------------------------------------ active profile
async def owned_profile(owner: int, pid: int):
    """The profile row if `owner` may manage it, else None."""
    p = await arun(db.get_user, pid)
    if p and (p["tg_id"] == owner or p.get("owner_id") == owner):
        return p
    return None


async def current_pid(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    """Profile that commands act on: the owner's active profile, default their own (= Telegram id)."""
    owner = update.effective_user.id
    pid = ctx.user_data.get("pid")
    if pid is None:
        o = await arun(db.get_user, owner)
        pid = (o or {}).get("active_profile") or owner
    if pid != owner and not await owned_profile(owner, pid):
        pid = owner                                   # profile was deleted
    ctx.user_data["pid"] = pid
    return pid


async def set_active(owner: int, pid: int, ctx) -> None:
    await arun(db.update_user, owner, active_profile=pid)
    ctx.user_data["pid"] = pid


from telegram.error import NetworkError, TimedOut

async def on_error(update, ctx: ContextTypes.DEFAULT_TYPE):
    err = ctx.error
    if isinstance(err, (NetworkError, TimedOut)):   # BadGateway is a NetworkError
        log.warning("[tg] transient network error: %s", err)
        return
    log.error("Unhandled error", exc_info=err)

# ------------------------------------------------------------------ interface language + screens
async def L(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> str:
    """Interface language of this Telegram account ('en' | 'uz'), cached per chat session."""
    lang = ctx.user_data.get("ui")
    if lang in i18n.LANGS:
        return lang
    o = await arun(db.get_user, update.effective_user.id)
    lang = (o or {}).get("ui_lang")
    if lang in i18n.LANGS:
        ctx.user_data["ui"] = lang
        return lang
    return i18n.DEFAULT


async def show(update: Update, text: str, kb=None):
    """A tapped button updates its own message (no new message per tap); a typed command gets a new message."""
    q = update.callback_query
    if q and q.message:
        try:
            await q.edit_message_text(text[:4000], parse_mode="HTML", reply_markup=kb, disable_web_page_preview=True)
            return
        except BadRequest as e:
            if "not modified" in str(e).lower():
                return
        except Exception:
            pass
    await update.effective_message.reply_text(text[:4000], parse_mode="HTML", reply_markup=kb,
                                              disable_web_page_preview=True)


def back_row(lang, to: str = "nav:set") -> list:
    return [B(t(lang, "btn.back"), callback_data=to)]


def kb_back(lang, to: str = "nav:set") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([back_row(lang, to)])


def _ui_lang_kb(back: bool) -> InlineKeyboardMarkup:
    rows = [[B(label, callback_data=f"ui:{code}") for code, label in i18n.LANGS.items()]]
    if back:
        rows.append([B("⬅️", callback_data="nav:set")])
    return InlineKeyboardMarkup(rows)


async def _stats_row(pid: int) -> dict:
    try:
        return (await arun(db.client_stats, pid) or [{}])[0]
    except Exception:
        log.warning("[ui] stats failed for %s", pid, exc_info=True)
        return {}


def _profile_line(p: dict, active: int, today: int, lang) -> str:
    """One profile in the /start list: ⭐ Name · 🟢 auto 2/15 · 📍 Berlin (· ⚠️ no CV / no email)."""
    warn = (t(lang, "prof.no_cv") if not p.get("cv_path")
            else "" if sender_ok(p) else f" · ⚠️ {t(lang, 'prof.no_sender')}")
    auto = (f"🟢 {t(lang, 'prof.today', today=today, limit=p.get('daily_limit'))}" if p.get("auto_on")
            else t(lang, "prof.auto_off"))
    return (f"{'⭐' if p['tg_id'] == active else '•'} <b>{esc(db.profile_name(p))}</b> · {auto} · "
            f"📍 {esc(i18n.where(p, lang))}{warn}")


async def home_view(update: Update, ctx: ContextTypes.DEFAULT_TYPE, new: bool = False):
    """Hello, the main commands and the account's profiles (each opens its card).
    new=True always sends a new message (e.g. under a result that should stay visible)."""
    owner = update.effective_user.id
    lang = await L(update, ctx)
    active = await current_pid(update, ctx)
    profiles = [p for p in await arun(db.list_profiles, owner)          # empty rows only for a just-created
                if p.get("profile") or (p["tg_id"] == active and p["tg_id"] != owner)]   # extra profile
    lines = [t(lang, "home.hello", name=esc(update.effective_user.first_name or "")), "", t(lang, "home.commands"), "",
             t(lang, "home.profiles_title", n=len(profiles))]
    kb = []
    if profiles:
        for p in profiles:
            today = await arun(db.count_auto_today, p["tg_id"])
            lines.append(_profile_line(p, active, today, lang))
            kb.append([B(f"{'⭐ ' if p['tg_id'] == active else ''}{'🟢' if p.get('auto_on') else '⚪'} "
                         f"{db.profile_name(p)[:28]}", callback_data=f"prof:open:{p['tg_id']}")])
    if not any(p.get("cv_path") for p in profiles):
        lines += ["", t(lang, "home.send_cv")]
    row = [B(t(lang, "home.btn_settings"), callback_data="nav:set")]
    if len(profiles) < MAX_PROFILES:
        row.insert(0, B(t(lang, "prof.btn_new"), callback_data="prof:new"))
    kb.append(row)
    if is_admin(owner):
        kb.append([B(t(lang, "home.btn_admin"), callback_data="adm:open")])
    text, markup = "\n".join(lines), InlineKeyboardMarkup(kb)
    if new:
        await update.effective_message.reply_text(text[:4000], parse_mode="HTML", reply_markup=markup,
                                                  disable_web_page_preview=True)
    else:
        await show(update, text, markup)


async def settings_view(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    lang = await L(update, ctx)
    u = await arun(db.get_user, await current_pid(update, ctx)) or {}
    loc = f"📍 {u['location'][:16]}" if u.get("location") else t(lang, "loc.all_de")
    kb = [
        [B(t(lang, "set.auto_on", limit=u.get("daily_limit")) if u.get("auto_on") else t(lang, "set.auto_off"),
           callback_data="menu:auto"), B(loc, callback_data="menu:location")],
        [B(t(lang, "set.email_ok" if db.has_sender(u) else "set.email_no"), callback_data="menu:sender"),
         B(t(lang, "set.replies_on" if u.get("track_replies") else "set.replies_off"), callback_data="menu:replies")],
        [B(t(lang, "set.cv"), callback_data="menu:profile"),
         B(t(lang, "set.letter", lang=i18n.letter_label(letter_lang(u), lang)), callback_data="menu:language")],
        [B(t(lang, "set.note"), callback_data="menu:note"),
         B(t(lang, "set.files", n=len(u.get("attachments") or [])), callback_data="menu:files")],
        [B(t(lang, "set.profiles"), callback_data="prof:list"), B(t(lang, "set.language"), callback_data="nav:lang")],
        [B(t(lang, "set.delete"), callback_data="menu:delete"), B(t(lang, "btn.back"), callback_data="nav:home")],
    ]
    await show(update, t(lang, "set.title", name=esc(db.profile_name(u))), InlineKeyboardMarkup(kb))


async def apps_view(update: Update, ctx: ContextTypes.DEFAULT_TYPE, note: str = ""):
    """Stats, latest applications and reply status on one screen (was /stats, /history)."""
    lang = await L(update, ctx)
    pid = await current_pid(update, ctx)
    u = await arun(db.get_user, pid) or {}
    r = await _stats_row(pid)
    rows = await arun(db.history, pid, 10)
    lines = [t(lang, "apps.title", name=esc(db.profile_name(u))),
             t(lang, "apps.today", sent=r.get("sent_today") or 0, queued=r.get("queued") or 0),
             t(lang, "apps.total", sent=r.get("sent_total") or 0, web=r.get("web_applied") or 0,
               failed=r.get("failed") or 0),
             t(lang, "apps.replies", interviews=r.get("interviews") or 0, portal=r.get("portals") or 0,
               rejected=r.get("rejections") or 0, bounced=r.get("bounced") or 0), ""]
    if rows:
        lines.append(t(lang, "apps.latest"))
        lines += [f"{STATUS_ICON.get(x['status'], '•')} {esc((x.get('title') or '')[:45])} · "
                  f"{esc((x.get('employer') or '')[:30])} {OUTCOME_ICON.get(x.get('outcome'), '')}".rstrip()
                  for x in rows]
        lines += ["", f"<i>{t(lang, 'apps.legend')}</i>"]
    else:
        lines.append(t(lang, "apps.none"))
    kb = []
    if u.get("track_replies"):
        kb.append([B(t(lang, "apps.btn_check"), callback_data="nav:check")])
    elif db.has_sender(u):
        kb.append([B(t(lang, "apps.btn_track"), callback_data="menu:replies")])
    kb.append(back_row(lang, "nav:home"))
    await show(update, (note + "\n\n" if note else "") + "\n".join(lines), InlineKeyboardMarkup(kb))


async def on_nav(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """nav:home | nav:new | nav:set | nav:apps | nav:check | nav:lang, and ui:<lang> (interface language)."""
    q = update.callback_query
    kind, _, arg = q.data.partition(":")
    if kind == "ui":
        if arg not in i18n.LANGS:
            return await q.answer()
        ctx.user_data["ui"] = arg
        try:
            await arun(db.set_ui_lang, q.from_user.id, arg)
        except Exception:                             # e.g. schema section 12 not run yet: keep it for this session
            log.warning("[ui] could not save ui_lang for %s", q.from_user.id, exc_info=True)
        await q.answer(t(arg, "lang.saved"))
        return await home_view(update, ctx)
    await q.answer()
    if arg == "home":
        await home_view(update, ctx)
    elif arg == "new":                                # from a result message: keep it, open the menu below it
        await clear_kb(q)
        await home_view(update, ctx, new=True)
    elif arg == "set":
        await settings_view(update, ctx)
    elif arg == "apps":
        await apps_view(update, ctx)
    elif arg == "lang":
        await show(update, t(await L(update, ctx), "lang.pick"), _ui_lang_kb(back=True))
    elif arg == "check":
        lang = await L(update, ctx)
        user = await arun(db.get_user, await current_pid(update, ctx))
        if not user or not user.get("track_replies"):
            return await apps_view(update, ctx)
        await show(update, t(lang, "rep.checking"))
        st = await replies.check_user(ctx, user, notify_login_error=False)
        await apps_view(update, ctx, note=_replies_summary(st, lang))


def city_kb(current, user=None, lang=None) -> InlineKeyboardMarkup:
    cs, allowed = sources.countries(user), sources.allowed_countries(user)
    rows, row = ([[B(("✅ " if c in cs else "☐ ") + COUNTRIES[c], callback_data=f"loc:cty:{c}") for c in allowed]]
                 if len(allowed) > 1 else []), []                # country toggles: test profiles only
    for c in CITIES:
        mark = "✅ " if current and current.lower() == c.lower() else ""
        row.append(B(mark + c, callback_data=f"loc:{c}"))
        if len(row) == 3:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([B(("✅ " if not current else "") + t(lang, "loc.all_de"), callback_data="loc:clear")])
    rows.append(back_row(lang))
    return InlineKeyboardMarkup(rows)


def auto_kb(user: dict, lang=None) -> InlineKeyboardMarkup:
    on = bool(user.get("auto_on"))
    return InlineKeyboardMarkup([
        [B(t(lang, "auto.btn_off" if on else "auto.btn_on"), callback_data=f"autoset:{'off' if on else 'on'}")],
        [B(("✅ " if user.get("daily_limit") == n else "") + t(lang, "auto.per_day", n=n),
           callback_data=f"autoset:limit {n}") for n in LIMITS],
        back_row(lang),
    ])


# The / menu lists only the main entry points; every other command still works when typed.
PUBLIC_COMMANDS = [
    BotCommand("start", "Hello, main commands and your profiles"),
    BotCommand("search", "Find jobs that match your CV"),
    BotCommand("run", "Search and send now (/run norway, /run germany)"),
    BotCommand("profiles", "All profiles: open, switch, auto on/off"),
    BotCommand("history", "My applications and employer replies"),
    BotCommand("videx", "German visa form (VIDEX) as PDF"),
    BotCommand("expatrio", "Blocked account (Expatrio): step-by-step guide"),
]
PUBLIC_COMMANDS_UZ = [
    BotCommand("start", "Salom, asosiy buyruqlar va profillar"),
    BotCommand("search", "Rezyumega mos ishlarni topish"),
    BotCommand("run", "Hozir qidirib yuborish (/run norway, /run germany)"),
    BotCommand("profiles", "Barcha profillar: ochish, almashtirish, avto"),
    BotCommand("history", "Arizalarim va ish beruvchi javoblari"),
    BotCommand("videx", "Germaniya viza anketasi (VIDEX) PDF"),
    BotCommand("expatrio", "Bloklangan hisob (Expatrio): qadamma-qadam"),
]
ADMIN_COMMANDS = PUBLIC_COMMANDS + [
    BotCommand("admin", "Clients and auto-mode overview"),
    BotCommand("sheet", "Master Google Sheet"),
]
DESCRIPTION = ("I help you apply for jobs in Germany. Send your CV (PDF or DOCX) and I find matching "
               "jobs from the Bundesagentur für Arbeit, write an AI cover letter and send your "
               "application from your own email. Auto mode can apply for you within limits you set. "
               "Your CV is processed by Google's Gemini API.")
DESCRIPTION_UZ = ("Germaniyada ish topishga yordam beraman. Rezyumeingizni (PDF yoki DOCX) yuboring: Bundesagentur "
                  "für Arbeit dan mos ishlarni topaman, sun’iy intellekt bilan motivatsion xat yozaman va arizani "
                  "o‘z emailingizdan yuboraman. Avto rejim siz belgilagan limit doirasida o‘zi ariza beradi. "
                  "Rezyume Google Gemini API orqali qayta ishlanadi.")
ABOUT = "Job search in Germany: CV → matched jobs → AI cover letters → sent from your own email."
ABOUT_UZ = "Germaniyada ish: rezyume → mos ishlar → AI motivatsion xat → o‘z emailingizdan yuboriladi."



# /run <country>: words for a one-off country choice (the saved 📍 Location setting is not changed)
RUN_COUNTRY = {"de": "de", "germany": "de", "deutschland": "de", "german": "de", "germaniya": "de", "olmoniya": "de",
               "no": "no", "norway": "no", "norge": "no", "norwegen": "no", "norvegiya": "no",
               "both": "de,no", "all": "de,no", "ikkalasi": "de,no", "hammasi": "de,no"}


def _run_user(user: dict, only: str = "") -> dict:
    """The profile as this run sees it: `only` ('de' | 'no' | 'de,no') replaces its countries for this run."""
    return {**user, "search_countries": only} if only else user


async def run_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = await current_pid(update, ctx)
    lang = await L(update, ctx)
    user = await arun(db.get_user, uid)
    only = ""
    if getattr(ctx, "args", None):                    # /run norway | germany | both
        word = " ".join(ctx.args).strip().lower()
        only = RUN_COUNTRY.get(word, "?")
        if only == "?":
            await show(update, t(lang, "run.bad_country", word=esc(word[:30])), kb_back(lang, "nav:home"))
            return
        if user and not all(c in sources.allowed_countries(user) for c in only.split(",")):
            await show(update, t(lang, "run.no_country"), kb_back(lang, "nav:home"))
            return
    if not user or not user.get("profile") or not user.get("cv_path"):
        await show(update, t(lang, "auto.need_cv"), kb_back(lang, "nav:home"))
        return
    if not sender_ok(user):
        await show(update, t(lang, "auto.need_email"),
                   InlineKeyboardMarkup([[B(t(lang, "home.btn_email"), callback_data="menu:sender")],
                                         back_row(lang, "nav:home")]))
        return
    used = await arun(db.count_auto_today, uid)
    if used >= user["daily_limit"]:
        await show(update, t(lang, "run.limit", used=used, limit=user["daily_limit"], max=MAX_DAILY), _limit_kb(lang))
        return
    await show(update, _run_text(_run_user(user, only), lang) + (t(lang, "run.once") if only else ""),
               _run_kb(user, lang, only))


def _limit_kb(lang) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[B(t(lang, "run.btn_limit"), callback_data="menu:auto")], back_row(lang, "nav:home")])


def _run_text(user, lang=None) -> str:
    return (t(lang, "run.text", name=esc(db.profile_name(user)), where=esc(i18n.where(user, lang)),
              limit=user["daily_limit"])
            + (t(lang, "run.no_note") if "no" in sources.countries(user) else ""))


def _run_kb(user, lang=None, only: str = "") -> InlineKeyboardMarkup:
    rows = [[B(t(lang, "run.btn_yes"), callback_data="run:yes" + (f":{only}" if only else ""))],
            back_row(lang, "nav:home")]
    if not only and "no" in sources.allowed_countries(user) and "no" not in sources.countries(user):   # test only
        rows.insert(0, [B(t(lang, "run.btn_addno"), callback_data="run:addno")])
    return InlineKeyboardMarkup(rows)


async def on_run(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    uid = await current_pid(update, ctx)
    lang = await L(update, ctx)
    if q.data == "run:addno":                         # switch Norway on for this profile, keep the Run prompt
        user = await arun(db.get_user, uid)
        if not user:
            return
        cs = sources.countries(user)
        if "no" not in cs and "no" in sources.allowed_countries(user):
            await arun(db.update_user, uid, search_countries=",".join(c for c in COUNTRIES if c in cs + ["no"]))
            log.info("[tg] user %s countries -> %s (from Run)", uid, cs + ["no"])
        user = await arun(db.get_user, uid)
        await show(update, _run_text(user, lang), _run_kb(user, lang))
        return
    if not q.data.startswith("run:yes"):              # "run:no" from older messages
        await clear_kb(q)
        return
    user = await arun(db.get_user, uid)
    if not user or not user.get("profile"):
        return
    only = q.data[len("run:yes:"):] if q.data.startswith("run:yes:") else ""
    if only and only in RUN_COUNTRY.values():         # /run <country>: this run only
        user = _run_user(user, only)
    if uid in _running:                               # a double tap: the first scan is already running
        return
    _running.add(uid)
    try:
        await _run_scan(update, ctx, q, uid, user, lang)
    finally:
        _running.discard(uid)


async def _run_scan(update, ctx, q, uid, user, lang):
    msg = q.message                                   # progress and result replace the confirmation
    await show(update, t(lang, "run.scanning"))
    try:
        if "no" in sources.countries(user):           # bring Norway's ads up to date before scanning
            await msg.edit_text(t(lang, "run.nav"))
            await sources.nav_sync(force=True)
            await msg.edit_text(t(lang, "run.scanning"))
        st = await autopilot.scan_user(ctx, user, immediate=True)
    except Exception as e:
        log.exception("[run] scan failed")
        await msg.edit_text(t(lang, "run.failed", err=e), reply_markup=kb_back(lang, "nav:new"))
        return
    if st.get("note") == "daily limit reached":
        used = await arun(db.count_auto_today, uid)
        await msg.edit_text(t(lang, "run.limit", used=used, limit=user["daily_limit"], max=MAX_DAILY),
                            parse_mode="HTML", reply_markup=_limit_kb(lang))
        return
    lines = []
    for c in st.get("countries") or ["de"]:
        b = st.get("by", {}).get(c, {"found": 0, "with_email": 0, "queued": 0})
        lines.append(t(lang, "run.country", country=COUNTRIES[c], found=b["found"], email=b["with_email"],
                       queued=b["queued"]))
    text = ("\n".join(lines) + "\n"
            + t(lang, "run.skipped", known=st["known"], no_email=st["no_email"], cooldown=st["cooldown"])
            + (t(lang, "run.letter_failed", n=st["letter_failed"]) if st["letter_failed"] else "")
            + (t(lang, "run.link_only", n=st["link_only"]) if st.get("link_only") else "")
            + t(lang, "run.queued", n=st["queued"]) + (t(lang, "run.sending") if st["queued"] else "")
            + (t(lang, "run.web", n=st["web"]) if st.get("web") else "")
            + (f"\nℹ️ {st['note']}" if st["note"] else ""))
    await msg.edit_text(text, reply_markup=InlineKeyboardMarkup([[B(t(lang, "btn.home"), callback_data="nav:new")]]))
    if st.get("refnrs"):
        await autopilot.send_now(ctx, uid, st["refnrs"])


async def setup_bot(app):
    """Run once at startup (post_init): sets the command list, description and about text."""
    bot = app.bot
    try:
        await bot.set_my_commands(PUBLIC_COMMANDS)
        await bot.set_my_description(DESCRIPTION)
        await bot.set_my_short_description(ABOUT)
        await bot.set_my_commands(PUBLIC_COMMANDS_UZ, language_code="uz")      # Telegram app set to Uzbek
        await bot.set_my_description(DESCRIPTION_UZ, language_code="uz")
        await bot.set_my_short_description(ABOUT_UZ, language_code="uz")
    except Exception:
        log.warning("[setup] could not set bot commands/description", exc_info=True)
    for aid in ADMIN_IDS:     # admins also see /admin and /sheet in their own command list
        try:
            await bot.set_my_commands(ADMIN_COMMANDS, scope=BotCommandScopeChat(aid))
        except Exception:
            log.warning("[setup] could not set admin commands for %s (has not pressed /start yet?)", aid)

async def clear_kb(q):
    try:
        await q.edit_message_reply_markup(None)
    except Exception:
        pass


def format_profile(p: dict, lang=None) -> str:
    """CV summary (HTML-escaped)."""
    return t(lang, "cv.summary", name=esc(p.get("full_name")), seniority=esc(p.get("seniority")),
             years=esc(p.get("years_experience")), loc=esc(p.get("location")), de=esc(p.get("german_level")),
             titles=esc(", ".join(p.get("job_titles") or [])), skills=esc(", ".join((p.get("skills") or [])[:12])))


def sender_ok(user) -> bool:
    return db.has_sender(user) or DRY_RUN or ALLOW_SHARED_SENDER


# ------------------------------------------------------------------ simple commands
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    owner = update.effective_user.id
    pid = await current_pid(update, ctx)
    log.info("[tg] /start from user %s (profile %s)", owner, pid)
    if ctx.user_data.get("ui") not in i18n.LANGS:
        o = await arun(db.get_user, owner)
        if (o or {}).get("ui_lang") not in i18n.LANGS:   # first visit: choose the interface language
            await update.effective_message.reply_text(t(None, "lang.pick"), reply_markup=_ui_lang_kb(back=False))
            return
    await home_view(update, ctx)


async def profile_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    lang = await L(update, ctx)
    u = await arun(db.get_user, await current_pid(update, ctx))
    p = u and u.get("profile")
    await show(update, t(lang, "cv.title", profile=format_profile(p, lang)) if p else t(lang, "cv.none"),
               kb_back(lang))


async def location_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = await current_pid(update, ctx)
    lang = await L(update, ctx)
    if not ctx.args:
        u = await arun(db.get_user, uid)
        cur = (u or {}).get("location")
        await show(update, _location_text(u, lang), city_kb(cur, u, lang))
        return
    val = " ".join(ctx.args)[:80]
    if val.lower() in ("clear", "all", "germany", "deutschland"):
        await arun(db.update_user, uid, location=None)
        await update.effective_message.reply_text(t(lang, "loc.set", loc=t(lang, "loc.all_de_txt")))
    else:
        await arun(db.update_user, uid, location=val)
        await update.effective_message.reply_text(t(lang, "loc.set", loc=val))
    log.info("[tg] user %s location -> %s", uid, val)


def _location_text(u, lang=None) -> str:
    text = t(lang, "loc.title", where=esc(i18n.where(u, lang)))
    if len(sources.allowed_countries(u)) > 1:                  # test profiles: country toggles
        text += "\n\n" + t(lang, "loc.test")
    return text


async def on_location_pick(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    val = q.data.split(":", 1)[1]
    pid = await current_pid(update, ctx)
    lang = await L(update, ctx)
    if val.startswith("cty:"):                         # toggle a search country (at least one stays on)
        c = val[4:]
        u = await arun(db.get_user, pid)
        if c not in sources.allowed_countries(u):
            return await q.answer(t(lang, "loc.only_test"), show_alert=True)
        cs = sources.countries(u)
        cs = [x for x in cs if x != c] if c in cs else cs + [c]
        if not cs:
            return await q.answer(t(lang, "loc.keep_one"), show_alert=True)
        await q.answer()
        await arun(db.update_user, pid, search_countries=",".join(x for x in COUNTRIES if x in cs))
        log.info("[tg] user %s countries -> %s", pid, cs)
        if "no" in cs:
            asyncio.create_task(sources.nav_sync())     # first Norway ads without waiting 30 minutes
    else:
        if val != "clear" and val not in CITIES:
            return await q.answer()
        loc = None if val == "clear" else val
        await arun(db.update_user, pid, location=loc)
        await q.answer(t(lang, "loc.set", loc=loc or t(lang, "loc.all_de_txt")))
        log.info("[tg] user %s location -> %s", pid, loc)
    u = await arun(db.get_user, pid)
    await show(update, _location_text(u, lang), city_kb((u or {}).get("location"), u, lang))


async def on_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    actions = {"search": search_cmd, "profile": profile_cmd, "sender": sender_cmd, "auto": auto_cmd,
               "location": location_cmd, "stats": apps_view, "history": apps_view, "apps": apps_view,
               "note": note_cmd, "delete": delete_cmd, "run": run_cmd, "replies": replies_cmd, "files": files_cmd,
               "language": language_cmd, "settings": settings_view, "home": home_view}
    fn = actions.get(q.data.split(":", 1)[1])
    if fn:
        ctx.args = []
        await fn(update, ctx)


async def on_auto_set(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    ctx.args = q.data.split(":", 1)[1].split()       # e.g. ["off"] or ["limit", "5"]
    await auto_cmd(update, ctx)                      # updates the same message


async def note_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = await current_pid(update, ctx)
    lang = await L(update, ctx)
    say = update.effective_message.reply_text
    if not ctx.args:
        u = await arun(db.get_user, uid)
        cur = (u or {}).get("note")
        await show(update, t(lang, "note.current", note=esc(cur)) if cur else t(lang, "note.none"), kb_back(lang))
        return
    text = " ".join(ctx.args).strip()
    if text.lower() == "clear":
        await arun(db.update_user, uid, note=None)
        await say(t(lang, "note.removed"))
        return
    if len(text) > 500:
        await say(t(lang, "note.too_long"))
        return
    await arun(db.update_user, uid, note=text)
    await say(t(lang, "note.saved"))


async def history_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await apps_view(update, ctx)


# ------------------------------------------------------------------ sender (own mailbox)
async def sender_view(update: Update, ctx: ContextTypes.DEFAULT_TYPE, note: str = ""):
    lang = await L(update, ctx)
    user = await arun(db.get_user, await current_pid(update, ctx))
    if db.has_sender(user):
        text = t(lang, "snd.connected", mail=esc(user["smtp_user"]))
        kb = [[B(t(lang, "snd.btn_test"), callback_data="snd:test")],
              [B(t(lang, "snd.btn_clear"), callback_data="snd:clear"), B(t(lang, "btn.back"), callback_data="nav:set")]]
    else:
        text, kb = t(lang, "snd.howto"), [back_row(lang)]
    await show(update, (note + "\n\n" if note else "") + text, InlineKeyboardMarkup(kb))


async def on_sender(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """snd:test | snd:clear (asks) | snd:clearyes"""
    q = update.callback_query
    lang = await L(update, ctx)
    uid = await current_pid(update, ctx)
    user = await arun(db.get_user, uid)
    kind = q.data.split(":", 1)[1]
    if kind == "test":
        await q.answer()
        if not user or not sender_ok(user):
            return await sender_view(update, ctx)
        try:
            addr = await asyncio.to_thread(mailer.send_test, user)
            note = t(lang, "snd.test_ok", addr=esc(addr))
        except Exception as e:
            note = t(lang, "snd.test_fail", err=esc(e))
        await sender_view(update, ctx, note)
    elif kind == "clear" and db.has_sender(user):
        await q.answer()
        await show(update, t(lang, "snd.clear_q", mail=esc(user["smtp_user"])),
                   InlineKeyboardMarkup([[B(t(lang, "snd.clear_yes"), callback_data="snd:clearyes")],
                                         back_row(lang, "menu:sender")]))
    elif kind == "clearyes":
        await q.answer()
        await arun(db.clear_sender, uid)
        log.info("[sender] user %s disconnected", uid)
        await sender_view(update, ctx, t(lang, "snd.cleared"))
    else:
        await q.answer()
        await sender_view(update, ctx)


async def sender_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = await current_pid(update, ctx)
    lang = await L(update, ctx)
    chat = update.effective_chat.id
    args = ctx.args or []
    if not args:
        await sender_view(update, ctx)
        return
    secret = args[0].lower() not in ("test", "clear")
    if secret:   # the message contains a password: remove it from the chat right away
        try:
            await update.message.delete()
        except Exception:
            pass

    async def say(text):
        await ctx.bot.send_message(chat, text)

    user = await arun(db.get_user, uid)

    if args[0].lower() == "clear":
        await arun(db.clear_sender, uid)
        await say(t(lang, "snd.cleared"))
        return

    if args[0].lower() == "test":
        if not user or not sender_ok(user):
            await say(t(lang, "snd.none"))
            return
        try:
            addr = await asyncio.to_thread(mailer.send_test, user)
            await say(t(lang, "snd.test_ok", addr=addr))
        except Exception as e:
            await say(t(lang, "snd.test_fail", err=e))
        return

    email, rest = args[0].strip().lower(), args[1:]
    host = port = None
    if len(rest) >= 3 and rest[-1].isdigit():
        port, host, rest = int(rest[-1]), rest[-2], rest[:-2]
    password = "".join(rest)
    if not EMAIL_RE.fullmatch(email) or not password:
        await say(t(lang, "snd.usage"))
        return
    if host is None:
        guess = mailer.guess_smtp(email)
        if not guess:
            await say(t(lang, "snd.unknown"))
            return
        host, port = guess
    try:
        await asyncio.to_thread(mailer.verify, host, port, email, password)
    except Exception as e:
        log.warning("[sender] verify failed for user %s: %s", uid, type(e).__name__)
        await say(t(lang, "snd.login_failed", err=type(e).__name__))
        return
    name = ((user or {}).get("profile") or {}).get("full_name")
    await arun(db.set_sender, uid, host, port, email, crypto.encrypt(password), name)
    log.info("[sender] user %s connected %s", uid, email)
    await ctx.bot.send_message(chat, t(lang, "snd.ok", mail=esc(email)), parse_mode="HTML",
                               reply_markup=InlineKeyboardMarkup([[B(t(lang, "snd.btn_test"), callback_data="snd:test")],
                                                                  [B(t(lang, "btn.home"), callback_data="nav:new")]]))

async def sheet_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.effective_message.reply_text("Not allowed.")
        return
    if not sheets.enabled():
        await update.effective_message.reply_text("Google Sheets is not configured (check GOOGLE_SA_FILE and MASTER_SHEET_ID).")
        return
    args = ctx.args or []
    if args and args[0].lower() == "sync":
        n = await asyncio.to_thread(sheets.sync_user, await current_pid(update, ctx))
        await update.effective_message.reply_text(f"Synced {n} application(s).")
        return
    if args and EMAIL_RE.fullmatch(args[0].strip().lower()):
        try:
            await asyncio.to_thread(sheets.share, args[0].strip().lower())
        except Exception as e:
            log.exception("[sheets] share failed")
            await update.effective_message.reply_text(f"Could not share: {e}")
            return
        await update.effective_message.reply_text(f"✅ Shared with {args[0]}")
        return
    await update.effective_message.reply_text(
        f"📊 Master sheet (one tab per sender email):\n{sheets.url()}\n\n"
        "/sheet sync - rebuild your rows\n/sheet name@gmail.com - share the sheet")

    
# ------------------------------------------------------------------ reply tracking
HOST_RE = re.compile(r"^[a-z0-9.-]+\.[a-z]{2,}$")


def _replies_summary(st: dict, lang=None) -> str:
    if st.get("error"):
        return t(lang, "rep.err", err=esc(st["error"]))
    if not st["apps"]:
        return t(lang, "rep.no_apps")
    if not st["new"]:
        return t(lang, "rep.no_new", n=st["apps"])
    return t(lang, "rep.new", n=st["new"]) + ": " + " · ".join(
        f"{OUTCOME_ICON[k]} {st[k]}" for k in OUTCOME_ICON if st.get(k))


async def _replies_do(ctx, uid: int, user: dict, sub: str, lang) -> str:
    """Runs on | off | check and returns the result line (HTML)."""
    if sub == "on":
        host = replies.imap_host_for(user)
        try:
            await asyncio.to_thread(replies.verify_imap, host, user["smtp_user"], crypto.decrypt(user["smtp_pass_enc"]))
        except Exception as e:
            log.warning("[replies] IMAP verify failed for user %s: %s", uid, type(e).__name__)
            return t(lang, "rpl.login_failed", host=esc(host), err=type(e).__name__)
        await arun(db.update_user, uid, track_replies=True, imap_error=None)
        user["track_replies"] = True
        st = await replies.check_user(ctx, user, notify_login_error=False)
        return t(lang, "rpl.turned_on") + "\n" + _replies_summary(st, lang)
    if sub == "off":
        await arun(db.update_user, uid, track_replies=False)
        return t(lang, "rpl.turned_off")
    if sub == "check":
        if not user.get("track_replies"):
            return t(lang, "rpl.is_off")
        st = await replies.check_user(ctx, user, notify_login_error=False)
        return _replies_summary(st, lang)
    return ""


async def replies_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE, note: str = ""):
    uid = await current_pid(update, ctx)
    lang = await L(update, ctx)
    user = await arun(db.get_user, uid)
    args = ctx.args or []
    sub = args[0].lower() if args else ""
    if not db.has_sender(user):
        await show(update, t(lang, "rpl.need_email"),
                   InlineKeyboardMarkup([[B(t(lang, "home.btn_email"), callback_data="menu:sender")], back_row(lang)]))
        return
    if sub == "imap" and len(args) > 1:
        new_host = args[1].strip().lower()
        if not HOST_RE.fullmatch(new_host):
            await update.effective_message.reply_text("Usage: /replies imap imap.example.de")
            return
        await arun(db.update_user, uid, imap_host=new_host)
        user = await arun(db.get_user, uid)
        note = f"IMAP: {esc(new_host)}"
    elif sub in ("on", "off", "check"):
        if sub in ("on", "check"):
            await show(update, t(lang, "rep.checking"))
        note = await _replies_do(ctx, uid, user, sub, lang)
        user = await arun(db.get_user, uid)

    on = bool(user.get("track_replies"))
    checked = str(user.get("imap_checked_at") or "")[:16].replace("T", " ")
    text = t(lang, "rpl.status", state=t(lang, "rpl.on" if on else "rpl.off"),
             mail=f"{esc(user['smtp_user'])} (IMAP {esc(replies.imap_host_for(user))})",
             checked=(t(lang, "rpl.last", when=checked) if on and checked else "")
             + (t(lang, "rpl.error", err=esc(user["imap_error"])) if user.get("imap_error") else ""))
    cv_mail = ((user.get("profile") or {}).get("email") or "").strip().lower()
    if cv_mail and cv_mail != user["smtp_user"].lower():
        text += t(lang, "rpl.cv_mail", cv=esc(cv_mail), mail=esc(user["smtp_user"]))
    text += t(lang, "rpl.imap_hint")
    kb = ([[B(t(lang, "rpl.btn_off"), callback_data="replies:off"),
            B(t(lang, "apps.btn_check"), callback_data="replies:check")]]
          if on else [[B(t(lang, "rpl.btn_on"), callback_data="replies:on")]])
    kb.append(back_row(lang))
    await show(update, (note + "\n\n" if note else "") + text, InlineKeyboardMarkup(kb))


async def on_replies(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    ctx.args = [q.data.split(":", 1)[1]]
    await replies_cmd(update, ctx)                   # result shown in the same message


# ------------------------------------------------------------------ attachments (/files)
_att_locks = defaultdict(asyncio.Lock)     # several files sent at once must not overwrite each other


def _kb_size(n) -> str:
    return f"{(n or 0) / 1048576:.1f} MB" if (n or 0) >= 1048576 else f"{(n or 0) // 1024} KB"


async def files_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE, note: str = ""):
    uid = await current_pid(update, ctx)
    lang = await L(update, ctx)
    user = await arun(db.get_user, uid) or {}
    atts = user.get("attachments") or []
    lst = ("\n".join(f"{i + 3}. {esc(a['name'])} ({_kb_size(a.get('size'))})" for i, a in enumerate(atts))
           if atts else t(lang, "files.none"))
    text = ((note + "\n\n" if note else "")
            + t(lang, "files.title", list=lst, max=storage.ATT_MAX_FILES, mb=storage.ATT_MAX_FILE // 1048576))
    kb = []
    if len(atts) < storage.ATT_MAX_FILES:
        kb.append([B(t(lang, "files.btn_add"), callback_data="files:add")])
    kb += [[B(f"🗑 {a['name'][:40]}", callback_data=f"files:del:{a['id']}")] for a in atts]
    kb.append(back_row(lang))
    await show(update, text, InlineKeyboardMarkup(kb))


async def on_files(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    uid = await current_pid(update, ctx)
    lang = await L(update, ctx)
    parts = q.data.split(":")
    if parts[1] == "add":
        ctx.user_data["att_mode"] = True
        await show(update, t(lang, "files.send_now"),
                   InlineKeyboardMarkup([[B(t(lang, "files.done"), callback_data="files:done")]]))
    elif parts[1] == "done":
        ctx.user_data.pop("att_mode", None)
        await files_cmd(update, ctx)
    elif parts[1] == "del" and len(parts) > 2:
        async with _att_locks[uid]:
            user = await arun(db.get_user, uid) or {}
            atts = user.get("attachments") or []
            gone = [a for a in atts if a["id"] == parts[2]]
            if gone:
                await arun(db.update_user, uid, attachments=[a for a in atts if a["id"] != parts[2]])
                try:
                    await asyncio.to_thread(storage.delete_keys, [gone[0]["key"]])
                except Exception:
                    log.warning("[files] storage delete failed for user %s", uid, exc_info=True)
        await files_cmd(update, ctx, note=t(lang, "files.removed", name=esc(gone[0]["name"])) if gone else "")


async def add_attachment(update: Update, ctx: ContextTypes.DEFAULT_TYPE, tg_obj, filename: str, size):
    uid = await current_pid(update, ctx)
    say = update.effective_message.reply_text
    ext = Path(filename).suffix.lower()
    if ext not in storage.ATT_MIME:
        await say("Only PDF, JPG or PNG files can be attached.")
        return
    if size and size > storage.ATT_MAX_FILE:
        await say(f"{filename} is too large (max {storage.ATT_MAX_FILE // 1048576} MB per file).")
        return
    async with _att_locks[uid]:
        user = await arun(db.get_user, uid)
        if not user:
            await say("Send your CV first, then add attachments.")
            ctx.user_data.pop("att_mode", None)
            return
        atts = user.get("attachments") or []
        if len(atts) >= storage.ATT_MAX_FILES:
            await say(f"You already have {storage.ATT_MAX_FILES} files. Remove one in /files first.")
            ctx.user_data.pop("att_mode", None)
            return
        try:
            tg_file = await tg_obj.get_file()
            data = bytes(await tg_file.download_as_bytearray())
            if sum(a.get("size") or 0 for a in atts) + len(data) > storage.ATT_MAX_TOTAL:
                await say(f"Total attachments would exceed {storage.ATT_MAX_TOTAL // 1048576} MB. "
                          "Remove a file or send a smaller one.")
                return
            meta = await asyncio.to_thread(storage.upload_attachment, uid, data, filename)
        except Exception:
            log.exception("[files] upload failed for user %s", uid)
            await say(f"Could not save {filename}. Please try again.")
            return
        atts = atts + [meta]
        await arun(db.update_user, uid, attachments=atts)
    log.info("[files] user %s added attachment (%d/%d)", uid, len(atts), storage.ATT_MAX_FILES)
    left = storage.ATT_MAX_FILES - len(atts)
    if left <= 0:
        ctx.user_data.pop("att_mode", None)
        await say(f"✅ Added {filename}. That's the maximum of {storage.ATT_MAX_FILES} files.")
        await files_cmd(update, ctx)
    else:
        await say(f"✅ Added {filename} ({len(atts)}/{storage.ATT_MAX_FILES}). Send more or press Done above.")


async def on_photo(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.user_data.get("att_mode"):
        await update.effective_message.reply_text(t(await L(update, ctx), "files.photo_hint"))
        return
    photo = update.message.photo[-1]                  # largest size
    n = len((await arun(db.get_user, await current_pid(update, ctx)) or {}).get("attachments") or []) + 1
    await add_attachment(update, ctx, photo, f"Dokument_{n}.jpg", photo.file_size)


# ------------------------------------------------------------------ profiles (👥)
def _langs(p: dict) -> str:
    prof = p.get("profile") or {}
    return f"🇩🇪 {prof.get('german_level') or '?'} · 🇬🇧 {prof.get('english_level') or '?'}"


async def _profiles_view(owner: int, active: int, lang=None):
    rows = await arun(db.list_profiles, owner)
    lines, kb = [], []
    for p in rows:
        pid, star = p["tg_id"], "⭐ " if p["tg_id"] == active else ""
        today = await arun(db.count_auto_today, pid)
        name = db.profile_name(p)
        lines.append(
            f"{star}<b>{esc(name)}</b> · {_langs(p)}\n"
            f"   {t(lang, 'prof.auto_on' if p.get('auto_on') else 'prof.auto_off')} · "
            f"{t(lang, 'prof.today', today=today, limit=p.get('daily_limit'))} · 📍 {esc(i18n.where(p, lang))}\n"
            f"   ✍️ {i18n.letter_label(letter_lang(p), lang)} · ✉️ {esc(p.get('smtp_user') or t(lang, 'prof.no_sender'))}"
            f"{'' if p.get('cv_path') else t(lang, 'prof.no_cv')}")
        kb.append([B(f"{star}{'🟢' if p.get('auto_on') else '⚪'} {name[:24]} · "
                     f"{(p.get('profile') or {}).get('german_level') or '?'} · {today}/{p.get('daily_limit')}",
                     callback_data=f"prof:open:{pid}")])
    if len(rows) < MAX_PROFILES:
        kb.append([B(t(lang, "prof.btn_new"), callback_data="prof:new")])
    kb.append(back_row(lang, "nav:home"))
    text = (t(lang, "prof.title", n=len(rows), max=MAX_PROFILES) + "\n\n"
            + ("\n\n".join(lines) if lines else t(lang, "prof.none")))
    return text[:4000], InlineKeyboardMarkup(kb)


async def _profile_card(p: dict, active: int, lang=None):
    pid = p["tg_id"]
    today = await arun(db.count_auto_today, pid)
    on = bool(p.get("auto_on"))
    text = (f"{'⭐ ' if pid == active else ''}<b>{esc(db.profile_name(p))}</b>\n"
            + (format_profile(p["profile"], lang) + "\n" if p.get("profile") else t(lang, "cv.none") + "\n")
            + f"📍 {esc(i18n.where(p, lang))}\n"
            f"✉️ {esc(p.get('smtp_user') or t(lang, 'prof.no_sender'))} · 📎 {len(p.get('attachments') or [])}\n"
            f"{t(lang, 'prof.auto_on' if on else 'prof.auto_off')} · {t(lang, 'prof.today', today=today, limit=p.get('daily_limit'))}"
            + (f"\n📝 {esc(p['note'][:120])}" if p.get("note") else ""))
    kb = []
    if pid != active:
        kb.append([B(t(lang, "prof.btn_active"), callback_data=f"prof:act:{pid}")])
    kb.append([B(t(lang, "auto.btn_off" if on else "auto.btn_on"), callback_data=f"prof:auto:{pid}:{'off' if on else 'on'}")])
    kb.append([B(("✅ " if p.get("daily_limit") == n else "") + t(lang, "auto.per_day", n=n),
                 callback_data=f"prof:lim:{pid}:{n}") for n in LIMITS])
    kb.append([B(t(lang, "prof.btn_run"), callback_data=f"prof:run:{pid}"),
               B(t(lang, "prof.btn_settings"), callback_data=f"prof:set:{pid}")])
    kb.append([B(t(lang, "prof.btn_del"), callback_data=f"prof:del:{pid}"),
               B(t(lang, "prof.btn_all"), callback_data="prof:list")])
    return text[:4000], InlineKeyboardMarkup(kb)


async def profiles_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    owner = update.effective_user.id
    lang = await L(update, ctx)
    await show(update, *await _profiles_view(owner, await current_pid(update, ctx), lang))


async def on_profiles(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    owner = q.from_user.id
    parts = q.data.split(":")
    kind = parts[1]
    active = await current_pid(update, ctx)
    lang = await L(update, ctx)

    async def card(pid_, act):
        await show(update, *await _profile_card(await arun(db.get_user, pid_), act, lang))

    if kind == "list":
        await q.answer()
        await show(update, *await _profiles_view(owner, active, lang))
        return
    if kind == "new":
        if len(await arun(db.list_profiles, owner)) >= MAX_PROFILES:
            await q.answer(t(lang, "prof.max", n=MAX_PROFILES), show_alert=True)
            return
        await q.answer()
        pid = await arun(db.create_profile, owner)
        try:
            await arun(db.update_user, pid, ui_lang=lang)     # notifications for this profile in the same language
        except Exception:
            log.warning("[ui] could not set ui_lang on new profile %s", pid, exc_info=True)
        await set_active(owner, pid, ctx)
        log.info("[profiles] user %s created profile %s", owner, pid)
        await show(update, t(lang, "prof.created"), kb_back(lang, "nav:home"))
        return

    pid = int(parts[2]) if len(parts) > 2 and parts[2].lstrip("-").isdigit() else None
    p = await owned_profile(owner, pid) if pid is not None else None
    if not p:
        await q.answer(t(lang, "prof.not_found"), show_alert=True)
        await show(update, *await _profiles_view(owner, active, lang))
        return

    if kind == "open":
        await q.answer()
        await card(pid, active)
    elif kind == "act":
        await set_active(owner, pid, ctx)
        await q.answer(t(lang, "prof.now_active", name=db.profile_name(p)))
        await card(pid, pid)
    elif kind == "auto" and parts[3] == "off":
        await arun(db.update_user, pid, auto_on=False)
        await q.answer(t(lang, "auto.turned_off")[:190])
        await card(pid, active)
    elif kind == "lim" and parts[3].isdigit() and 1 <= int(parts[3]) <= MAX_DAILY:
        try:
            await arun(db.update_user, pid, daily_limit=int(parts[3]))
        except Exception:
            log.warning("[tg] could not set daily_limit=%s for %s (run schema.sql section 13)", parts[3], pid)
            await q.answer(t(lang, "auto.limit_failed", n=parts[3]), show_alert=True)
            return
        await q.answer(t(lang, "auto.limit_saved", n=parts[3]))
        await card(pid, active)
    elif kind == "lang" and len(parts) > 3 and parts[3] in LETTER_LANGS:    # older messages
        await arun(db.update_user, pid, letter_lang=parts[3])
        await q.answer(t(lang, "ll.saved", lang=i18n.letter_label(parts[3], lang)))
        await card(pid, active)
    elif kind == "del":
        await q.answer()
        await show(update, t(lang, "del.confirm", name=esc(db.profile_name(p))),
                   InlineKeyboardMarkup([[B(t(lang, "del.yes"), callback_data=f"prof:delyes:{pid}")],
                                         [B(t(lang, "btn.cancel"), callback_data=f"prof:open:{pid}")]]))
    elif kind == "delyes":
        await q.answer()
        await wipe_user(pid)
        if pid == active:
            await set_active(owner, owner, ctx)
        log.info("[profiles] user %s deleted profile %s", owner, pid)
        await show(update, *await _profiles_view(owner, owner if pid == active else active, lang))
    else:
        # actions that reuse the normal screens: switch to this profile first
        actions = {"auto": (auto_cmd, ["on"]), "run": (run_cmd, []), "set": (settings_view, []),
                   "search": (search_cmd, []), "sender": (sender_cmd, []), "rep": (replies_cmd, []),
                   "files": (files_cmd, [])}                 # the last four: buttons in older messages
        if kind not in actions:
            await q.answer()
            return
        if pid != active:
            await set_active(owner, pid, ctx)
            await q.answer(t(lang, "prof.now_active", name=db.profile_name(p)))
        else:
            await q.answer()
        fn, args = actions[kind]
        ctx.args = list(args)
        await fn(update, ctx)


# ------------------------------------------------------------------ letter language
def _lang_kb(cur: str, lang=None) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[B(("✅ " if cur == code else "") + i18n.letter_label(code, lang),
                                    callback_data=f"lang:{code}") for code in LETTER_LANGS], back_row(lang)])


async def language_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    pid = await current_pid(update, ctx)
    lang = await L(update, ctx)
    user = await arun(db.get_user, pid)
    arg = (ctx.args[0].lower() if ctx.args else "")
    if arg in LETTER_LANGS:
        await arun(db.update_user, pid, letter_lang=arg)
        user = {**(user or {}), "letter_lang": arg}
    cur = letter_lang(user)
    await show(update, t(lang, "ll.title", name=esc(db.profile_name(user)), lang=i18n.letter_label(cur, lang)),
               _lang_kb(cur, lang))


async def on_lang(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    code = q.data.split(":", 1)[1]
    if code not in LETTER_LANGS:
        await q.answer()
        return
    lang = await L(update, ctx)
    pid = await current_pid(update, ctx)
    await arun(db.update_user, pid, letter_lang=code)
    await q.answer(t(lang, "ll.saved", lang=i18n.letter_label(code, lang)))
    user = await arun(db.get_user, pid)
    await show(update, t(lang, "ll.title", name=esc(db.profile_name(user)), lang=i18n.letter_label(code, lang)),
               _lang_kb(code, lang))


# ------------------------------------------------------------------ stats / admin
async def stats_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await apps_view(update, ctx)


async def _admin_list(page: int):
    rows = await arun(db.client_stats)
    if not rows:
        return "No clients yet.", InlineKeyboardMarkup([[B("🔄 Refresh", callback_data="adm:list:0")],
                                                        [B("⬅️ Menu", callback_data="nav:home")]])
    rows.sort(key=lambda r: (not r["auto_on"], -(r["sent_today"] or 0), str(r.get("name") or "")))
    pages = max(1, math.ceil(len(rows) / ADMIN_PAGE))
    page = min(max(page, 0), pages - 1)
    on = sum(1 for r in rows if r["auto_on"])
    today = sum(r["sent_today"] or 0 for r in rows)
    text = (f"👥 <b>{len(rows)}</b> client(s) · 🟢 auto ON: <b>{on}</b> · ✉️ sent today: <b>{today}</b>\n\n"
            "Tap a client for details.")
    kb = []
    for r in rows[page * ADMIN_PAGE:(page + 1) * ADMIN_PAGE]:
        name = (r.get("name") or str(r["tg_id"]))[:20]
        label = (f"{'🟢' if r['auto_on'] else '⚪'} {name} · auto {'ON' if r['auto_on'] else 'off'}"
                 f" · {r['sent_today'] or 0} today")
        kb.append([B(label, callback_data=f"adm:c:{r['tg_id']}")])
    nav = []
    if page > 0:
        nav.append(B("⬅️ Prev", callback_data=f"adm:list:{page - 1}"))
    nav.append(B(f"🔄 {page + 1}/{pages}", callback_data=f"adm:list:{page}"))
    if page < pages - 1:
        nav.append(B("Next ➡️", callback_data=f"adm:list:{page + 1}"))
    kb.append(nav)
    kb.append([B("📊 Sheet", callback_data="adm:sheet"), B("⬅️ Menu", callback_data="nav:home")])
    return text, InlineKeyboardMarkup(kb)


async def _client_card(tg_id: int):
    rows = await arun(db.client_stats, tg_id)
    back = [B("⬅️ Back to clients", callback_data="adm:list:0")]
    if not rows:
        return "Client not found.", InlineKeyboardMarkup([back])
    r = rows[0]
    u = await arun(db.get_user, tg_id) or {}
    text = (fmt_stats_line(r) +
            f"\n   limit {u.get('daily_limit')}/day · "
            f"📍 {esc(sources.where_text(u))}")
    kb = [[B("📄 Latest applications", callback_data=f"adm:a:{tg_id}")]]
    if r["auto_on"]:
        kb.append([B("⏸ Turn auto OFF", callback_data=f"adm:off:{tg_id}")])
    kb.append(back)
    return text, InlineKeyboardMarkup(kb)


async def _client_apps(tg_id: int):
    rows = await arun(db.history, tg_id, 15)
    lines = []
    for r in rows:
        line = (f"{STATUS_ICON.get(r['status'], '•')} {esc(r['title'])} · {esc(r['employer'])}\n"
                f"   {r['status']}{' (auto)' if r['mode'] == 'auto' else ''} → {esc(r.get('to_email'))}")
        if r.get("error"):
            line += f"\n   ⚠️ {esc(str(r['error'])[:120])}"
        lines.append(line)
    text = "\n".join(lines)[:4000] if lines else "No applications for this client."
    return text, InlineKeyboardMarkup([[B("⬅️ Back", callback_data=f"adm:c:{tg_id}")]])


async def admin_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.effective_message.reply_text("Not allowed.")
        return
    if ctx.args and ctx.args[0].isdigit():            # /admin <tg_id> opens that client directly
        text, kb = await _client_card(int(ctx.args[0]))
    else:
        text, kb = await _admin_list(0)
    await update.effective_message.reply_text(text, parse_mode="HTML", reply_markup=kb)


async def on_admin_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not is_admin(q.from_user.id):
        await q.answer("Not allowed.", show_alert=True)
        return
    await q.answer()
    parts = q.data.split(":")
    kind = parts[1]
    if kind == "sheet":
        await q.message.reply_text(f"📊 Master sheet:\n{sheets.url()}" if sheets.enabled()
                                   else "Google Sheets is not configured.")
        return
    if kind in ("list", "open"):                      # "open" = from the home screen: replaces it, ⬅️ Menu goes back
        text, kb = await _admin_list(int(parts[2]) if len(parts) > 2 else 0)
    elif kind == "c":
        text, kb = await _client_card(int(parts[2]))
    elif kind == "a":
        text, kb = await _client_apps(int(parts[2]))
    elif kind == "off":
        cid = int(parts[2])
        await arun(db.update_user, cid, auto_on=False)
        log.info("[admin] %s turned auto OFF for %s", q.from_user.id, cid)
        try:
            cu = await arun(db.get_user, cid)
            if db.chat_id(cu):
                await ctx.bot.send_message(db.chat_id(cu), f"⏸ An admin turned auto mode off for {db.profile_name(cu)}.")
        except Exception:
            pass
        text, kb = await _client_card(cid)
    else:
        return
    try:
        await q.edit_message_text(text, parse_mode="HTML", reply_markup=kb, disable_web_page_preview=True)
    except Exception:
        pass                                          # "message is not modified" on Refresh

# ------------------------------------------------------------------ CV upload
async def on_document(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = await current_pid(update, ctx)
    doc = update.message.document
    if ctx.user_data.get("att_mode"):                  # Files -> Add: documents are attachments, not a CV
        await add_attachment(update, ctx, doc, doc.file_name or "file", doc.file_size)
        return
    lang = await L(update, ctx)
    ext = Path(doc.file_name or "").suffix.lower()
    log.info("[tg] document from user %s: %s", uid, doc.file_name)
    if ext not in (".pdf", ".docx"):
        await update.effective_message.reply_text(t(lang, "cv.pdf_docx"))
        return
    if doc.file_size and doc.file_size > 10 * 1024 * 1024:
        await update.effective_message.reply_text(t(lang, "cv.too_big"))
        return
    msg = await update.effective_message.reply_text(t(lang, "cv.downloading"))
    try:
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / f"cv{ext}"
            with step("download CV"):
                tg_file = await doc.get_file()
                await tg_file.download_to_drive(path)
            data = path.read_bytes()
            await msg.edit_text(t(lang, "cv.reading"))
            with step("parse CV with Gemini"):
                profile = await asyncio.to_thread(parse_cv_sync, path, USER_WAIT_S)
        with step("upload CV to storage"):
            key = await asyncio.to_thread(storage.upload_cv, uid, data, ext)
    except GeminiBusy:
        log.warning("[cv] Gemini busy, user %s asked to retry", uid)
        await msg.edit_text(t(lang, "cv.busy"))
        return
    except Exception as e:
        log.exception("CV processing failed")
        await msg.edit_text(t(lang, "cv.failed", err=e))
        return
    update_fields = {"profile": profile, "cv_path": key}
    await arun(db.update_user, uid, **update_fields)
    log.info("[profile] %s | titles=%s", profile.get("full_name"), profile.get("job_titles"))
    user = await arun(db.get_user, uid)
    kb = [[B(t(lang, "home.btn_find"), callback_data="menu:search"), B(t(lang, "btn.home"), callback_data="nav:new")]]
    text = t(lang, "cv.done", profile=format_profile(profile, lang))
    if not sender_ok(user):
        text += t(lang, "cv.next_email")
        kb.insert(0, [B(t(lang, "home.btn_email"), callback_data="menu:sender")])
    await msg.edit_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(kb))


# ------------------------------------------------------------------ search
async def search_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = await current_pid(update, ctx)
    lang = await L(update, ctx)
    user = await arun(db.get_user, uid)
    profile = user and user.get("profile")
    say = update.effective_message.reply_text
    if not profile:
        await say(t(lang, "auto.need_cv"))
        return
    where = user.get("location")
    titles = profile.get("job_titles") or []
    log.info("[search] user=%s where=%s countries=%s titles=%s", uid, where or "Germany",
             sources.countries(user), titles)
    msg = await say(t(lang, "srch.searching", name=db.profile_name(user), where=i18n.where(user, lang)))
    try:
        jobs = await sources.find_for_user(user)
        known = set(await arun(db.known_refnrs, uid))
        jobs = [j for j in jobs if j["refnr"] not in known]
    except Exception as e:
        log.exception("search failed")
        await msg.edit_text(t(lang, "srch.failed", err=e))
        return
    if not jobs:
        await msg.edit_text(t(lang, "srch.none") + (t(lang, "srch.none_no") if "no" in sources.countries(user) else ""),
                            reply_markup=InlineKeyboardMarkup([[B(t(lang, "btn.home"), callback_data="nav:new")]]))
        return

    for j in jobs:
        quick_info(profile, j)
    jobs.sort(key=lambda j: j["score"], reverse=True)
    await msg.edit_text(t(lang, "srch.found", n=len(jobs), shown=min(len(jobs), MAX_SHOW)))

    for job in jobs[:MAX_SHOW]:
        flag = "🇳🇴 " if job.get("country") == "no" else ""
        lines = [f"<b>{esc(job['title'])}</b>",
                 f"🏢 {esc(job['employer'])} · 📍 {flag}{esc(job['place'])}"]
        if job["matched_skills"]:
            lines.append(t(lang, "srch.skills", skills=esc(", ".join(job["matched_skills"]))))
        if job["german_warning"]:
            lines.append(t(lang, "srch.german"))
        lines.append(t(lang, "srch.email", email=esc(job["email"])) if job["email"] else t(lang, "srch.website"))
        if job.get("source") == "arbeitnow":
            lines.append('<i>via <a href="https://www.arbeitnow.com">Arbeitnow</a></i>')   # their API terms ask for a link
        elif job.get("source") == "nav":
            lines.append('<i>via <a href="https://arbeidsplassen.nav.no">NAV Arbeidsplassen</a></i>')
        row = [B(t(lang, "srch.btn_apply"), callback_data=cb("apply", job["refnr"], uid)),
               B(t(lang, "srch.btn_open"), url=job["url"]),
               B(t(lang, "srch.btn_skip"), callback_data=cb("skip", job["refnr"], uid))]
        await say("\n".join(lines), parse_mode="HTML", reply_markup=InlineKeyboardMarkup([row]),
                  disable_web_page_preview=True)
        await asyncio.sleep(0.4)  # stay under Telegram's flood limits
    log.info("[search] showed %d jobs to user %s", min(len(jobs), MAX_SHOW), uid)


# ------------------------------------------------------------------ auto mode
async def auto_view(update: Update, ctx: ContextTypes.DEFAULT_TYPE, note: str = "", uid: int = None):
    lang = await L(update, ctx)
    uid = uid if uid is not None else await current_pid(update, ctx)
    user = await arun(db.get_user, uid)
    if not user or not user.get("cv_path"):
        await show(update, t(lang, "auto.need_cv"), kb_back(lang, "nav:home"))
        return
    today = await arun(db.count_auto_today, uid)
    text = t(lang, "auto.status", state=t(lang, "auto.on" if user.get("auto_on") else "auto.off"),
             mail=esc(user.get("smtp_user") or t(lang, "home.no_email")), today=today, limit=user["daily_limit"],
             where=esc(i18n.where(user, lang)), wait=CANCEL_WINDOW_MIN, start=WORK_START, end=WORK_END)
    await show(update, (note + "\n\n" if note else "") + text, auto_kb(user, lang))


async def auto_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = await current_pid(update, ctx)
    lang = await L(update, ctx)
    user = await arun(db.get_user, uid)
    sub = (ctx.args[0].lower() if ctx.args else "status")
    if sub == "status" or not user:
        await auto_view(update, ctx, uid=uid)
        return
    if sub == "on":
        if not user.get("profile") or not user.get("cv_path"):
            await show(update, t(lang, "auto.need_cv"), kb_back(lang, "nav:home"))
            return
        if not sender_ok(user):
            await show(update, t(lang, "auto.need_email"),
                       InlineKeyboardMarkup([[B(t(lang, "home.btn_email"), callback_data="menu:sender")],
                                             back_row(lang, "nav:home")]))
            return
        if not user.get("consent_at"):
            kb = InlineKeyboardMarkup([[B(t(lang, "auto.agree"), callback_data=cb("autoconsent", "yes", uid)),
                                        B(t(lang, "auto.no"), callback_data="autoconsent:no")]])
            await show(update, t(lang, "auto.consent", wait=CANCEL_WINDOW_MIN, start=WORK_START, end=WORK_END), kb)
            return
        await arun(db.update_user, uid, auto_on=True)
        await auto_view(update, ctx, t(lang, "auto.turned_on") + (t(lang, "auto.dry") if DRY_RUN else ""), uid)
    elif sub == "off":
        await arun(db.update_user, uid, auto_on=False)
        await auto_view(update, ctx, t(lang, "auto.turned_off"), uid)
    elif sub == "limit" and len(ctx.args) > 1 and ctx.args[1].isdigit():
        n = int(ctx.args[1])
        if not 1 <= n <= MAX_DAILY:
            await update.effective_message.reply_text(t(lang, "auto.limit_range", max=MAX_DAILY))
            return
        try:
            await arun(db.update_user, uid, daily_limit=n)
        except Exception:                             # schema section 13 not run yet: the DB allows up to 30
            log.warning("[tg] could not set daily_limit=%s for %s (run schema.sql section 13)", n, uid)
            await auto_view(update, ctx, t(lang, "auto.limit_failed", n=n), uid)
            return
        await auto_view(update, ctx, t(lang, "auto.limit_saved", n=n), uid)
    else:
        await update.effective_message.reply_text(t(lang, "auto.usage"))


# ------------------------------------------------------------------ delete
async def delete_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    pid = await current_pid(update, ctx)
    lang = await L(update, ctx)
    name = db.profile_name(await arun(db.get_user, pid))
    kb = InlineKeyboardMarkup([[B(t(lang, "del.yes"), callback_data=cb("delete", "yes", pid))],
                               [B(t(lang, "btn.cancel"), callback_data="nav:set")]])
    await show(update, t(lang, "del.confirm", name=esc(name)), kb)


async def wipe_user(uid: int):
    try:
        await asyncio.to_thread(sheets.remove_user_rows, uid)
    except Exception:
        log.exception("[gdpr] sheet rows cleanup failed for %s", uid)
    try:
        await asyncio.to_thread(storage.delete_user_files, uid)
    except Exception:
        log.exception("[gdpr] storage cleanup failed for %s", uid)
    await arun(db.delete_user, uid)
    log.info("[gdpr] deleted all data of user %s", uid)


# ------------------------------------------------------------------ drafts and buttons
async def make_draft(q, job: dict, uid: int, lang=None):
    user = await arun(db.get_user, uid)
    if not user or not user.get("profile"):
        await q.message.reply_text(t(lang, "need_cv"))
        return
    note = await q.message.reply_text(t(lang, "dr.writing"))
    try:
        with step(f"write cover letter {job['refnr']}"):
            letter = await asyncio.to_thread(write_letter_sync, user["profile"], job, user.get("note"),
                                             USER_WAIT_S, letter_lang(user))
    except GeminiBusy:
        await note.edit_text(t(lang, "dr.busy"))
        return
    except Exception as e:
        log.exception("letter failed")
        await note.edit_text(t(lang, "dr.failed", err=e))
        return
    await arun(db.upsert_app, uid, job, status="draft", mode="manual", letter=letter, error=None)
    ref = job["refnr"]
    preview = (t(lang, "dr.head", name=esc(db.profile_name(user)), lang=i18n.letter_label(letter["lang"], lang))
               + f"\n<b>{esc(letter['subject'])}</b>\n\n{esc(letter['body'])}")
    if job.get("email") and letter.get("email"):
        preview += f"\n\n{t(lang, 'dr.email_text')}\n{esc(letter['email'])}"
    preview = preview[:4000]
    if job.get("email"):
        kb = [[B(t(lang, "dr.btn_send"), callback_data=cb("send", ref, uid))],
              [B(t(lang, "dr.btn_rewrite"), callback_data=cb("regen", ref, uid)),
               B(t(lang, "dr.btn_cancel"), callback_data=cb("cancel", ref, uid))]]
        await note.edit_text(preview, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(kb))
    else:
        kb = [[B(t(lang, "dr.btn_page"), url=job["url"])],
              [B(t(lang, "dr.btn_rewrite"), callback_data=cb("regen", ref, uid)),
               B(t(lang, "dr.btn_done"), callback_data=cb("done", ref, uid))]]
        import webfill_bot
        wf = webfill_bot.fill_button(user, ref, uid)
        if wf:                                    # pilot: fill the website form, preview, then ✅ Submit
            kb.insert(1, [wf])
        await note.edit_text((preview + "\n\n" + t(lang, "dr.website"))[:4096],
                             parse_mode="HTML", reply_markup=InlineKeyboardMarkup(kb))
        name = letters.safe_name(user["profile"].get("full_name") or "")
        try:
            pdf = await asyncio.to_thread(letters.letter_pdf, user["profile"], job, letter)
            await q.message.reply_document(pdf, filename=f"{letters.file_word(letter, 'letter')}_{name}.pdf")
        except Exception:
            log.exception("[letters] PDF failed for %s", ref)
        path = await asyncio.to_thread(letter_docx, uid, job, letter)
        try:
            with open(path, "rb") as fh:
                await q.message.reply_document(fh, filename=f"{letters.file_word(letter, 'letter')}_{name}.docx")
        finally:
            path.unlink(missing_ok=True)


async def on_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    action, arg = q.data.split(":", 1)
    arg, _, pid_s = arg.partition("@")
    uid = await current_pid(update, ctx)
    lang = await L(update, ctx)
    if pid_s.lstrip("-").isdigit():                   # the button belongs to a specific profile
        uid = int(pid_s)
        if not await owned_profile(q.from_user.id, uid):
            await q.message.reply_text(t(lang, "dr.gone"))
            return
    log.info("[tg] button %s %s from user %s (profile %s)", action, arg, q.from_user.id, uid)

    # ---- consent / delete
    if action == "autoconsent":
        if arg == "yes":
            await arun(db.update_user, uid, consent_at=now_iso(), auto_on=True)
            await auto_view(update, ctx, t(lang, "auto.turned_on") + (t(lang, "auto.dry") if DRY_RUN else ""), uid)
        else:
            await show(update, t(lang, "auto.consent_no"), kb_back(lang, "nav:home"))
        return
    if action == "delete":
        if arg == "yes":
            name = db.profile_name(await arun(db.get_user, uid))
            await wipe_user(uid)
            if uid != q.from_user.id:                 # an extra profile: switch back to the owner's own
                await set_active(q.from_user.id, q.from_user.id, ctx)
            await show(update, t(lang, "del.done", name=esc(name)),
                       InlineKeyboardMarkup([[B(t(lang, "btn.home"), callback_data="nav:home")]]))
        else:
            await show(update, t(lang, "del.cancelled"), kb_back(lang, "nav:home"))
        return

    refnr = arg

    # ---- cancel (draft or auto-queued): no job lookup needed
    if action == "cancel":
        app = await arun(db.get_app, uid, refnr)
        await clear_kb(q)
        if not app:
            return
        if app["status"] == "draft":
            await arun(db.delete_app, uid, refnr)
            await q.message.reply_text(t(lang, "dr.cancelled"))
        elif app["status"] == "queued":
            ok = await arun(db.set_status, uid, refnr, "cancelled", ["queued"])
            if ok:
                sheets.fire(uid, refnr)
            await q.message.reply_text(t(lang, "dr.q_cancelled") if ok else t(lang, "dr.too_late"))
        else:
            await q.message.reply_text(f"Cannot cancel: status is '{app['status']}'.")
        return

    job = await arun(db.get_job, refnr)
    if not job:
        await q.message.reply_text(t(lang, "dr.no_job"))
        return
    app = await arun(db.get_app, uid, refnr)

    if action == "skip":
        await clear_kb(q)
        if not app or app["status"] == "draft":
            await arun(db.upsert_app, uid, job, status="skipped", mode="manual")

    elif action in ("apply", "regen"):
        if app and app["status"] in DONE_STATES:
            await q.message.reply_text(t(lang, "dr.already"))
            return
        if action == "regen":
            await clear_kb(q)
        await make_draft(q, job, uid, lang)

    elif action == "done":
        ok = await arun(db.set_status, uid, refnr, "applied_manual", ["draft"])
        if ok:
            sheets.fire(uid, refnr)
        await clear_kb(q)
        await q.message.reply_text(t(lang, "dr.marked") if ok else t(lang, "dr.no_draft"))

    elif action == "send":
        if not app or app["status"] != "draft" or not app.get("letter") or not job.get("email"):
            await q.message.reply_text(t(lang, "dr.no_draft"))
            return
        user = await arun(db.get_user, uid)
        if not sender_ok(user):
            await q.message.reply_text(t(lang, "dr.need_email"))
            return
        claimed = await arun(db.set_status, uid, refnr, "sending", ["draft"])   # blocks double-click
        sheets.fire(uid, refnr)
        if not claimed:
            await q.message.reply_text(t(lang, "dr.sending"))
            return
        try:
            with step(f"send application {refnr}"):
                files = await asyncio.to_thread(mailer.application_files, user, job, app["letter"])
                sent_to, msg_id = await asyncio.to_thread(mailer.send, user, job, app["letter"], files)
        except Exception as e:
            log.exception("send failed")
            await arun(db.set_status, uid, refnr, "draft", ["sending"], error=str(e)[:500])
            await q.message.reply_text(t(lang, "dr.send_failed", err=e))
            return
        await arun(db.set_status, uid, refnr, "sent", ["sending"],
                   sent_at=now_iso(), error=None, to_email=job["email"], message_id=msg_id)
        await clear_kb(q)
        await q.message.reply_text(t(lang, "dr.sent", to=esc(sent_to)) + (t(lang, "dr.dry") if DRY_RUN else "")
                                   + f"\n{job_line(job, app['letter'], lang)}",
                                   parse_mode="HTML", disable_web_page_preview=True)
