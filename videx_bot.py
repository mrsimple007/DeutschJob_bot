"""/videx: asks the questions of the official German visa form, stores the answers encrypted per profile,
fills videx.diplo.de in a headless browser and sends back the barcode PDF + the VIDEX save file.

Session state (which question is open) lives in ctx.user_data["vx"]; answers live in Supabase, encrypted.
Answer values are never logged."""
import asyncio, html, json
from datetime import datetime

from telegram import Update, InlineKeyboardButton as B, InlineKeyboardMarkup
from telegram.ext import ContextTypes

import crypto, db
import videx_spec as S
from db import arun
from config import TZ, log
from handlers import current_pid

esc = lambda x: html.escape(str(x if x is not None else ""))
PAGE = 12                                   # list buttons per page
_fill_lock = asyncio.Lock()                 # one Chromium at a time (memory)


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


async def _send(update: Update, text: str, kb=None):
    return await update.effective_message.reply_text(text[:4000], parse_mode="HTML", reply_markup=kb,
                                                     disable_web_page_preview=True)


# ------------------------------------------------------------------ entry
async def videx_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    pid = await current_pid(update, ctx)
    u = await arun(db.get_user, pid)
    saved = len(await arun(load_answers, pid))
    rows = [[B(v["label"] + ("" if v["ready"] else " · soon"), callback_data=f"vx:t:{k}")]
            for k, v in S.VISA_TYPES.items()]
    if saved:
        rows.append([B("🗑 Forget saved visa answers", callback_data="vx:forget")])
    await _send(update,
                f"🛂 <b>VIDEX visa form</b> · 👤 {esc(db.profile_name(u))}\n\n"
                "I ask the questions of the official form (videx.diplo.de), fill it in for you and send back "
                "the PDF with barcodes. You print it, sign it and bring it to your visa appointment. "
                "Nothing is submitted to the embassy.\n\n"
                f"Saved answers for this profile: <b>{saved}</b> (stored encrypted, removed by /delete).\n\n"
                "Choose the visa type:", InlineKeyboardMarkup(rows))


# ------------------------------------------------------------------ asking
def _q_kb(s: dict, q: S.Q, qi: int, lists: dict, page: int = 0, extra_rows=None) -> InlineKeyboardMarkup:
    rows = list(extra_rows or [])
    a = s.get("a") or {}
    sug = [x for x in (q.prefill(s.get("profile"), a) if q.prefill else []) if x]
    s["sug"] = []
    for x in sug[:2]:
        if q.kind == "country":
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
    t = (f"🛂 <b>{esc(q.sec)}</b> · {done}/{total} · 👤 {esc(s.get('name'))}\n\n<b>{esc(q.label)}</b>\n"
         f"{how}" + (f"\n<i>{esc(q.hint)}</i>" if q.hint else ""))
    if old not in (None, ""):
        t += f"\nCurrent answer: <code>{esc(old)}</code>"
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
    if q.key not in s.setdefault("hist", []):
        s["hist"].append(q.key)
    await arun(save_answers, s["pid"], s["a"])
    log.info("[videx] profile %s answered %s", s["pid"], q.key)
    await advance(update, ctx)


async def start_visa(update: Update, ctx, visa: str):
    pid = await current_pid(update, ctx)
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
    if done:
        await _send(update, f"Using your saved answers: {done}/{total} already filled.")
    await advance(update, ctx)


# ------------------------------------------------------------------ review / edit
async def review(update: Update, ctx):
    s = _sess(ctx)
    _, lists = await _lists(s["visa"])
    a = s["a"]
    done, total = S.progress(s["visa"], a)
    lines, sec = [], None
    for section, label, shown in S.summary_rows(s["visa"], a, lists):
        if section != sec:
            lines.append(f"\n<b>{esc(section)}</b>")
            sec = section
        lines.append(f"• {esc(label)}: <code>{esc(shown)}</code>")
    head = f"📋 <b>Review</b> · {S.VISA_TYPES[s['visa']]['label']} · 👤 {esc(s.get('name'))} · {done}/{total}\n"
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
    for section, label, shown in S.summary_rows(visa, a, lists):
        if section != sec:
            lines += ["", section.upper()]
            sec = section
        lines.append(f"  {label}: {shown}")
    return "\n".join(lines).encode()


