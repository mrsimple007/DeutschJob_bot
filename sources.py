"""Job sources next to the Bundesagentur (jobs.py).

- Arbeitnow (Germany): free public API, no key. Its ads contain no email address, so these jobs are link-only:
  shown in /search with an "Open" link, never auto-applied. Cached in memory for CACHE_TTL_H.
- NAV Arbeidsplassen (Norway): NAV's official job-ad feed (pam-stilling-feed). `nav_sync` runs every 30 minutes
  (only while a test profile searches Norway), keeps the English-language ACTIVE ads in deutschjob_nav_ads and removes
  ads that become inactive or expire (NAV's API terms). The application email comes from the ad's contactList.

For now both are switched on only for test profiles (TEST_PROFILE_IDS); other profiles use the Bundesagentur only.

Job dicts have the keys of jobs.find_jobs plus "source" and "country". refnr is prefixed per source ("an:", "no:")
and short enough for Telegram button data."""
import asyncio, hashlib, re, time
from collections import Counter
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from typing import Optional

import httpx

import db
from config import (ARBEITNOW_ON, ARBEITNOW_URL, ARBEITNOW_MAX_PAGES, NAV_FEED_BASE, NAV_FEED_TOKEN,
                    NAV_FIRST_SYNC_DAYS, NAV_MAX_PAGES_PER_SYNC, CACHE_TTL_H, COUNTRIES, TEST_PROFILE_IDS,
                    log)
from jobs import find_jobs_cached, clean_html, is_bad_email, pick_email, MAX_TITLES

UA = {"User-Agent": "JobSimple-bot/1.0 (job search for candidates)"}
DESC_MAX = 6000


def _safe_url(u, fallback: str) -> str:
    """Only http(s) links go into Telegram URL buttons (anything else makes the send fail)."""
    u = str(u or "").strip()
    return u if re.match(r"^https?://[^\s]+$", u) else fallback


# ------------------------------------------------------------------ profile settings
def is_test(u: Optional[dict]) -> bool:
    """New sources (Norway, Arbeitnow) and website forms are switched on only for test profiles: a profile id in
    TEST_PROFILE_IDS, or any profile of a Telegram account listed there (extra profiles have their own ids)."""
    u = u or {}
    return u.get("tg_id") in TEST_PROFILE_IDS or (u.get("owner_id") or 0) in TEST_PROFILE_IDS


def allowed_countries(u: Optional[dict]) -> list:
    return list(COUNTRIES) if is_test(u) else ["de"]


def countries(u: Optional[dict]) -> list:
    raw = ((u or {}).get("search_countries") or "de").split(",")
    return [c for c in allowed_countries(u) if c in raw] or ["de"]


async def norway_wanted() -> bool:
    for pid in TEST_PROFILE_IDS:
        own = await db.arun(db.list_profiles, pid) if pid > 0 else []      # an account: all its profiles
        for u in own or [await db.arun(db.get_user, pid)]:
            if u and "no" in countries(u):
                return True
    return False


def where_text(u: Optional[dict]) -> str:
    return " + ".join(f"🇩🇪 {(u or {}).get('location') or 'all of Germany'}" if c == "de" else "🇳🇴 all of Norway"
                      for c in countries(u))


# ------------------------------------------------------------------ title matching
_FILLER = {"m/w/d", "mwd", "w/m/d", "and", "und", "the", "for", "all", "genders", "der", "die", "das"}


def title_terms(titles: list) -> list:
    """Each title becomes a list of significant words; a job matches a title when it contains all of them."""
    out = []
    for t in titles or []:
        ws = [w for w in re.split(r"[^\wäöüßæøå+#]+", str(t).lower()) if len(w) >= 3 and w not in _FILLER]
        if ws and ws not in out:
            out.append(ws)
    return out


def title_match(job_title: str, terms: list) -> bool:
    t = (job_title or "").lower()
    return any(all(w in t for w in ws) for ws in terms)


async def titles_en(u: dict) -> list:
    """English versions of the profile's job titles (new CVs have them; older profiles are translated once)."""
    from llm import translate_titles_sync
    p = u.get("profile") or {}
    if p.get("job_titles_en"):
        return p["job_titles_en"]
    de = (p.get("job_titles") or [])[:MAX_TITLES]
    if not de:
        return []
    try:
        en = await asyncio.to_thread(translate_titles_sync, de, 60)
    except Exception:
        log.warning("[sources] could not translate job titles of profile %s", u.get("tg_id"), exc_info=True)
        return []
    if en:
        p["job_titles_en"] = en
        await db.arun(db.update_user, u["tg_id"], profile=p)
        log.info("[sources] profile %s: English job titles %s", u.get("tg_id"), en)
    return en


