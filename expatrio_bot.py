"""/expatrio: a step-by-step copy-paste guide for opening an Expatrio blocked account (Sperrkonto), the proof of
funds for a German visa.

Nothing is automated on expatrio.com and nothing is sent there: the applicant fills the pages on their own phone
and does the parts only they may do (accept the terms, create their login, pay, verify the passport by IDnow or
Postident). Values come from the profile's saved /videx answers, so they match the visa form.

Part 1 (the steps before the account: profession, age, amount, duration) was mapped on expatrio.com on 2026-12-10.
Part 2 (the application after "Accept and apply now") is behind a login and is NOT mapped yet: it lists the values
Expatrio is expected to ask for, marked "check on the page".

First step: whose account (the client = one of the account's profiles). Choices (profession, months, monthly
amount) live in ctx.user_data["ex"] only. Answer values are never logged."""
import asyncio, html
from datetime import date

from telegram import Update, InlineKeyboardButton as B, InlineKeyboardMarkup
from telegram.ext import ContextTypes

import videx_spec as S
from db import arun
from config import log

esc = lambda x: html.escape(str(x if x is not None else ""))

START_URL = "https://www.expatrio.com/xp/?hsLang=en#/exploration-redirect?package=STANDALONE_BA"
HELP_URL = "https://help.expatrio.com/hc/en-us/categories/115000435691-Blocked-Account"
MONTHLY_DEFAULT = 1100            # EUR per month we recommend (business choice, above Expatrio's minimum)
MONTHLY_MIN = 992                 # what Expatrio's calculator shows as required for most visas (2026-12-10)
MONTHLY_CHOICES = (1100, 992, 1200)
MONTHS_CHOICES = (1, 3, 4, 6, 9, 12)
MONTHS_DEFAULT = 12
SETUP_FEE, FEE_PER_MONTH = 119, 9  # Expatrio "Blocked account only" fees as shown on 2026-12-10

# Expatrio's own options on the "profession" step (exact labels, 2026-12-10), with the VIDEX answer prefix of the
# matching reference block (language school "lc_", employer "") or None when VIDEX has none.
PROFESSIONS = [
    ("University student (Bachelor)", None), ("University student (Master)", None), ("Exchange student", None),
    ("Language student", "lc_"), ("PhD Student", None), ("Studienkolleg", None), ("Study applicant", None),
    ("Employee", ""), ("Intern", None), ("Apprentice", None), ("Chancenkarte (Opportunity Card)", None),
    ("Job Seeker", None), ("Au Pair", None), ("Family Reunion", None),
]
NEEDED = ("surname", "given", "dob", "nat", "pass_no", "pass_until", "street", "city")


# ------------------------------------------------------------------ pure helpers (tested)
def total(monthly: int, months: int) -> dict:
    blocked = monthly * months
    service = FEE_PER_MONTH * months
    return {"blocked": blocked, "setup": SETUP_FEE, "service": service, "transfer": blocked + SETUP_FEE + service}


def eur(n: int) -> str:
    return f"€{n:,}".replace(",", " ")


def age_on(dob: str, today: date = None) -> str:
    """Age in years from DD.MM.YYYY, or "" when unknown (VIDEX allows 00 for an unknown day / month)."""
    try:
        d, m, y = (int(x) for x in (dob or "").split("."))
    except ValueError:
        return ""
    if not y:
        return ""
    today = today or date.today()
    return str(today.year - y - ((today.month, today.day) < (m or 1, d or 1)))


def phone_plus(p: str) -> str:
    """VIDEX stores +998 as 00998; Expatrio wants the + form."""
    p = (p or "").strip()
    return "+" + p[2:] if p.startswith("00") else p


def _q(key: str):
    for visa in ("language", "skilled"):
        for q in S.questions(visa):
            if q.key == key:
                return q
    return None


