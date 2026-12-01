"""VIDEX mini app (Telegram Web App): upload documents, AI fill, review and edit every answer on one screen,
then create the PDF, which arrives in the chat.

Runs inside the bot's process (aiohttp on WEBAPP_PORT), started from main.py only when WEBAPP_URL is set.
Every API call must carry Telegram's signed initData (header X-Telegram-Init-Data); it is checked with the bot
token from the environment, and the profile must belong to that Telegram user. All form logic (which questions
apply, validation, AI extraction) stays in videx_spec / videx_bot, so the chat and the app behave the same.
Answer values and uploaded files are never logged; files live in memory only until the AI has read them."""
import asyncio, hashlib, hmac, json, time
from collections import defaultdict
from pathlib import Path
from urllib.parse import parse_qsl

from aiohttp import web

import config, db, llm
import videx_spec as S
import videx_bot as V
from db import arun
from config import WEBAPP_PORT, WEBAPP_URL, log

STATIC = Path(__file__).resolve().parent / "webapp"
INIT_MAX_AGE_S = 24 * 3600                   # initData older than this is refused
# No visible file count limit. MAX_FILES is only an abuse guard; the page shrinks photos before upload.
MAX_FILES, MAX_FILE_MB, MAX_TOTAL_MB = 60, 20, 120
BATCH_MB = 12                                # raw bytes per Gemini request (inline limit ~20 MB after base64)
MAX_TEXT = V.MAX_TEXT
ANALYSES_PER_DAY = 15                        # per profile (Gemini quota and cost guard)
JOB_KEEP_S = 3600                            # finished scan results are kept this long for a reopened page
MIMES = {"image/jpeg", "image/png", "image/webp", "image/heic", "image/heif", "application/pdf"}

# AI marks per profile, in memory only: {pid: {"ai": set(keys), "sug": {key: value}, "bad": {key: (raw, why)}}}
_meta: dict = defaultdict(lambda: {"ai": set(), "sug": {}, "bad": {}})
_busy: set = set()                           # profiles with an analysis or fill running
_quota: dict = {}                            # pid -> (yyyy-mm-dd, count)
# AI scan per profile, run in the background so a closed or reloaded page loses nothing:
# {pid: {"status": "running" | "done" | "error", "step": int, "steps": int, "result": {...}, "error": str, "t": time}}
_jobs: dict = {}
_runner = None