# ------------------------------------------------------------------ Arbeitnow (Germany, link-only)
_DE_PLACES = {
    "berlin", "hamburg", "munich", "münchen", "muenchen", "cologne", "köln", "koeln", "frankfurt", "stuttgart",
    "düsseldorf", "duesseldorf", "dortmund", "essen", "leipzig", "bremen", "dresden", "hannover", "hanover",
    "nuremberg", "nürnberg", "nuernberg", "duisburg", "bochum", "wuppertal", "bielefeld", "bonn", "münster",
    "muenster", "mannheim", "karlsruhe", "augsburg", "wiesbaden", "mönchengladbach", "gelsenkirchen", "aachen",
    "braunschweig", "kiel", "chemnitz", "halle", "magdeburg", "freiburg", "krefeld", "mainz", "lübeck", "luebeck",
    "erfurt", "oberhausen", "rostock", "kassel", "hagen", "potsdam", "saarbrücken", "saarbruecken", "hamm",
    "ludwigshafen", "oldenburg", "osnabrück", "osnabrueck", "leverkusen", "heidelberg", "darmstadt", "solingen",
    "regensburg", "herne", "paderborn", "neuss", "ingolstadt", "offenbach", "fürth", "ulm", "heilbronn",
    "pforzheim", "würzburg", "wolfsburg", "göttingen", "bottrop", "reutlingen", "koblenz", "bremerhaven",
    "erlangen", "trier", "jena", "leonberg", "walldorf", "gütersloh", "eschborn", "garching", "sindelfingen",
}
_CITY_ALIASES = {"münchen": "munich", "muenchen": "munich", "köln": "cologne", "koeln": "cologne",
                 "nürnberg": "nuremberg", "nuernberg": "nuremberg", "hannover": "hanover"}
_AN = {"ts": 0.0, "jobs": []}
_an_lock = asyncio.Lock()


def in_germany(location: str) -> bool:
    loc = (location or "").lower()
    if "germany" in loc or "deutschland" in loc:
        return True
    return any(re.search(rf"(?<!\w){re.escape(c)}(?!\w)", loc) for c in _DE_PLACES)


def _an_job(x: dict) -> dict:
    desc = clean_html(x.get("description") or "")[:DESC_MAX]
    return {
        "refnr": "an:" + hashlib.sha1((x.get("slug") or x.get("url") or "").encode()).hexdigest()[:16],
        "title": x.get("title") or "?",
        "employer": x.get("company_name") or "?",
        "place": x.get("location") or "",
        "description": desc,
        "email": pick_email(desc),
        "url": _safe_url(x.get("url"), "https://www.arbeitnow.com"),
        "source": "arbeitnow",
        "country": "de",
    }


async def arbeitnow_all() -> list:
    """All Germany-located Arbeitnow jobs (memory cache)."""
    async with _an_lock:
        if _AN["jobs"] and time.time() - _AN["ts"] < CACHE_TTL_H * 3600:
            return _AN["jobs"]
        jobs = []
        async with httpx.AsyncClient(timeout=30, headers=UA, follow_redirects=True) as c:
            for page in range(1, ARBEITNOW_MAX_PAGES + 1):
                r = await c.get(ARBEITNOW_URL, params={"page": page})
                if r.status_code != 200:
                    log.warning("[arbeitnow] page %d -> HTTP %d", page, r.status_code)
                    break
                d = r.json()
                data = d.get("data") or []
                jobs += [_an_job(x) for x in data if in_germany(x.get("location"))]
                if not data or not (d.get("links") or {}).get("next"):
                    break
                await asyncio.sleep(1)                  # the API asks not to be abused
        log.info("[arbeitnow] %d jobs in Germany (%d page(s))", len(jobs), page)
        if jobs or not _AN["jobs"]:
            _AN.update(ts=time.time(), jobs=jobs)
        return _AN["jobs"]


async def arbeitnow_for(titles: list, where: Optional[str]) -> list:
    terms = title_terms(titles)
    w = (where or "").strip().lower()
    names = {w, _CITY_ALIASES.get(w, w)} if w else set()
    out = [j for j in await arbeitnow_all()
           if title_match(j["title"], terms) and (not names or any(n in j["place"].lower() for n in names))]
    log.info("[arbeitnow] %d match(es) for %d title(s), where=%s", len(out), len(terms), where or "Germany")
    return out


# ------------------------------------------------------------------ NAV (Norway)
_JWT_RE = re.compile(r"[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+")
_tok = {"v": None, "ts": 0.0}
_sync_lock = asyncio.Lock()
_KEEP = ("title", "jobtitle", "description", "employer", "workLocations", "contactList", "applicationUrl", "link",
         "applicationDue", "expires", "updated", "published", "engagementtype", "extent")
