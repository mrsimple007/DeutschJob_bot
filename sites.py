"""Site memory for website application forms: what happened on each website (host) last time, so batch runs skip
sites that keep blocking and try sites that worked before first. Also detects the application system (ATS:
Personio, softgarden, ...) behind a page, for the stats.

One row per host in deutschjob_webfill_sites (schema.sql section 14). No personal data: host, counters, last
reason, ATS name. When the table is missing or Supabase fails, the memory works in-process only (lost on restart).

Rules (batch runs only; a tap on "🤖 Fill the website form" always tries):
- 'ok' (a form was found) resets the failure streaks.
- hard reasons (bot check, country block, login, CAPTCHA, unreachable) count against the host of the page where
  they happened. 2 in a row with no success since -> skipped.
- soft reasons (no form, no send button, unfinished form, error) count against the job link's host: an aggregator
  page may still lead to good forms, so 4 in a row -> skipped.
- a skipped host is tried again after RETRY_DAYS (sites change, and a proxy may lift a country block).
- 'gone' (404 / 410) is about one job ad, not the site: not remembered."""
import re
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional
from urllib.parse import urlparse

import db
from db import arun
from config import log

HARD = {"bot_check", "geo", "login", "captcha", "unreachable"}
NOT_REMEMBERED = {"gone"}
HARD_LIMIT, SOFT_LIMIT = 2, 4
RETRY_DAYS = 14

ATS = [                                   # (name, pattern on the page URL / host, pattern in the HTML)
    ("personio", r"\.jobs\.personio\.(de|com)", r"personio\.(de|com)"),
    ("softgarden", r"\.softgarden\.io|softgarden\.de", r"softgarden\.(io|de)"),
    ("join", r"(^|\.)join\.com", r"join\.com/(companies|api)"),
    ("recruitee", r"\.recruitee\.com", r"recruitee\.com"),
    ("dvinci", r"\.dvinci-hr\.com|\.dvinci\.de", r"dvinci"),
    ("onlyfy", r"onlyfy\.(jobs|io)|\.prescreenapp\.io", r"onlyfy|prescreen"),
    ("rexx", r"rexx-systems\.com|\.rexx-recruitment", r"rexx-systems"),
    ("smartrecruiters", r"smartrecruiters\.com", r"smartrecruiters\.com"),
    ("workday", r"myworkdayjobs\.com|\.workday\.com", r"myworkdayjobs"),
    ("successfactors", r"successfactors\.(com|eu)|jobs\.sap\.com", r"successfactors"),
    ("greenhouse", r"greenhouse\.io", r"greenhouse\.io"),
    ("lever", r"lever\.co", r"jobs\.lever\.co"),
    ("workable", r"workable\.com", r"workable\.com"),
    ("teamtailor", r"teamtailor\.com", r"teamtailor"),
    ("umantis", r"umantis\.com", r"umantis"),
    ("concludis", r"concludis\.de", r"concludis"),
    ("talention", r"talention\.(de|com)", r"talention"),
    ("hrworks", r"hrworks\.de", r"hrworks"),
    ("jobylon", r"jobylon\.com", r"jobylon"),
]
_ATS = [(n, re.compile(u, re.I), re.compile(r"""(?:src|action|href)\s*=\s*["'][^"']*(?:""" + h + ")", re.I))
        for n, u, h in ATS]            # HTML: only where the page loads or posts to the system (not a mention)

_mem: dict = {}                           # host -> row
_loaded = False
_db_ok = True                             # False after a DB error: memory only, warned once


def host(url: str) -> str:
    try:
        h = (urlparse(url or "").hostname or "").lower()
    except ValueError:
        return ""
    return h[4:] if h.startswith("www.") else h