def show(a: dict, key: str, lists: dict) -> str:
    """Readable saved answer, or "" when not saved."""
    v = a.get(key)
    if v in (None, ""):
        return ""
    q = _q(key)
    if q is None:
        return str(v)
    if q.kind == "phone":
        return phone_plus(v)
    shown = S.label_of(q, v, lists)
    return "" if shown == "—" else shown


def _line(label: str, value: str, missing: str = "not saved: copy from your passport") -> str:
    return f"• {esc(label)}: <code>{esc(value)}</code>" if value else f"• {esc(label)}: <i>{esc(missing)}</i>"


def guide(a: dict, lists: dict, prof: int, months: int, monthly: int, today: date = None) -> list:
    """The guide as Telegram HTML messages (each under 4000 characters)."""
    label, prefix = PROFESSIONS[prof]
    t = total(monthly, months)
    age = age_on(a.get("dob"), today)
    kids = S._int(a.get("kids"))
    family = a.get("family_join") == "y"
    p1 = [
        "🏦 <b>Expatrio blocked account: step by step</b>",
        "Tap a grey value to copy it. You fill the pages yourself on expatrio.com; the bot sends nothing there.",
        "",
        "<b>Part 1 · Before the account</b>",
        f"1. Open: {START_URL}",
        "2. Cookie banner: your choice. Tap <b>Let's go</b>.",
        f"3. Profession: <b>{esc(label)}</b>",
        "4. Health insurance: <b>I will get Insurance later</b> (blocked account only).",
        "5. Age: " + (f"<code>{age}</code>" if age else "<i>your age in years</i>"),
        "6. Dependents: <b>" + ("Yes" if (kids or family) else "No") + "</b>"
        + (" <i>(Yes only if they come with you)</i>" if kids and not family else ""),
        f"7. Blocked Amount per month: <code>{monthly}</code> EUR",
        f"   Duration of stay: <b>{months} months</b>",
        f"   The page should then show: blocked {eur(t['blocked'])} + set-up fee {eur(t['setup'])} + service fee "
        f"{eur(t['service'])} = <b>{eur(t['transfer'])}</b> to transfer.",
        "8. Insurance offer: <b>Skip this step</b>.",
        "9. Read the terms. If you agree, tick the first box yourself (the marketing box is optional) and tap "
        "<b>Accept and apply now</b>.",
    ]
    if monthly < MONTHLY_MIN:
        p1.append(f"⚠️ {monthly} EUR/month is below the {MONTHLY_MIN} EUR most visas need.")

    p2 = [
        "<b>Part 2 · Account and application</b>",
        "<i>This part is behind Expatrio's login and the bot has not mapped it yet: the field names may differ. "
        "Check every field on the page against your passport.</i>",
        "",
        "<b>Account</b>",
        _line("Email", show(a, "email", lists), "your email (you get a confirmation link)"),
        "• Login: <i>create it yourself and never share it, not even with this bot</i>",
        "",
        "<b>Personal data (exactly as in the passport)</b>",
        _line("First name(s)", show(a, "given", lists)),
        _line("Surname", show(a, "surname", lists)),
        _line("Date of birth", show(a, "dob", lists)),
        _line("Place of birth", show(a, "pob", lists)),
        _line("Country of birth", show(a, "cob", lists)),
        _line("Nationality", show(a, "nat", lists)),
        _line("Sex", show(a, "sex", lists)),
        _line("Phone", show(a, "phone", lists), "with country code, e.g. +998…"),
        "",
        "<b>Passport</b>",
        _line("Passport number", show(a, "pass_no", lists)),
        _line("Issue date", show(a, "pass_from", lists)),
        _line("Valid until", show(a, "pass_until", lists)),
        _line("Issuing country", show(a, "pass_state", lists)),
        _line("Issued by", show(a, "pass_by", lists)),
        "• Upload: <i>a clear photo or scan of the passport data page</i>",
        "",
        "<b>Home address</b>",
        _line("Street and number", " ".join(x for x in (show(a, "street", lists), show(a, "house", lists)) if x),
              "as in your documents"),
        _line("Apartment / extra", show(a, "addr_extra", lists), "skip if none"),
        _line("Postal code", show(a, "zip", lists), "as in your documents"),
        _line("City", show(a, "city", lists), "as in your documents"),
        _line("Country", show(a, "country", lists), "as in your documents"),
    ]
    who = {"lc_": "Language school", "": "Employer"}.get(prefix)
    if who is not None:
        k, doc = prefix, "as in your letter / contract"
        p2 += ["", f"<b>{who} in Germany</b> (if asked)",
               _line("Name", show(a, f"{k}org_name", lists), doc),
               _line("City", show(a, f"{k}org_city", lists), doc),
               _line("Planned arrival", show(a, f"{k}arrival", lists), "DD.MM.YYYY")]
    else:
        p2 += ["", "<b>University / school / employer in Germany</b> (if asked)",
               "• <i>as in your admission letter or contract</i>"]

    p3 = [
        "<b>Part 3 · Only you can do this</b>",
        "1. Confirm your email (link from Expatrio).",
        f"2. Transfer <b>{eur(t['transfer'])}</b> from your bank, with the exact bank details and reference "
        "Expatrio shows you. Your bank may charge its own fees on top.",
        "3. Expatrio sends the <b>blocked account confirmation</b> (Sperrkonto-Bestätigung) after the money "
        "arrives. Bring it to the visa appointment.",
        "4. In /videx, answer “How will you pay your living costs” with <code>SPERRKONTO</code>.",
        "5. After you arrive in Germany: verify your passport (IDnow video call or Postident at a post office) and "
        "activate the account in the Expatrio app to get the monthly payouts.",
        "",
        f"Fees and rules can change: the amount on Expatrio's page counts. Help: {HELP_URL}",
    ]
    return ["\n".join(p) for p in (p1, p2, p3)]