_EN = set("the and you we our with for will are your this that of to in is as be on".split())
_NO = set("og du vi er det som til med på for av har en ei et vil kan deg oss".split())


def is_english(text: str) -> bool:
    words = re.findall(r"[a-zæøå]+", clean_html(text or "").lower())
    en, no = sum(w in _EN for w in words), sum(w in _NO for w in words)
    return en >= 8 and en > 2 * no


async def _nav_token(c: httpx.AsyncClient, refresh: bool = False) -> str:
    if NAV_FEED_TOKEN:
        return NAV_FEED_TOKEN
    if refresh or not _tok["v"] or time.time() - _tok["ts"] > 3600:
        r = await c.get(NAV_FEED_BASE + "/api/publicToken")
        r.raise_for_status()
        m = _JWT_RE.search(r.text)
        if not m:
            raise RuntimeError("NAV public token not found in the response")
        _tok.update(v=m.group(0), ts=time.time())
        log.warning("[nav] using NAV's public test token; set NAV_FEED_TOKEN (private token from NAV) for production")
    return _tok["v"]


def _h(tok: str) -> dict:
    return {"Authorization": "Bearer " + tok, "Accept": "application/json"}


async def _fetch_ads(c, tok, active: list) -> list:
    sem = asyncio.Semaphore(4)

    async def one(uuid, url):
        async with sem:
            try:
                r = await c.get(NAV_FEED_BASE + "/" + (url or "").lstrip("/"), headers=_h(tok))
                if r.status_code == 200:
                    j = r.json()
                    return uuid, (j.get("ad_content") or j.get("json") or {})   # {} = no content: not usable
                log.warning("[nav] ad %s -> HTTP %d", uuid, r.status_code)
            except (httpx.HTTPError, ValueError) as e:
                log.warning("[nav] ad %s failed: %r", uuid, e)
            return uuid, None

    return await asyncio.gather(*[one(u, url) for u, url in active])


def _parse_dt(s) -> Optional[datetime]:
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00")) if s else None
    except ValueError:
        return None
    return d.replace(tzinfo=timezone.utc) if d and d.tzinfo is None else d


def expired(ad: dict, now: Optional[datetime] = None) -> bool:
    now = now or datetime.now(timezone.utc)
    ends = [d for d in (_parse_dt(ad.get("expires")), _parse_dt(ad.get("applicationDue"))) if d]
    return bool(ends) and min(ends) < now


async def nav_sync(ctx=None, force: bool = False) -> dict:
    """Scheduled: follow NAV's feed from the saved cursor and update the English ads table.
    force: sync even if no profile has Norway saved (a one-off /run norway)."""
    if _sync_lock.locked():
        return {"skipped": "already running"}
    async with _sync_lock:
        try:
            if not force and not await norway_wanted():
                return {"skipped": "no test profile searches Norway"}
            return await _nav_sync()
        except Exception:
            log.exception("[nav] sync failed")
            return {"error": True}


