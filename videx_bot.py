"""/videx: asks the questions of the official German visa form, stores the answers encrypted per profile,
fills videx.diplo.de in a headless browser and sends back the barcode PDF + the VIDEX save file.

Session state (which question is open) lives in ctx.user_data["vx"]; answers live in Supabase, encrypted.
Answer values are never logged."""
import asyncio, html, json
from datetime import datetime

from telegram import Update, InlineKeyboardButton as B, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ApplicationHandlerStop

import crypto, db, llm
import videx_spec as S
from db import arun
from config import TZ, MAX_PROFILES, log
from handlers import current_pid, owned_profile

esc = lambda x: html.escape(str(x if x is not None else ""))
PAGE = 12                                   # list buttons per page
_fill_lock = asyncio.Lock()                 # one Chromium at a time (memory)
MAX_FILES, MAX_FILE_MB, MAX_TEXT = 8, 10, 30_000   # auto-fill inbox limits (held in memory only)
AI_WAIT_S = 150                             # max seconds the user waits for the AI extraction


# ------------------------------------------------------------------ storage
def load_answers(pid: int) -> dict:
    enc = db.get_videx_enc(pid)
    if not enc:
        return {}
    try:
        return json.loads(crypto.decrypt(enc)).get("answers") or {}
    except Exception:
        log.warning("[videx] could not decrypt saved answers of profile %s", pid)
        return {}


def save_answers(pid: int, a: dict) -> None:
    db.set_videx_enc(pid, crypto.encrypt(json.dumps({"v": 1, "answers": a}, ensure_ascii=False)))


async def _lists(visa: str):
    data = await asyncio.to_thread(S.form_data, S.form_of(visa))
    return data["rules"], data["lists"]


def _sess(ctx) -> dict:
    return ctx.user_data.get("vx") or {}


def _applicant(s: dict) -> str:
    """Applicant's name as entered for the form; the bot profile's name until it is answered."""
    a = s.get("a") or {}
    name = " ".join(x for x in (a.get("given"), a.get("surname")) if x)
    return name or s.get("name") or ""


async def _send(update: Update, text: str, kb=None):
    return await update.effective_message.reply_text(text[:4000], parse_mode="HTML", reply_markup=kb,
                                                     disable_web_page_preview=True)


# ------------------------------------------------------------------ clients (profiles of this Telegram account)
def client_name(p: dict, a: dict) -> str:
    """The client's name: from the saved visa answers (as in the passport), else the profile's name."""
    name = " ".join(x for x in (a.get("given"), a.get("surname")) if x)
    return name or db.profile_name(p)


async def clients(owner: int) -> list:
    """[(pid, name, saved answers)] of every profile this account manages, oldest first."""
    out = []
    for p in await arun(db.list_profiles, owner):
        a = await arun(load_answers, p["tg_id"])
        out.append((p["tg_id"], client_name(p, a), len(a)))
    return out


async def client_pick_kb(owner: int, prefix: str, new: bool = False) -> tuple:
    """(clients, keyboard) for choosing the client. Callbacks: <prefix>:pick:<pid>, <prefix>:newc."""
    cs = await clients(owner)
    rows = [[B(f"👤 {name[:34]} · {n} answer(s)" if n else f"👤 {name[:34]} · no answers yet",
               callback_data=f"{prefix}:pick:{pid}")] for pid, name, n in cs]
    if new and len(cs) < MAX_PROFILES:
        rows.append([B("➕ New client", callback_data=f"{prefix}:newc")])
    return cs, InlineKeyboardMarkup(rows)


async def picked_client(update: Update, ctx, key: str, raw: str):
    """The profile for a pick callback if this account manages it, else None. Remembers it under user_data[key]."""
    pid = int(raw) if raw.lstrip("-").isdigit() else None
    p = await owned_profile(update.effective_user.id, pid) if pid is not None else None
    if p:
        ctx.user_data[key] = pid
    return p


async def client_pid(update: Update, ctx, key: str) -> int:
    """The client chosen in this flow (still owned), else the active profile."""
    pid = ctx.user_data.get(key)
    if pid is not None and await owned_profile(update.effective_user.id, pid):
        return pid
    return await current_pid(update, ctx)