def ats_of(url: str, html: str = "") -> Optional[str]:
    """Name of the application system behind the page, from its URL first, then from its HTML (script / form
    sources), or None."""
    h = host(url)
    for name, u, _ in _ATS:
        if h and u.search(h):
            return name
    if html:
        for name, _, hp in _ATS:
            if hp.search(html):
                return name
    return None


def _db_failed(what: str, e: Exception):
    global _db_ok
    if _db_ok:
        log.warning("[sites] %s failed (%s): site memory works without the database until restart. "
                    "Run schema.sql section 14 if the table is missing.", what, type(e).__name__)
    _db_ok = False


async def load():
    """Reads the memory once per process. Never raises."""
    global _loaded
    if _loaded:
        return
    _loaded = True
    try:
        for r in await arun(db.sites_all):
            _mem[r["host"]] = r
        log.info("[sites] %d website(s) remembered", len(_mem))
    except Exception as e:
        _db_failed("load", e)


def _row(h: str) -> dict:
    return _mem.setdefault(h, {"host": h, "ok_n": 0, "hard_n": 0, "soft_n": 0, "last_reason": None, "ats": None,
                               "updated_at": None})


def _fresh(r: dict, now: datetime) -> bool:
    try:
        t = datetime.fromisoformat(str(r.get("updated_at")).replace("Z", "+00:00"))
    except ValueError:
        return False
    return now - t < timedelta(days=RETRY_DAYS)


def verdict(url: str, now: Optional[datetime] = None) -> Optional[str]:
    """The reason to skip this link in a batch run (the last reason seen on its host), or None to try it."""
    r = _mem.get(host(url))
    if not r or not _fresh(r, now or datetime.now(timezone.utc)):
        return None
    if r.get("hard_n", 0) >= HARD_LIMIT or r.get("soft_n", 0) >= SOFT_LIMIT:
        return r.get("last_reason") or "blocked"
    return None


def order(jobs: list, url_of: Callable[[dict], str]) -> tuple:
    """Batch-run candidates: drops links whose site keeps failing and puts sites that worked before first (the
    given order is kept otherwise). Returns (jobs, {reason: n} of the dropped ones)."""
    from collections import Counter
    kept, dropped = [], Counter()
    for j in jobs:
        why = verdict(url_of(j) or "")
        if why:
            dropped[why] += 1
        else:
            kept.append(j)
    kept.sort(key=lambda j: -min((_mem.get(host(url_of(j) or "")) or {}).get("ok_n", 0), 1))
    return kept, dropped


async def record(url: str, outcome: str, at_url: str = "", ats: Optional[str] = None):
    """Remembers one result. url: the link the run started from; at_url: the page where it ended (form page or
    blocking page). outcome: 'ok' or a webfill.Blocked reason / 'failed'. Never raises."""
    if outcome in NOT_REMEMBERED:
        return
    start, end = host(url), host(at_url) or host(url)
    if not start:
        return
    now = datetime.now(timezone.utc).isoformat()
    touched = []
    if outcome == "ok":
        for h in dict.fromkeys([start, end]):
            r = _row(h)
            r.update(ok_n=r["ok_n"] + 1, hard_n=0, soft_n=0, last_reason="ok", updated_at=now)
            touched.append(r)
    elif outcome in HARD:
        r = _row(end)                                    # the page that blocked, not an aggregator that linked to it
        r.update(hard_n=r["hard_n"] + 1, last_reason=outcome, updated_at=now)
        touched.append(r)
    else:
        r = _row(start)
        r.update(soft_n=r["soft_n"] + 1, last_reason=outcome, updated_at=now)
        touched.append(r)
    if ats:
        _row(end)["ats"] = ats
        if _row(end) not in touched:
            touched.append(_row(end))
    log.info("[sites] %s -> %s%s", start if start == end else f"{start} -> {end}", outcome,
             f" ({ats})" if ats else "")
    if not _db_ok:
        return
    try:
        await arun(db.site_upsert, [dict(r) for r in touched])
    except Exception as e:
        _db_failed("save", e)