# ------------------------------------------------------------------ bot
def _kb_prof() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[B(PROFESSIONS[i][0][:32], callback_data=f"ex:p:{i}")
                                  for i in (j, j + 1) if i < len(PROFESSIONS)]
                                 for j in range(0, len(PROFESSIONS), 2)])


def _kb_months() -> InlineKeyboardMarkup:
    bs = [B(f"{m} month" + ("s" if m > 1 else "") + (" ✓" if m == MONTHS_DEFAULT else ""), callback_data=f"ex:m:{m}")
          for m in MONTHS_CHOICES]
    return InlineKeyboardMarkup([bs[i:i + 3] for i in range(0, len(bs), 3)])


def _kb_monthly() -> InlineKeyboardMarkup:
    lab = {MONTHLY_DEFAULT: f"{MONTHLY_DEFAULT} € (recommended)", MONTHLY_MIN: f"{MONTHLY_MIN} € (minimum)"}
    return InlineKeyboardMarkup([[B(lab.get(x, f"{x} €"), callback_data=f"ex:a:{x}")] for x in MONTHLY_CHOICES])


async def _send(update: Update, text: str, kb=None):
    return await update.effective_message.reply_text(text[:4000], parse_mode="HTML", reply_markup=kb,
                                                     disable_web_page_preview=True)


async def _edit(cq, text: str):
    try:
        await cq.edit_message_text(text, parse_mode="HTML")
    except Exception:
        pass


def _who(s: dict) -> str:
    return f"👤 Client: <b>{esc(s.get('name') or '')}</b>\n"