async def new_client(update: Update, ctx, key: str):
    """Creates an empty profile for a new client (not made active: job search stays on the current profile)."""
    owner = update.effective_user.id
    if len(await arun(db.list_profiles, owner)) >= MAX_PROFILES:
        return None
    pid = await arun(db.create_profile, owner)
    try:
        u = await arun(db.get_user, owner)
        if (u or {}).get("ui_lang"):
            await arun(db.update_user, pid, ui_lang=u["ui_lang"])
    except Exception:
        log.warning("[videx] could not set ui_lang on new profile %s", pid, exc_info=True)
    log.info("[videx] user %s created client profile %s", owner, pid)
    ctx.user_data[key] = pid
    return pid


# ------------------------------------------------------------------ entry
async def videx_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Step 1: whose visa form? With one profile, straight to that client's menu."""
    ctx.user_data.pop("vx", None)
    cs, kb = await client_pick_kb(update.effective_user.id, "vx", new=True)
    if len(cs) == 1:
        ctx.user_data["vx_pid"] = cs[0][0]
        return await client_menu(update, ctx, cs[0][0], only=True)
    await _send(update, "🛂 <b>VIDEX visa form</b>\n\nWhose form? Choose the client. Their answers are saved "
                        "encrypted on their profile and reused next time.", kb)


async def client_menu(update: Update, ctx, pid: int, only: bool = False):
    u = await arun(db.get_user, pid)
    a = await arun(load_answers, pid)
    saved = len(a)
    rows = [[B(v["label"] + ("" if v["ready"] else " · soon"), callback_data=f"vx:t:{k}")]
            for k, v in S.VISA_TYPES.items()]
    app = app_button(pid)
    if app:                                         # mini app: upload everything, review and edit on one screen
        rows.insert(0, [app])
    rows.append([B("🏦 Blocked account (Expatrio) guide", callback_data=f"ex:pick:{pid}")])
    if saved:
        rows.append([B("🗑 Forget saved visa answers", callback_data="vx:forget")])
    if not only:
        rows.append([B("👥 Other client", callback_data="vx:open")])
    elif len(await arun(db.list_profiles, update.effective_user.id)) < MAX_PROFILES:
        rows.append([B("➕ New client", callback_data="vx:newc")])
    await _send(update,
                f"🛂 <b>VIDEX visa form</b> · 👤 Client: <b>{esc(client_name(u, a))}</b>\n\n"
                "I ask the questions of the official form (videx.diplo.de), fill it in for you and send back "
                "the PDF with barcodes. You print it, sign it and bring it to your visa appointment. "
                "Nothing is submitted to the embassy.\n\n"
                f"Saved answers for this client: <b>{saved}</b> (stored encrypted, removed by /delete).\n\n"
                + ("📱 <b>Open VIDEX app</b>: upload your documents, check and edit all answers on one screen.\n"
                   "Or answer here in the chat: " if app else "")
                + "Choose the visa type:", InlineKeyboardMarkup(rows))


# ------------------------------------------------------------------ asking
def _q_kb(s: dict, q: S.Q, qi: int, lists: dict, page: int = 0, extra_rows=None) -> InlineKeyboardMarkup:
    rows = list(extra_rows or [])
    a = s.get("a") or {}
    sug = [x for x in (q.prefill(s.get("profile"), a) if q.prefill else []) if x]
    ai = (s.get("aisug") or {}).get(q.key)          # AI value marked "unsure": offered, never stored silently
    if ai and ai not in sug:
        sug.insert(0, ai)
    s["sug"] = []
    for x in sug[:2]:
        if q.kind in ("country", "list"):
            rows.append([B(f"✅ {S.label_of(q, x, lists)}", callback_data=f"vx:a:{qi}:{x}")])
        elif q.kind in ("text", "phone", "email", "date"):
            s["sug"].append(x)
            rows.append([B(f"✅ {str(x)[:40]}", callback_data=f"vx:s:{qi}:{len(s['sug']) - 1}")])
    if q.kind in ("list", "yesno", "count"):
        items = S.list_items(q, lists)
        chunk = items[page * PAGE:(page + 1) * PAGE]
        for i in range(0, len(chunk), 2):
            rows.append([B(lab[:32], callback_data=f"vx:a:{qi}:{k}") for k, lab in chunk[i:i + 2]])
        nav = []
        if page:
            nav.append(B("◀ More", callback_data=f"vx:p:{qi}:{page - 1}"))
        if (page + 1) * PAGE < len(items):
            nav.append(B("More ▶", callback_data=f"vx:p:{qi}:{page + 1}"))
        if nav:
            rows.append(nav)
    ctl = []
    if q.opt:
        ctl.append(B("⏭ Skip", callback_data=f"vx:k:{qi}"))
    if s.get("hist"):
        ctl.append(B("⬅ Back", callback_data="vx:b"))
    if ctl:
        rows.append(ctl)
    rows.append([B("📋 Review", callback_data="vx:r"), B("✖ Stop", callback_data="vx:x")])
    return InlineKeyboardMarkup(rows)