async def do_fill(update: Update, ctx):
    from videx_fill import fill, FillError
    s = _sess(ctx)
    visa, a = s["visa"], s["a"]
    _, lists = await _lists(visa)
    if S.next_question(visa, a) is not None:
        return await review(update, ctx)
    wait = await _send(update, "⏳ Filling the VIDEX form… this takes about a minute."
                       + ("\n(Another form is being filled first.)" if _fill_lock.locked() else ""))
    msg = update.effective_message
    surname = S.to_form_text(a.get("surname") or "VISA").replace(" ", "_")[:30]
    stamp = datetime.now(TZ).strftime("%Y%m%d")
    try:
        async with _fill_lock:
            res = await asyncio.to_thread(fill, S.FORMS[S.form_of(visa)]["url"], S.actions(visa, a))
    except FillError as e:
        log.warning("[videx] fill failed for profile %s: %s problem(s)", s["pid"], len(e.problems))
        await _report_failure(msg, visa, a, lists, str(e), e.problems, e.screenshot)
        return
    except Exception:
        log.exception("[videx] fill crashed for profile %s", s["pid"])
        await _report_failure(msg, visa, a, lists, "Unexpected error while filling.", [], b"")
        return
    finally:
        try:
            await wait.delete()
        except Exception:
            pass
    await msg.reply_document(res["pdf"], filename=f"VIDEX_{surname}_{stamp}.pdf",
                             caption=(f"✅ VIDEX form for {s.get('name')}.\nCheck every page, print it, sign it and "
                                      "bring it to your appointment with your documents. Nothing was sent to the "
                                      "embassy.")[:1000])
    if res.get("save"):
        await msg.reply_document(res["save"], filename=res["save_name"] or f"VIDEX_{surname}.json",
                                 caption="VIDEX save file. To change something by hand: videx.diplo.de → "
                                         "“Daten importieren”.")
    notes = [f"• {esc(field_label(visa, f))}: {esc(why)}" for f, why in res.get("problems") or []]
    if S._int(a.get("kids")) > S.MAX_KIDS:
        notes.append("• Only the first child is on the form: add the others by hand.")
    if notes:
        await _send(update, "⚠️ Please check these on the PDF:\n" + "\n".join(notes))
    s["cur"] = None


async def _report_failure(msg, visa, a, lists, text, problems, shot):
    lines = [f"⚠️ <b>VIDEX could not be completed</b>\n{esc(text)}"]
    if problems:
        lines.append("\nFields:\n" + "\n".join(f"• <b>{esc(field_label(visa, f))}</b>: {esc(w)}"
                                                for f, w in problems[:25]))
    lines.append("\nFix the answer with ✏️ Edit and try again, or fill the form by hand with the answer sheet below.")
    await msg.reply_text("\n".join(lines)[:4000], parse_mode="HTML",
                         reply_markup=InlineKeyboardMarkup([[B("✏️ Edit an answer", callback_data="vx:e"),
                                                             B("🔁 Try again", callback_data="vx:f")]]))
    if shot:
        await msg.reply_document(shot, filename="videx_screen.png", caption="What the form showed.")
    await msg.reply_document(answer_sheet(visa, a, lists), filename="videx_answers.txt",
                             caption="All your answers, to fill the form by hand if needed.")


# ------------------------------------------------------------------ text answers
async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Free-text answer to the open VIDEX question. Ignores text when no question is open."""
    s = _sess(ctx)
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
    if act == "t":
        visa = parts[2]
        if not S.VISA_TYPES.get(visa, {}).get("ready"):
            return await cq.answer("This visa type comes next. Skilled worker is ready now.", show_alert=True)
        await cq.answer()
        return await start_visa(update, ctx, visa)
    if act == "forget":
        await cq.answer()
        return await _send(update, "Delete all saved VIDEX answers of this profile?", InlineKeyboardMarkup(
            [[B("🗑 Yes, delete", callback_data="vx:forget!"), B("Cancel", callback_data="vx:x")]]))
    if act == "forget!":
        pid = await current_pid(update, ctx)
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