async def expatrio_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Step 1: whose blocked account? With one profile, straight to the questions."""
    import videx_bot as V
    ctx.user_data.pop("ex", None)
    cs, kb = await V.client_pick_kb(update.effective_user.id, "ex")
    if len(cs) == 1:
        return await start(update, ctx, cs[0][0], cs[0][1])
    await _send(update, "🏦 <b>Expatrio blocked account</b>\n\nWhose account? Choose the client. The guide uses "
                        "their saved /videx answers.", kb)


async def start(update: Update, ctx, pid: int, name: str):
    ctx.user_data["ex"] = {"pid": pid, "name": name}
    await _send(update,
                "🏦 <b>Expatrio blocked account</b>\n" + _who(ctx.user_data["ex"]) + "\n"
                "A German visa for study, a language course or job search needs proof of money: a blocked account "
                "(Sperrkonto). I make a step-by-step guide for expatrio.com with your saved /videx answers to copy. "
                "You fill the pages and pay yourself; I send nothing to Expatrio.\n\n"
                "<b>What are you going to Germany as?</b> (the same choice as on Expatrio)", _kb_prof())


async def on_expatrio(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    cq = update.callback_query
    parts = (cq.data or "").split(":")
    act = parts[1] if len(parts) > 1 else ""
    if act == "open":
        await cq.answer()
        return await expatrio_cmd(update, ctx)
    if act == "pick":
        import videx_bot as V
        p = await V.picked_client(update, ctx, "ex_pid", parts[2] if len(parts) > 2 else "")
        if not p:
            return await cq.answer("That client was not found. Open /expatrio again.", show_alert=True)
        await cq.answer()
        try:
            await cq.edit_message_reply_markup(None)
        except Exception:
            pass
        a = await arun(V.load_answers, p["tg_id"])
        return await start(update, ctx, p["tg_id"], V.client_name(p, a))
    s = ctx.user_data.get("ex")
    if not s:
        return await cq.answer("This guide has ended. Open /expatrio again.", show_alert=True)
    try:
        val = int(parts[2])
    except (IndexError, ValueError):
        return await cq.answer()
    await cq.answer()
    if act == "p" and 0 <= val < len(PROFESSIONS):
        s["prof"] = val
        await _edit(cq, f"✅ Profession: <b>{esc(PROFESSIONS[val][0])}</b>")
        return await _send(update, _who(s) + "<b>How many months will you stay?</b> (Expatrio's “Duration of stay”; most visas "
                                   "ask for 12)", _kb_months())
    if act == "m" and val in MONTHS_CHOICES and "prof" in s:
        s["months"] = val
        await _edit(cq, f"✅ Duration: <b>{val} months</b>")
        return await _send(update, _who(s) + f"<b>How much per month?</b>\nWe recommend {MONTHLY_DEFAULT} €. Expatrio shows "
                                   f"{MONTHLY_MIN} € as the minimum for most visas; more gives a buffer, but all of it "
                                   "stays blocked and is paid out monthly after you arrive.", _kb_monthly())
    if act == "a" and val in MONTHLY_CHOICES and "months" in s:
        s["monthly"] = val
        await _edit(cq, f"✅ Per month: <b>{val} €</b>")
        return await send_guide(update, ctx)


async def send_guide(update: Update, ctx):
    import videx_bot
    s = ctx.user_data.get("ex") or {}
    pid = s["pid"]
    a = await arun(videx_bot.load_answers, pid)
    try:
        lists = (await asyncio.to_thread(S.form_data, "national"))["lists"]
    except Exception:
        log.warning("[expatrio] VIDEX lists unreachable: codes shown instead of names")
        lists = {}
    for i, msg in enumerate(guide(a, lists, s["prof"], s["months"], s["monthly"])):
        await _send(update, (_who(s) if i == 0 else "") + msg)
    missing = [k for k in NEEDED if not a.get(k)]
    rows = [[B("🔁 Change choices", callback_data=f"ex:pick:{pid}"), B("👥 Other client", callback_data="ex:open")]]
    if missing:
        rows.insert(0, [B("🛂 Save passport data in /videx", callback_data=f"vx:pick:{pid}")])
    await _send(update, ("Some values are not saved yet. Answer them once in /videx and they show up here and on "
                         "the visa form.\n\n" if missing else "")
                + "Good luck with the account! Open /expatrio again any time.", InlineKeyboardMarkup(rows))
    log.info("[expatrio] guide sent for profile %s (%d value(s) missing)", pid, len(missing))
    ctx.user_data.pop("ex", None)