# ------------------------------------------------------------------ auth
def check_init_data(init_data: str, bot_key: str = None, now: float = None):
    """Telegram Web App initData -> user dict, or None if the signature or age is wrong.
    https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app"""
    bot_key = bot_key or config.TELEGRAM_TOKEN
    try:
        pairs = dict(parse_qsl(init_data or "", keep_blank_values=True, strict_parsing=True))
    except ValueError:
        return None
    got = pairs.pop("hash", "")
    if not got:
        return None
    data_check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    sig_key = hmac.new(b"WebAppData", bot_key.encode(), hashlib.sha256).digest()
    want = hmac.new(sig_key, data_check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(want, got):
        return None
    try:
        if (now or time.time()) - int(pairs.get("auth_date", "0")) > INIT_MAX_AGE_S:
            return None
        user = json.loads(pairs.get("user") or "{}")
    except (ValueError, TypeError):
        return None
    return user if isinstance(user, dict) and isinstance(user.get("id"), int) else None


async def _auth(request) -> tuple:
    """(owner Telegram id, profile row) or raises 401/403."""
    user = check_init_data(request.headers.get("X-Telegram-Init-Data", ""))
    if not user:
        raise web.HTTPUnauthorized(text=json.dumps({"error": "auth"}), content_type="application/json")
    owner = user["id"]
    raw = request.query.get("pid", "")
    pid = int(raw) if raw.lstrip("-").isdigit() else None
    if pid is None:
        o = await arun(db.get_user, owner)
        pid = (o or {}).get("active_profile") or owner
    p = await arun(db.get_user, pid)
    if not p or not (p["tg_id"] == owner or p.get("owner_id") == owner):
        raise web.HTTPForbidden(text=json.dumps({"error": "profile"}), content_type="application/json")
    return owner, p


def _visa(request, body=None) -> str:
    v = (body or {}).get("visa") or request.query.get("visa", "")
    if not S.VISA_TYPES.get(v, {}).get("ready"):
        raise web.HTTPBadRequest(text=json.dumps({"error": "visa"}), content_type="application/json")
    return v


def _err(status: int, msg: str):
    return web.json_response({"error": msg}, status=status)


def _sync_chat_session(app, owner: int, pid: int, a: dict):
    """Keep an open chat /videx session of the same profile on the same answers, so it can't overwrite them."""
    ptb = app.get("ptb")
    s = ((ptb.user_data.get(owner) if ptb else None) or {}).get("vx")
    if s and s.get("pid") == pid:
        s["a"] = a


# ------------------------------------------------------------------ state for the page
def _question(q, a, lists, m) -> dict:
    d = {"key": q.key, "label": q.label, "kind": q.kind, "hint": q.hint, "opt": q.opt,
         "value": a.get(q.key), "answered": q.key in a,
         "shown": S.label_of(q, a.get(q.key), lists) if q.key in a else "",
         "ai": q.key in m["ai"], "never_ai": q.key in S.NEVER_AI}
    if q.kind in ("list", "yesno", "count"):
        d["options"] = [[k, lab] for k, lab in S.list_items(q, lists)]
    if q.key in m["sug"]:
        d["suggest"] = [m["sug"][q.key], S.label_of(q, m["sug"][q.key], lists)]
    if q.key in m["bad"]:
        d["bad"] = list(m["bad"][q.key])
    return d


async def _state(p: dict, visa: str, with_countries: bool = False) -> dict:
    pid = p["tg_id"]
    a = await arun(V.load_answers, pid)
    _, lists = await V._lists(visa)
    m = _meta[pid]
    sections, by_sec = [], {}
    for q in S.applicable(visa, a):
        if q.sec not in by_sec:
            by_sec[q.sec] = {"name": q.sec, "questions": []}
            sections.append(by_sec[q.sec])
        by_sec[q.sec]["questions"].append(_question(q, a, lists, m))
    done, total = S.progress(visa, a)
    name = " ".join(x for x in (a.get("given"), a.get("surname")) if x) or db.profile_name(p)
    job = _jobs.get(pid)
    out = {"visa": visa, "visa_label": S.VISA_TYPES[visa]["label"], "applicant": name, "done": done, "total": total,
           "sections": sections, "busy": pid in _busy, "ui": p.get("ui_lang") or "en",
           "job": {k: job[k] for k in ("status", "step", "steps", "result", "error") if k in job} if job else None}
    if with_countries:
        out["countries"] = [[k, en] for k, de, en in lists.get("land") or []]
    return out


# ------------------------------------------------------------------ handlers
def _page_headers() -> dict:
    return {"Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'self'; script-src 'self' https://telegram.org; "
                                       "style-src 'self'; img-src 'self' data: blob:; connect-src 'self'; "
                                       "frame-ancestors https://web.telegram.org https://*.telegram.org",
            "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"}


async def page(request):
    return web.FileResponse(STATIC / "videx.html", headers=_page_headers())


async def api_init(request):
    owner, p = await _auth(request)
    visas = [[k, v["label"]] for k, v in S.VISA_TYPES.items() if v["ready"]]
    return web.json_response({"visas": visas, "profile": db.profile_name(p), "ui": p.get("ui_lang") or "en",
                              "saved": len(await arun(V.load_answers, p["tg_id"]))})


async def api_state(request):
    owner, p = await _auth(request)
    visa = _visa(request)
    try:
        return web.json_response(await _state(p, visa, with_countries=True))
    except Exception:
        log.warning("[videx-app] state failed for profile %s", p["tg_id"], exc_info=True)
        return _err(503, "videx_unreachable")


async def api_answer(request):
    """{visa, key, value}: value null = remove the answer; "" = skip (optional questions only)."""
    owner, p = await _auth(request)
    try:
        body = await request.json()
    except Exception:
        return _err(400, "json")
    if not isinstance(body, dict):
        return _err(400, "json")
    visa = _visa(request, body)
    pid, key, raw = p["tg_id"], str(body.get("key") or ""), body.get("value")
    q = next((x for x in S.questions(visa) if x.key == key and x.kind != "fixed"), None)
    if q is None:
        return _err(400, "key")
    if raw is not None and not isinstance(raw, str):
        return _err(400, "value")
    rules, lists = await V._lists(visa)
    a = await arun(V.load_answers, pid)
    if q not in S.applicable(visa, a):
        return _err(409, "not_applicable")
    error = None
    if raw is None:
        a.pop(key, None)
    elif raw.strip() == "":
        if q.opt:
            a[key] = ""
        else:
            a.pop(key, None)
    elif q.kind in ("list", "yesno", "count"):
        if raw not in {k for k, _ in S.list_items(q, lists)}:
            error = "Not one of the options."
        else:
            a[key] = raw
    elif q.kind == "country":
        hits = S.match_country(raw, lists)
        if len(hits) == 1:
            a[key] = hits[0]
        else:
            error = ("Country not found. Pick it from the list." if not hits else
                     "Several countries match: " + ", ".join(S.label_of(q, h, lists) for h in hits))
    else:
        ok, val = S.check(q, raw, rules)
        if ok:
            a[key] = val
        else:
            error = val
    if error is None:
        m = _meta[pid]
        m["sug"].pop(key, None)
        m["bad"].pop(key, None)
        m["ai"].discard(key)                         # confirmed or changed by the user
        await arun(V.save_answers, pid, a)
        _sync_chat_session(request.app, owner, pid, a)
        log.info("[videx-app] profile %s answered %s", pid, key)
    st = await _state(p, visa)
    st["error"] = error
    st["key"] = key
    return web.json_response(st)


def _batches(files: list) -> list:
    """Split [(mime, bytes)] into Gemini requests of at most BATCH_MB raw bytes each (one big file = own batch)."""
    out, cur, size = [], [], 0
    for f in files:
        n = len(f[1])
        if cur and size + n > BATCH_MB * 1024 * 1024:
            out.append(cur)
            cur, size = [], 0
        cur.append(f)
        size += n
    if cur:
        out.append(cur)
    return out


async def _run_scan(app, owner: int, pid: int, visa: str, notes: str, files: list):
    """Background AI scan; the profile stays busy until the answers are saved."""
    try:
        await _scan(app, owner, pid, visa, notes, files)
    except Exception:
        log.exception("[videx-app] profile %s: scan crashed", pid)
        _jobs[pid].update(status="error", error="ai_failed", t=time.time())
    finally:
        files.clear()                                  # drop the documents from memory
        _busy.discard(pid)


async def _scan(app, owner: int, pid: int, visa: str, notes: str, files: list):
    """Batches -> merged answers -> saved. Readings that disagree between documents become suggestions."""
    job = _jobs[pid]
    batches = _batches(files) or [[]]
    job["steps"] = len(batches)
    sure, sug, bad = {}, {}, {}
    try:
        for i, batch in enumerate(batches):
            job["step"] = i + 1
            texts = [notes] if notes.strip() and i == 0 else []
            if not texts and not batch:
                continue
            s1, g1, b1 = await V.extract(visa, texts, batch)
            for k, v in s1.items():
                if k in sure and sure[k] != v:          # two documents disagree: let the user choose
                    sug[k] = sure.pop(k)
                elif k not in sug:
                    sure[k] = v
            for k, v in g1.items():
                if k not in sure:
                    sug.setdefault(k, v)
            for k, v in b1.items():
                if k not in sure and k not in sug:
                    bad.setdefault(k, v)
    except llm.GeminiBusy:
        _busy.discard(pid)                              # free before the page sees the end
        job.update(status="error", error="ai_busy", t=time.time())
        return
    except Exception:
        log.warning("[videx-app] profile %s: AI extraction failed", pid, exc_info=True)
        _busy.discard(pid)                              # free before the page sees the end
        job.update(status="error", error="ai_failed", t=time.time())
        return
    a = await arun(V.load_answers, pid)
    a.update(sure)
    await arun(V.save_answers, pid, a)
    _sync_chat_session(app, owner, pid, a)
    m = _meta[pid]
    m["ai"] |= set(sure)
    m["sug"].update(sug)
    m["bad"].update(bad)
    _busy.discard(pid)                              # free before the page sees the end
    job.update(status="done", result={"filled": len(sure), "unsure": len(sug), "invalid": len(bad)}, t=time.time())
    log.info("[videx-app] profile %s: AI filled %s, %s unsure, %s invalid in %s part(s) (keys: %s)", pid, len(sure),
             len(sug), len(bad), len(batches), ",".join(sorted(sure)))


class _UploadError(Exception):
    def __init__(self, status: int, code: str):
        super().__init__(code)
        self.status, self.code = status, code


async def _read_upload(request) -> tuple:
    """(visa, notes, [(mime, bytes)], total bytes) from a multipart upload, or from a plain form with notes only.
    Files are read in chunks so an oversized one stops early. Raises _UploadError."""
    if not request.content_type.startswith("multipart/"):
        try:
            form = await request.post()
        except Exception:
            raise _UploadError(400, "upload")
        return str(form.get("visa") or "")[:20], str(form.get("notes") or "")[:MAX_TEXT], [], 0
    visa, notes, files, total = None, "", [], 0
    try:
        reader = await request.multipart()
        async for part in reader:
            if part.name == "visa":
                visa = (await part.text())[:20]
            elif part.name == "notes":
                notes = (await part.text())[:MAX_TEXT]
            elif part.name == "file":
                mime = (part.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                if mime not in MIMES:
                    raise _UploadError(415, "type")
                if len(files) >= MAX_FILES:
                    raise _UploadError(413, "count")
                data = bytearray()
                while True:
                    chunk = await part.read_chunk(256 * 1024)
                    if not chunk:
                        break
                    data += chunk
                    total += len(chunk)
                    if len(data) > MAX_FILE_MB * 1024 * 1024:
                        raise _UploadError(413, "size")
                    if total > MAX_TOTAL_MB * 1024 * 1024:
                        raise _UploadError(413, "total")
                files.append((mime, bytes(data)))
    except (_UploadError, web.HTTPException):
        raise
    except Exception:
        raise _UploadError(400, "upload")
    return visa, notes, files, total


async def api_analyse(request):
    """multipart: visa, notes, file* (images / PDF). Starts the AI scan in the background and returns at once;
    the page polls /api/scan. The scan finishes even if the page is closed."""
    owner, p = await _auth(request)
    pid = p["tg_id"]
    if pid in _busy:
        return _err(429, "busy")
    today = time.strftime("%Y-%m-%d")
    day, n = _quota.get(pid, (today, 0))
    n = n if day == today else 0
    if n >= ANALYSES_PER_DAY:
        return _err(429, "quota")
    try:
        visa, notes, files, total = await _read_upload(request)
    except _UploadError as e:
        return _err(e.status, e.code)
    visa = _visa(request, {"visa": visa})
    if not notes.strip() and not files:
        return _err(400, "empty")
    _busy.add(pid)
    _quota[pid] = (today, n + 1)
    _jobs[pid] = {"status": "running", "step": 0, "steps": 0, "t": time.time()}
    log.info("[videx-app] profile %s: AI scan of %s text chars, %s file(s), %s KB", pid, len(notes), len(files),
             total // 1024)
    t = asyncio.get_running_loop().create_task(_run_scan(request.app, owner, pid, visa, notes, files))
    request.app["tasks"].add(t)
    t.add_done_callback(request.app["tasks"].discard)
    return web.json_response({"started": True, "job": {"status": "running", "step": 0, "steps": 0}})


async def api_scan(request):
    """Progress of the background scan; with status "done" the new form state is included."""
    owner, p = await _auth(request)
    pid = p["tg_id"]
    job = _jobs.get(pid)
    if job and job["status"] != "running" and time.time() - job.get("t", 0) > JOB_KEEP_S:
        _jobs.pop(pid, None)
        job = None
    if not job:
        return web.json_response({"job": None})
    out = {"job": {k: job[k] for k in ("status", "step", "steps", "result", "error") if k in job}}
    if job["status"] == "done" and request.query.get("visa"):
        out["state"] = await _state(p, _visa(request))
    return web.json_response(out)


async def api_export(request):
    """Sends the answers as a JSON file to the chat (keys, questions, values, sections)."""
    owner, p = await _auth(request)
    try:
        body = await request.json()
    except Exception:
        body = {}
    visa = _visa(request, body if isinstance(body, dict) else {})
    pid = p["tg_id"]
    a = await arun(V.load_answers, pid)
    if not a:
        return _err(409, "nothing")
    _, lists = await V._lists(visa)
    name = " ".join(x for x in (a.get("given"), a.get("surname")) if x) or db.profile_name(p)
    rows = [{"section": sec, "question": label, "key": key, "value": a.get(key), "shown": shown}
            for sec, label, shown, key in S.summary_rows(visa, a, lists) if key in a]
    done, total = S.progress(visa, a)
    doc = {"format": "jobsimple-videx-answers", "version": 1, "visa": visa, "visa_label": S.VISA_TYPES[visa]["label"],
           "applicant": name, "exported_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "complete": done == total,
           "answered": done, "questions": total, "answers": rows}
    data = json.dumps(doc, ensure_ascii=False, indent=2).encode()
    surname = S.to_form_text(a.get("surname") or "VISA").replace(" ", "_")[:30]
    ptb = request.app.get("ptb")
    try:
        await ptb.bot.send_document(db.chat_id(p) or owner, data, filename=f"VIDEX_answers_{surname}.json",
                                    caption=f"💾 VIDEX answers for {name} ({done}/{total}). Keep this file private: "
                                            "it contains passport data.")
    except Exception:
        log.warning("[videx-app] profile %s: could not send the JSON", pid, exc_info=True)
        return _err(502, "send")
    log.info("[videx-app] profile %s: answers exported (%s)", pid, len(rows))
    return web.json_response({"sent": True})


async def api_fill(request):
    """Starts filling videx.diplo.de in the background; the PDF (or the problem report) arrives in the chat."""
    owner, p = await _auth(request)
    try:
        body = await request.json()
    except Exception:
        body = {}
    visa = _visa(request, body if isinstance(body, dict) else {})
    pid = p["tg_id"]
    a = await arun(V.load_answers, pid)
    if S.next_question(visa, a) is not None:
        return _err(409, "incomplete")
    if pid in _busy:
        return _err(429, "busy")
    ptb = request.app.get("ptb")
    chat = db.chat_id(p) or owner
    name = " ".join(x for x in (a.get("given"), a.get("surname")) if x) or db.profile_name(p)
    _busy.add(pid)

    async def run():
        try:
            await V.deliver_fill(ptb.bot, chat, pid, visa, a, name, from_app=True)
        except Exception:
            log.exception("[videx-app] fill task failed for profile %s", pid)
        finally:
            _busy.discard(pid)

    t = asyncio.get_running_loop().create_task(run())
    request.app["tasks"].add(t)
    t.add_done_callback(request.app["tasks"].discard)
    log.info("[videx-app] profile %s: fill started", pid)
    return web.json_response({"started": True})


async def api_forget(request):
    """Deletes all saved VIDEX answers of this profile (same as "Forget saved visa answers" in the chat)."""
    owner, p = await _auth(request)
    pid = p["tg_id"]
    if pid in _busy:
        return _err(429, "busy")
    await arun(db.set_videx_enc, pid, None)
    _meta.pop(pid, None)
    _jobs.pop(pid, None)
    ptb = request.app.get("ptb")
    ud = (ptb.user_data.get(owner) if ptb else None) or {}
    if (ud.get("vx") or {}).get("pid") == pid:
        ud.pop("vx", None)                           # end an open chat session so it can't save the old answers
    log.info("[videx-app] profile %s: saved answers deleted", pid)
    return web.json_response({"ok": True})


async def api_forget_ai(request):
    """Clears the 🤖 marks (after the user checked everything)."""
    owner, p = await _auth(request)
    _meta.pop(p["tg_id"], None)
    return web.json_response({"ok": True})


# ------------------------------------------------------------------ app
@web.middleware
async def _errors(request, handler):
    try:
        return await handler(request)
    except web.HTTPException:
        raise
    except Exception:
        log.exception("[videx-app] %s %s failed", request.method, request.path)
        return _err(500, "server")


async def _redirect(request):
    raise web.HTTPFound("/videx/" + (f"?{request.query_string}" if request.query_string else ""))


async def _health(request):
    return web.Response(text="ok")


def make_app(ptb=None) -> web.Application:
    app = web.Application(client_max_size=(MAX_TOTAL_MB + 2) * 1024 * 1024, middlewares=[_errors])
    app["ptb"], app["tasks"] = ptb, set()
    app.router.add_get("/videx/", page)
    app.router.add_get("/videx", _redirect)
    app.router.add_static("/videx/static/", STATIC, show_index=False)
    app.router.add_get("/videx/api/init", api_init)
    app.router.add_get("/videx/api/state", api_state)
    app.router.add_post("/videx/api/answer", api_answer)
    app.router.add_post("/videx/api/analyse", api_analyse)
    app.router.add_post("/videx/api/fill", api_fill)
    app.router.add_post("/videx/api/forget_ai", api_forget_ai)
    app.router.add_post("/videx/api/forget", api_forget)
    app.router.add_get("/videx/api/scan", api_scan)
    app.router.add_post("/videx/api/export", api_export)
    app.router.add_get("/healthz", _health)
    return app


async def start(ptb) -> None:
    """Called from the bot's post_init: serves the mini app in the bot's own event loop."""
    global _runner
    _runner = web.AppRunner(make_app(ptb), access_log=None)   # no access log: URLs carry profile ids
    await _runner.setup()
    await web.TCPSite(_runner, "0.0.0.0", WEBAPP_PORT).start()
    log.info("[videx-app] serving on port %s, public URL %s/videx/", WEBAPP_PORT, WEBAPP_URL)


async def stop(ptb=None) -> None:
    if _runner:
        await _runner.cleanup()