def _q_text(s: dict, q: S.Q, note: str = "") -> str:
    done, total = S.progress(s["visa"], s.get("a") or {})
    old = (s.get("a") or {}).get(q.key)
    how = {"country": "Type the country name.", "date": "Send the date as DD.MM.YYYY.",
           "list": "Tap an option.", "yesno": "Tap Yes or No.", "count": "Tap a number."}.get(q.kind, "Send the answer.")
    t = (f"🛂 <b>{esc(q.sec)}</b> · {done}/{total} · 👤 {esc(_applicant(s))}\n\n<b>{esc(q.label)}</b>\n"
         f"{how}" + (f"\n<i>{esc(q.hint)}</i>" if q.hint else ""))
    if old not in (None, ""):
        t += f"\nCurrent answer: <code>{esc(old)}</code>"
    if q.key in (s.get("aisug") or {}):
        t += "\n🤖 The AI wasn't sure about this one: check the suggestion before tapping it."
    bad = (s.get("aibad") or {}).get(q.key)
    if bad:
        t += f"\n🤖 The AI read <code>{esc(bad[0])}</code>, but it isn't valid: {esc(bad[1])}"
    return (f"⚠️ {esc(note)}\n\n" if note else "") + t


async def ask(update: Update, ctx, q: S.Q, note: str = "", page: int = 0, extra_rows=None):
    s = _sess(ctx)
    _, lists = await _lists(s["visa"])
    s["cur"] = q.key
    qi = S.index_of(s["visa"], q.key)
    await _send(update, _q_text(s, q, note), _q_kb(s, q, qi, lists, page, extra_rows))


async def advance(update: Update, ctx):
    s = _sess(ctx)
    if s.get("ret") == "review":
        s["ret"] = None
        return await review(update, ctx)
    q = S.next_question(s["visa"], s["a"])
    if q is None:
        s["cur"] = None
        return await review(update, ctx)
    await ask(update, ctx, q)


async def store(update: Update, ctx, q: S.Q, value: str):
    s = _sess(ctx)
    s["a"][q.key] = value
    for k in ("aisug", "aibad"):
        (s.get(k) or {}).pop(q.key, None)
    if q.key in s.get("ai", ()):
        s["ai"].remove(q.key)                       # now confirmed by the user
    if q.key not in s.setdefault("hist", []):
        s["hist"].append(q.key)
    await arun(save_answers, s["pid"], s["a"])
    log.info("[videx] profile %s answered %s", s["pid"], q.key)
    await advance(update, ctx)


async def start_visa(update: Update, ctx, visa: str):
    pid = await client_pid(update, ctx, "vx_pid")
    u = await arun(db.get_user, pid)
    try:
        await _lists(visa)
    except Exception:
        log.warning("[videx] VIDEX API unreachable", exc_info=True)
        return await _send(update, "VIDEX (videx.diplo.de) is not reachable right now. Please try again later.")
    ctx.user_data["vx"] = {"pid": pid, "visa": visa, "a": await arun(load_answers, pid), "hist": [],
                           "profile": (u or {}).get("profile") or {}, "name": db.profile_name(u), "cur": None}
    s = _sess(ctx)
    done, total = S.progress(visa, s["a"])
    await _send(update,
                (f"Saved answers for this profile: {done}/{total} already filled.\n\n" if done else "")
                + "How do you want to fill the form?\n\n"
                "🤖 <b>Auto</b>: send everything you have in one go (notes in any language, a photo of the passport "
                "data page, the school letter…). The AI drafts the answers, I check them with VIDEX's rules and ask "
                "only what's missing.\n✍️ <b>Questions</b>: I ask one question at a time.",
                InlineKeyboardMarkup([[B("🤖 Auto from text + photos", callback_data="vx:auto")],
                                      [B("✍️ Answer questions", callback_data="vx:man")]]))