async def _nav_sync() -> dict:
    st = Counter()
    known = {r["uuid"]: (r["data"] or {}).get("_changed") for r in await db.arun(db.nav_all)}
    async with httpx.AsyncClient(timeout=30, headers=UA) as c:
        tok = await _nav_token(c)
        cursor = await db.arun(db.state_get, "nav_cursor")
        extra = {}
        if not cursor:
            cursor = "/api/v1/feed"
            since = datetime.now(timezone.utc) - timedelta(days=NAV_FIRST_SYNC_DAYS)
            extra = {"If-Modified-Since": format_datetime(since, usegmt=True)}
        for _ in range(NAV_MAX_PAGES_PER_SYNC):
            r = await c.get(NAV_FEED_BASE + cursor, headers={**_h(tok), **extra})
            if r.status_code == 401 and not NAV_FEED_TOKEN:
                tok = await _nav_token(c, refresh=True)
                r = await c.get(NAV_FEED_BASE + cursor, headers={**_h(tok), **extra})
            if r.status_code != 200:
                log.warning("[nav] feed page -> HTTP %d", r.status_code)
                break
            extra = {}
            d = r.json()
            active, gone, changed = [], [], {}
            for it in d.get("items") or []:
                fe = it.get("_feed_entry") or {}
                u = fe.get("uuid")
                if not u:
                    continue
                if fe.get("status") != "ACTIVE":
                    gone.append(u)
                elif not (u in known and known[u] == fe.get("sistEndret")):   # new or changed since stored
                    active.append((u, it.get("url")))
                    changed[u] = fe.get("sistEndret")
            keep, drop = [], list(gone)
            active = list({u: (u, url) for u, url in active}.values())      # an ad can appear twice on a page
            for uuid, ad in await _fetch_ads(c, tok, active):
                if ad is None:
                    st["fetch_failed"] += 1
                elif is_english(ad.get("description")) and not expired(ad):
                    data = {k: ad.get(k) for k in _KEEP}
                    # data minimisation: of the contact persons only the email is kept (no names, no phones)
                    data["contactList"] = [{"email": x["email"]} for x in (ad.get("contactList") or [])
                                           if isinstance(x, dict) and x.get("email")]
                    keep.append({"uuid": uuid, "data": {**data, "_changed": changed[uuid]}})
                else:
                    drop.append(uuid)
            drop = [u for u in dict.fromkeys(drop) if u in known]
            await db.arun(db.nav_upsert, keep)
            await db.arun(db.nav_delete, drop)
            await db.arun(db.delete_jobs, ["no:" + u for u in drop])
            for k in keep:
                known[k["uuid"]] = k["data"]["_changed"]
            for u in drop:
                known.pop(u, None)
            st.update(pages=1, items=len(d.get("items") or []), fetched=len(active), english=len(keep),
                      removed=len(drop))
            nxt = d.get("next_url")
            if not d.get("next_id") or not nxt:         # caught up: read this page again next time
                st["caught_up"] = 1
                await db.arun(db.state_set, "nav_cursor", cursor)
                break
            cursor = nxt if nxt.startswith("/") else "/" + nxt
            await db.arun(db.state_set, "nav_cursor", cursor)
    rows = await db.arun(db.nav_all)                    # expired ads leave too
    old = [r["uuid"] for r in rows if expired(r["data"])]
    if old:
        await db.arun(db.nav_delete, old)
        await db.arun(db.delete_jobs, ["no:" + u for u in old])
    st["expired_removed"] = len(old)
    st["stored"] = len(rows) - len(old)
    log.info("[nav] sync: %s", dict(st))
    return dict(st)


def nav_job(uuid: str, a: dict) -> dict:
    emails = [str(x.get("email")).strip().lower() for x in (a.get("contactList") or []) if x.get("email")]
    desc = clean_html(a.get("description") or "")[:DESC_MAX]
    loc = (a.get("workLocations") or [{}])[0] or {}
    return {
        "refnr": "no:" + uuid,
        "title": (a.get("title") or a.get("jobtitle") or "?").strip(),
        "employer": (a.get("employer") or {}).get("name") or "?",
        "place": (loc.get("city") or loc.get("municipal") or "").title(),
        "description": desc,
        "email": next((e for e in emails if not is_bad_email(e)), None) or pick_email(desc),
        "url": _safe_url(a.get("link"), f"https://arbeidsplassen.nav.no/stillinger/stilling/{uuid}"),
        "apply_url": a.get("applicationUrl"),
        "source": "nav",
        "country": "no",
    }


async def nav_jobs(titles: list) -> list:
    terms = title_terms(titles)
    now = datetime.now(timezone.utc)
    out = []
    for r in await db.arun(db.nav_all):
        a = r["data"]
        if expired(a, now):
            continue
        j = nav_job(r["uuid"], a)
        if title_match(f"{j['title']} {a.get('jobtitle') or ''}", terms):
            out.append(j)
    log.info("[nav] %d match(es) for %d title(s)", len(out), len(terms))
    return out


# ------------------------------------------------------------------ all sources for one profile
async def find_for_user(u: dict) -> list:
    """Jobs for the profile's countries: Bundesagentur (+ Arbeitnow) for Germany, NAV for Norway."""
    profile = u.get("profile") or {}
    titles = profile.get("job_titles") or []
    cs = countries(u)
    jobs, others, errors = [], [], []
    if "de" in cs:
        try:
            jobs = await find_jobs_cached(titles, u.get("location"))
        except Exception as e:
            log.error("[sources] Bundesagentur search failed: %s", e)
            errors.append(e)
    want_an = "de" in cs and ARBEITNOW_ON and is_test(u)
    if want_an or "no" in cs:
        all_titles = titles + await titles_en(u)
        if want_an:
            try:
                others += await arbeitnow_for(all_titles, u.get("location"))
            except Exception:
                log.exception("[sources] Arbeitnow failed")
        if "no" in cs:
            try:
                others += await nav_jobs(all_titles)
            except Exception:
                log.exception("[sources] NAV failed")
    if others:
        await db.arun(db.upsert_jobs, others)           # button handlers look jobs up by refnr
    if not jobs and not others and errors:
        raise errors[0]
    return jobs + others