# ------------------------------------------------------------------ AI auto-fill
def _inbox_line(s: dict) -> str:
    ib = s.get("inbox") or {}
    return f"📥 {len(ib.get('texts', []))} message(s), {len(ib.get('files', []))} file(s)"


_GO_KB = InlineKeyboardMarkup([[B("🧠 Analyse now", callback_data="vx:go"), B("✖ Stop", callback_data="vx:x")]])


async def start_collect(update: Update, ctx):
    s = _sess(ctx)
    s.update(mode="collect", cur=None, inbox={"texts": [], "files": []})
    await _send(update,
                "🤖 <b>Send me everything now</b>, as many messages as you like:\n"
                "• a photo or scan of the passport data page (with the two code lines at the bottom);\n"
                "• notes in any language: birth place, marital status, parents (names, birth dates, places), "
                "profession, home address, phone, email, school name and address, course dates, address in Germany, "
                "earlier stays in Germany…;\n"
                "• the school's enrolment letter, if you have it (photo or PDF).\n\n"
                "Then tap <b>🧠 Analyse now</b>.\n\n"
                "<i>The files go to Google's Gemini AI for reading (free tier: Google may use them to improve its "
                "products). They are kept in memory only until the analysis and not stored by the bot.</i>\n"
                "The questions about criminal record, deportation and disease are always asked separately.",
                _GO_KB)


async def _collect_ack(update: Update, s: dict):
    await _send(update, _inbox_line(s) + ". Send more, or tap 🧠 Analyse now.", _GO_KB)


async def on_media(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Photos/files for VIDEX auto-fill. Runs before the CV/attachment handlers and only takes over (stops them)
    while an auto-fill session is collecting; otherwise it does nothing."""
    s = _sess(ctx)
    if not s or s.get("mode") != "collect":
        return
    m = update.effective_message
    files = s["inbox"]["files"]
    if m.photo:
        obj, mime = m.photo[-1], "image/jpeg"
    elif m.document and ((m.document.mime_type or "").startswith("image/") or m.document.mime_type == "application/pdf"):
        obj, mime = m.document, m.document.mime_type
    else:
        await _send(update, "Please send photos, images or PDF files.", _GO_KB)
        raise ApplicationHandlerStop
    if len(files) >= MAX_FILES:
        await _send(update, f"That's the maximum of {MAX_FILES} files. Tap 🧠 Analyse now.", _GO_KB)
        raise ApplicationHandlerStop
    if (obj.file_size or 0) > MAX_FILE_MB * 1024 * 1024:
        await _send(update, f"That file is too large (max {MAX_FILE_MB} MB).", _GO_KB)
        raise ApplicationHandlerStop
    try:
        data = bytes(await (await obj.get_file()).download_as_bytearray())
    except Exception:
        log.warning("[videx] profile %s: could not download a file from Telegram", s["pid"], exc_info=True)
        await _send(update, "I couldn't download that file. Please send it again.", _GO_KB)
        raise ApplicationHandlerStop
    files.append((mime, data))
    if m.caption:
        s["inbox"]["texts"].append(m.caption)
    await _collect_ack(update, s)
    raise ApplicationHandlerStop


async def extract(visa: str, texts: list, files: list) -> tuple:
    """AI draft answers from notes + files [(mime, bytes)]. Returns (sure, unsure_suggestions, invalid), all
    validated with VIDEX's rules. Raises llm.GeminiBusy or another error when the AI fails. Used by chat and app."""
    rules, lists = await _lists(visa)
    parts = [S.ai_prompt(visa, lists)]
    if texts:
        parts.append("APPLICANT NOTES:\n" + "\n\n".join(texts))
    parts += [llm.gtypes.Part.from_bytes(data=d, mime_type=mime) for mime, d in files]
    data = await asyncio.to_thread(llm.gemini_json, parts, "videx-extract", AI_WAIT_S)
    if isinstance(data, list) and data:
        data = data[0]
    data = data if isinstance(data, dict) else {}
    raw = data.get("answers") if isinstance(data.get("answers"), dict) else {}
    unsure = {k for k in (data.get("unsure") or []) if isinstance(k, str)}
    clean, bad = S.ai_accept(visa, raw, rules, lists)
    sure = {k: v for k, v in clean.items() if k not in unsure}
    sug = {k: v for k, v in clean.items() if k in unsure and v != ""}
    return sure, sug, bad


async def analyse(update: Update, ctx):
    s = _sess(ctx)
    ib = s.get("inbox") or {}
    if not ib.get("texts") and not ib.get("files"):
        return await _send(update, "Nothing received yet. Send notes or a passport photo first.", _GO_KB)
    visa = s["visa"]
    s["mode"] = "busy"                              # a second tap on Analyse is ignored meanwhile
    wait = await _send(update, "🧠 Reading your information… this can take up to a minute.")
    log.info("[videx] profile %s: AI extraction from %s text(s), %s file(s)", s["pid"], len(ib["texts"]),
             len(ib["files"]))
    try:
        sure, sug, bad = await extract(visa, ib["texts"], ib["files"])
    except llm.GeminiBusy:
        s["mode"] = "collect"
        log.warning("[videx] profile %s: Gemini busy during extraction", s["pid"])
        return await _send(update, "⏳ Google's AI (Gemini) is overloaded right now. Your messages are kept: tap "
                                   "🧠 Analyse now again in a few minutes.", _GO_KB)
    except Exception:
        s["mode"] = "collect"
        log.warning("[videx] profile %s: AI extraction failed", s["pid"], exc_info=True)
        return await _send(update, "The AI couldn't read this. Tap 🧠 Analyse now to retry, or ✖ Stop and answer "
                                   "the questions instead.", _GO_KB)
    finally:
        try:
            await wait.delete()
        except Exception:
            pass
    s["aisug"] = sug
    s["aibad"] = bad
    s["a"].update(sure)
    s["ai"] = sorted(set(s.get("ai") or []) | set(sure))
    s.update(mode=None, inbox=None)                 # drop the photos from memory
    await arun(save_answers, s["pid"], s["a"])
    log.info("[videx] profile %s: AI filled %s answer(s), %s unsure, %s invalid (keys: %s)", s["pid"], len(sure),
             len(s["aisug"]), len(bad), ",".join(sorted(sure)))
    done, total = S.progress(visa, s["a"])
    lines = [f"🤖 Filled <b>{len(sure)}</b> answers from your information ({done}/{total} done)."]
    if s["aisug"]:
        lines.append(f"🤔 {len(s['aisug'])} were hard to read: I'll ask them with the AI's reading as a suggestion.")
    if bad:
        lines.append(f"⚠️ {len(bad)} didn't pass VIDEX's rules, so I'll ask them again.")
    lines.append(f"I'll now ask the {total - done} remaining question(s)"
                 + (", including the declarations, which I always ask you." if "crim" not in s["a"] else "."))
    lines.append("Answers marked 🤖 in the review came from the AI: compare them with the passport.")
    await _send(update, "\n".join(lines))
    await advance(update, ctx)


# ------------------------------------------------------------------ review / edit
async def review(update: Update, ctx):
    s = _sess(ctx)
    _, lists = await _lists(s["visa"])
    a = s["a"]
    done, total = S.progress(s["visa"], a)
    lines, sec = [], None
    ai = set(s.get("ai") or [])
    for section, label, shown, key in S.summary_rows(s["visa"], a, lists):
        if section != sec:
            lines.append(f"\n<b>{esc(section)}</b>")
            sec = section
        lines.append(f"{'🤖' if key in ai else '•'} {esc(label)}: <code>{esc(shown)}</code>")
    head = f"📋 <b>Review</b> · {S.VISA_TYPES[s['visa']]['label']} · 👤 {esc(_applicant(s))} · {done}/{total}\n"
    if ai & {q.key for q in S.applicable(s["visa"], a)}:
        head += "🤖 = read by the AI: compare with the passport and documents.\n"
    notes = []
    if S._int(a.get("kids")) > S.MAX_KIDS:
        notes.append("You have more than one child: the web form has one child row, so add the others by hand "
                     "on the printout or at the appointment.")
    chunks = [head]                                 # split on whole lines: a cut inside <code> breaks Telegram HTML
    for line in lines:
        if len(chunks[-1]) + len(line) > 3500:
            chunks.append("")
        chunks[-1] += line + "\n"
    for c in chunks[:-1]:
        await _send(update, c)
    rows = []
    if done == total:
        rows.append([B("✅ Fill VIDEX form now", callback_data="vx:f")])
    else:
        rows.append([B(f"▶️ Continue ({total - done} left)", callback_data="vx:c")])
    rows.append([B("✏️ Edit an answer", callback_data="vx:e"), B("✖ Close", callback_data="vx:x")])
    await _send(update, chunks[-1] + ("\n\n⚠️ " + "\n⚠️ ".join(esc(n) for n in notes) if notes else ""),
                InlineKeyboardMarkup(rows))


def _sections(visa: str, a: dict) -> list:
    out = []
    for q in S.applicable(visa, a):
        if q.sec not in out:
            out.append(q.sec)
    return out


# ------------------------------------------------------------------ filling
def field_label(visa: str, fid: str) -> str:
    """Question label for a form field id (falls back to the id)."""
    for q in S.questions(visa):
        if q.field and (fid == q.field or fid.startswith(q.field + ".")):
            return q.label
    return fid


def answer_sheet(visa: str, a: dict, lists: dict) -> bytes:
    lines, sec = [f"VIDEX answers · {S.VISA_TYPES[visa]['label']}", f"Form: {S.FORMS[S.form_of(visa)]['url']}", ""], None
    for section, label, shown, _ in S.summary_rows(visa, a, lists):
        if section != sec:
            lines += ["", section.upper()]
            sec = section
        lines.append(f"  {label}: {shown}")
    return "\n".join(lines).encode()


async def do_fill(update: Update, ctx):
    s = _sess(ctx)
    visa, a = s["visa"], s["a"]
    if S.next_question(visa, a) is not None:
        return await review(update, ctx)
    await deliver_fill(ctx.bot, update.effective_chat.id, s["pid"], visa, a, _applicant(s))
    s["cur"] = None


def app_button(pid: int, label: str = "📱 Open VIDEX app"):
    """Web App button for the mini app, or None when it is not configured (WEBAPP_URL)."""
    from config import WEBAPP_ON, WEBAPP_URL
    if not WEBAPP_ON:
        return None
    from telegram import WebAppInfo
    return B(label, web_app=WebAppInfo(f"{WEBAPP_URL}/videx/?pid={pid}"))


async def deliver_fill(bot, chat_id: int, pid: int, visa: str, a: dict, applicant: str, from_app: bool = False):
    """Fills videx.diplo.de and sends the PDF + save file to the chat, or the failure report.
    from_app: the request came from the mini app, so the fix buttons reopen the app instead of the chat flow."""
    from videx_fill import fill, FillError
    _, lists = await _lists(visa)
    wait = await bot.send_message(chat_id, "⏳ Filling the VIDEX form… this takes about a minute."
                                  + ("\n(Another form is being filled first.)" if _fill_lock.locked() else ""))
    surname = S.to_form_text(a.get("surname") or "VISA").replace(" ", "_")[:30]
    stamp = datetime.now(TZ).strftime("%Y%m%d")
    try:
        async with _fill_lock:
            res = await asyncio.to_thread(fill, S.FORMS[S.form_of(visa)]["url"], S.actions(visa, a))
    except FillError as e:
        log.warning("[videx] fill failed for profile %s: %s problem(s)", pid, len(e.problems))
        await _report_failure(bot, chat_id, pid, visa, a, lists, str(e), e.problems, e.screenshot, from_app)
        return
    except Exception:
        log.exception("[videx] fill crashed for profile %s", pid)
        await _report_failure(bot, chat_id, pid, visa, a, lists, "Unexpected error while filling.", [], b"", from_app)
        return
    finally:
        try:
            await wait.delete()
        except Exception:
            pass
    await bot.send_document(chat_id, res["pdf"], filename=f"VIDEX_{surname}_{stamp}.pdf",
                            caption=(f"✅ VIDEX form for {applicant}.\nCheck every page, print it, sign it and "
                                     "bring it to your appointment with your documents. Nothing was sent to the "
                                     "embassy.")[:1000])
    if res.get("save"):
        await bot.send_document(chat_id, res["save"], filename=res["save_name"] or f"VIDEX_{surname}.json",
                                caption="VIDEX save file. To change something by hand: videx.diplo.de → "
                                        "“Daten importieren”.")
    notes = [f"• {esc(field_label(visa, f))}: {esc(why)}" for f, why in res.get("problems") or []]
    if S._int(a.get("kids")) > S.MAX_KIDS:
        notes.append("• Only the first child is on the form: add the others by hand.")
    if notes:
        await bot.send_message(chat_id, "⚠️ Please check these on the PDF:\n" + "\n".join(notes), parse_mode="HTML")


async def _report_failure(bot, chat_id, pid, visa, a, lists, text, problems, shot, from_app=False):
    lines = [f"⚠️ <b>VIDEX could not be completed</b>\n{esc(text)}"]
    if problems:
        lines.append("\nFields:\n" + "\n".join(f"• <b>{esc(field_label(visa, f))}</b>: {esc(w)}"
                                                for f, w in problems[:25]))
    app = app_button(pid, "📱 Fix in the app") if from_app else None
    if app:
        lines.append("\nFix the answer in the app and create the PDF again, or fill the form by hand with the "
                     "answer sheet below.")
        kb = InlineKeyboardMarkup([[app]])
    else:
        lines.append("\nFix the answer with ✏️ Edit and try again, or fill the form by hand with the answer sheet below.")
        kb = InlineKeyboardMarkup([[B("✏️ Edit an answer", callback_data="vx:e"), B("🔁 Try again", callback_data="vx:f")]])
    await bot.send_message(chat_id, "\n".join(lines)[:4000], parse_mode="HTML", reply_markup=kb)
    if shot:
        await bot.send_document(chat_id, shot, filename="videx_screen.png", caption="What the form showed.")
    await bot.send_document(chat_id, answer_sheet(visa, a, lists), filename="videx_answers.txt",
                            caption="All your answers, to fill the form by hand if needed.")


# ------------------------------------------------------------------ text answers
async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Free-text answer to the open VIDEX question. Ignores text when no question is open."""
    s = _sess(ctx)
    if s and s.get("mode") == "collect":
        t = update.effective_message.text or ""
        ib = s["inbox"]
        if sum(map(len, ib["texts"])) + len(t) > MAX_TEXT:
            return await _send(update, "That's enough text. Tap 🧠 Analyse now.", _GO_KB)
        ib["texts"].append(t)
        return await _collect_ack(update, s)
    if not s or not s.get("cur"):
        return
    visa = s["visa"]
    q = next(x for x in S.questions(visa) if x.key == s["cur"])
    rules, lists = await _lists(visa)
    raw = update.effective_message.text or ""
    if q.kind in ("list", "yesno", "count"):
        return await ask(update, ctx, q, note="Please tap one of the buttons.")
    if q.kind == "country":
        hits = S.match_country(raw, lists)
        if len(hits) == 1:
            return await store(update, ctx, q, hits[0])
        if not hits:
            return await ask(update, ctx, q, note="I couldn't find that country. Try the English name.")
        qi = S.index_of(visa, q.key)
        rows = [[B(f"👉 {S.label_of(q, k, lists)}", callback_data=f"vx:a:{qi}:{k}")] for k in hits]
        return await ask(update, ctx, q, note="Which one did you mean?", extra_rows=rows)
    ok, val = S.check(q, raw, rules)
    if not ok:
        return await ask(update, ctx, q, note=val)
    await store(update, ctx, q, val)


# ------------------------------------------------------------------ buttons
async def on_videx(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    cq = update.callback_query
    parts = cq.data.split(":", 3)
    act = parts[1]
    if act == "open":
        await cq.answer()
        return await videx_cmd(update, ctx)
    if act == "pick":
        p = await picked_client(update, ctx, "vx_pid", parts[2] if len(parts) > 2 else "")
        if not p:
            return await cq.answer("That client was not found. Open /videx again.", show_alert=True)
        await cq.answer()
        ctx.user_data.pop("vx", None)
        try:
            await cq.edit_message_reply_markup(None)
        except Exception:
            pass
        return await client_menu(update, ctx, p["tg_id"])
    if act == "newc":
        pid = await new_client(update, ctx, "vx_pid")
        if pid is None:
            return await cq.answer(f"You have the maximum of {MAX_PROFILES} profiles. Delete one in /profiles.",
                                   show_alert=True)
        await cq.answer("New client created")
        ctx.user_data.pop("vx", None)
        return await client_menu(update, ctx, pid)
    if act == "t":
        visa = parts[2]
        if not S.VISA_TYPES.get(visa, {}).get("ready"):
            return await cq.answer("This visa type comes next. Skilled worker and Language course are ready now.", show_alert=True)
        await cq.answer()
        return await start_visa(update, ctx, visa)
    if act == "forget":
        await cq.answer()
        u = await arun(db.get_user, await client_pid(update, ctx, "vx_pid"))
        a = await arun(load_answers, (u or {}).get("tg_id"))
        return await _send(update, f"Delete all saved VIDEX answers of <b>{esc(client_name(u, a))}</b>?", InlineKeyboardMarkup(
            [[B("🗑 Yes, delete", callback_data="vx:forget!"), B("Cancel", callback_data="vx:x")]]))
    if act == "forget!":
        pid = await client_pid(update, ctx, "vx_pid")
        await arun(db.set_videx_enc, pid, None)
        ctx.user_data.pop("vx", None)
        await cq.answer("Deleted")
        return await cq.edit_message_text("🗑 Saved VIDEX answers deleted.")

    s = _sess(ctx)
    if act == "x":
        await cq.answer()
        ctx.user_data.pop("vx", None)
        try:
            await cq.edit_message_reply_markup(None)
        except Exception:
            pass
        return await _send(update, "Stopped. Your answers are saved; open /videx to continue." if s else "OK.")
    if not s:
        return await cq.answer("This VIDEX session has ended. Open /videx again.", show_alert=True)
    if act not in ("a", "s", "k", "p"):
        await cq.answer()
    visa = s["visa"]
    qs = S.questions(visa)

    def current(qi_str):
        try:
            q = qs[int(qi_str)]
        except (ValueError, IndexError):
            return None
        return q if q.key == s.get("cur") else None

    if act in ("a", "s", "k", "p"):
        q = current(parts[2])
        if q is None:
            return await cq.answer("That question is no longer open.")
        await cq.answer()
        _, lists = await _lists(visa)
        if act == "p":
            page = int(parts[3])
            return await cq.edit_message_reply_markup(_q_kb(s, q, int(parts[2]), lists, page))
        if act == "a":
            val = parts[3]
            valid = ({k for k, *_ in lists.get("land") or []} if q.kind == "country"
                     else {k for k, _ in S.list_items(q, lists)})
            if val not in valid:
                return
        elif act == "s":
            try:
                raw = s.get("sug", [])[int(parts[3])]
            except (ValueError, IndexError):
                return
            rules, _ = await _lists(visa)
            ok, val = S.check(q, raw, rules)
            if not ok:
                return await ask(update, ctx, q, note=val)
        else:
            if not q.opt:
                return
            val = ""
        try:
            await cq.edit_message_text(f"✅ {esc(q.label)}: <code>{esc(S.label_of(q, val, lists))}</code>",
                                       parse_mode="HTML")
        except Exception:
            pass
        return await store(update, ctx, q, val)
    if act == "b":
        if s.get("hist"):
            key = s["hist"].pop()
            return await ask(update, ctx, next(q for q in qs if q.key == key))
        return
    if act == "r":
        s["cur"] = None
        return await review(update, ctx)
    if act == "c":
        return await advance(update, ctx)
    if act == "e":
        s["cur"] = None
        secs = _sections(visa, s["a"])
        rows = [[B(x, callback_data=f"vx:es:{i}") for i, x in enumerate(secs)][j:j + 3] for j in range(0, len(secs), 3)]
        return await _send(update, "Which section?", InlineKeyboardMarkup(rows))
    if act == "es":
        secs = _sections(visa, s["a"])
        sec = secs[int(parts[2])] if parts[2].isdigit() and int(parts[2]) < len(secs) else None
        if not sec:
            return
        rows = [[B(("✓ " if q.key in s["a"] else "• ") + q.label[:40], callback_data=f"vx:q:{S.index_of(visa, q.key)}")]
                for q in S.applicable(visa, s["a"]) if q.sec == sec]
        return await _send(update, f"<b>{esc(sec)}</b>: which answer?", InlineKeyboardMarkup(rows[:60]))
    if act == "q":
        try:
            q = qs[int(parts[2])]
        except (ValueError, IndexError):
            return
        s["ret"] = "review"
        return await ask(update, ctx, q)
    if act == "f":
        return await do_fill(update, ctx)
    if act == "auto":
        return await start_collect(update, ctx)
    if act == "man":
        s.update(mode=None, inbox=None)
        return await advance(update, ctx)
    if act == "go":
        if s.get("mode") != "collect":
            return
        return await analyse(update, ctx)
