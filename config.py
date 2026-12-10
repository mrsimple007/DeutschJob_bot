import os, re, time, logging
from contextlib import contextmanager
from pathlib import Path
from zoneinfo import ZoneInfo

import dotenv

dotenv.load_dotenv()
import re   # at the top, if not already imported

ADMIN_IDS = {int(x) for x in re.split(r"[,\s;]+", os.getenv("ADMIN_IDS", "")) if x.isdigit()}

# ------------------------------------------------------------------ logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
# httpx logs full URLs at INFO, which includes the Telegram bot token. Silence it.
for noisy in ("httpx", "httpcore", "telegram", "hpack", "postgrest", "supabase", "apscheduler",
              "google_genai", "fontTools"):
    logging.getLogger(noisy).setLevel(logging.WARNING)
log = logging.getLogger("jobbot")
# Also to logs/bot.log (rotating, 5 x 2 MB, git-ignored) so problems can be read after the fact.
# LOG_FILE= (empty) turns it off. The log holds keys, ids and counts, never answer values or passwords.
_LOG_FILE = os.getenv("LOG_FILE", "logs/bot.log").strip()
if _LOG_FILE:
    try:
        from logging.handlers import RotatingFileHandler
        _lf = Path(_LOG_FILE) if Path(_LOG_FILE).is_absolute() else Path(__file__).resolve().parent / _LOG_FILE
        _lf.parent.mkdir(parents=True, exist_ok=True)
        _fh = RotatingFileHandler(_lf, maxBytes=2_000_000, backupCount=5, encoding="utf-8")
        _fh.setFormatter(logging.Formatter("%(asctime)s | %(levelname)-7s | %(name)s | %(message)s", "%Y-%m-%d %H:%M:%S"))
        logging.getLogger().addHandler(_fh)
    except OSError:
        log.warning("could not open the log file %s", _LOG_FILE)

MASTER_SHEET_ID = os.getenv("MASTER_SHEET_ID", "")


@contextmanager
def step(name: str):
    """Log start/end/duration of a processing step."""
    t0 = time.time()
    log.info("▶ %s ...", name)
    try:
        yield
    except Exception:
        log.error("✖ %s FAILED after %.1fs", name, time.time() - t0)
        raise
    else:
        log.info("✔ %s done in %.1fs", name, time.time() - t0)


GOOGLE_SA_FILE = os.getenv("GOOGLE_SA_FILE", "service_account.json")
# ------------------------------------------------------------------ secrets / env
TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_SERVICE_KEY"]   # service_role key, server-side only

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
# Free models tried in this order when the current one is overloaded (503/504) or rate-limited (429).
# Comma-separated; a name the API doesn't know (404) is skipped for the rest of the run.
FALLBACK_MODELS = [m for m in dict.fromkeys(
    x.strip() for x in os.getenv(
        "GEMINI_FALLBACK_MODELS",
        os.getenv("GEMINI_FALLBACK_MODEL", "") or
        "gemini-3.8-flash,gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-2.5-flash-lite").split(","))
    if m and m != MODEL]
USER_WAIT_S = 90                      # max seconds a user waits for Gemini (CV parsing, manual letters)
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "465"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
DRY_RUN = os.getenv("DRY_RUN", "1") == "1"
MAX_SHOW = int(os.getenv("MAX_SHOW", "10"))

# ------------------------------------------------------------------ auto mode
TZ = ZoneInfo("Europe/Berlin")
WORK_START, WORK_END = 8, 17          # sending window, Berlin time, Mon-Fri
CANCEL_WINDOW_MIN = 30                # letter is held this long before sending
JITTER_MAX_MIN = 10                   # plus 0-10 random minutes
SCAN_INTERVAL_S = 3 * 3600            # scan_all every 3 hours
SEND_INTERVAL_S = 60                  # send_due every minute
SEND_BATCH = 2                        # max emails claimed per minute
SEND_GAP = (20, 60)                   # random pause (s) between two sends
CACHE_TTL_H = 3
EMPLOYER_COOLDOWN_DAYS = 30

# ------------------------------------------------------------------ matching / jobs
LEVELS = {"A1": 1, "A2": 2, "B1": 3, "B2": 4, "C1": 5, "C2": 6, "NATIVE": 7}
GER_REQ_RE = re.compile(r"\b(C1|C2)\b|verhandlungssicher|flie(ß|ss)end|muttersprach", re.I)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")

BA_BASE = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service"
BA_HEADERS = {"X-API-Key": "jobboerse-jobsuche"}
SEARCH_PATHS = ["/pc/v6/jobs", "/pc/v4/app/jobs", "/pc/v4/jobs"]
DETAIL_PATHS = ["/pc/v4/jobdetails/{}", "/pc/v3/jobdetails/{}"]

# ------------------------------------------------------------------ extra job sources (sources.py)
COUNTRIES = {"de": "🇩🇪 Germany", "no": "🇳🇴 Norway"}
ARBEITNOW_ON = os.getenv("ARBEITNOW", "1") == "1"      # Germany, link-only jobs (no emails in the data)
ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"
ARBEITNOW_MAX_PAGES = 15
NAV_FEED_BASE = "https://pam-stilling-feed.nav.no"
# Private consumer token from NAV (free, request it from nav.team.arbeidsplassen@nav.no). Empty = NAV's rotating
# public test token, which is meant for trying the API, not for production.
NAV_FEED_TOKEN = os.getenv("NAV_FEED_TOKEN", "")
NAV_SYNC_INTERVAL_S = 30 * 60
NAV_FIRST_SYNC_DAYS = 14              # first sync reads ads changed in the last N days
NAV_MAX_PAGES_PER_SYNC = 3            # 1000 feed items per page (~500 ad fetches each); catches up over runs

# ------------------------------------------------------------------ storage / security / admin
SUPABASE_BUCKET = os.getenv("SUPABASE_BUCKET", "deutschjob-cvs")
ENCRYPTION_KEY = os.environ["ENCRYPTION_KEY"]   # Fernet key, encrypts clients' SMTP passwords
ADMIN_IDS = {int(x) for x in re.split(r"[,\s;]+", os.getenv("ADMIN_IDS", "")) if x.isdigit()}
# Shared sender (SMTP_USER above) is used only in DRY_RUN, or if you explicitly allow it.
ALLOW_SHARED_SENDER = os.getenv("ALLOW_SHARED_SENDER", "0") == "1"
DIGEST_HOUR = 18   # daily admin summary, Berlin time
# Test profiles (profile ids, extra profiles are negative): left out of admin "Send failed" alerts and the daily
# summary. A Telegram account id here also turns on Norway / Arbeitnow / website forms for all of its profiles. The profile's own chat still gets every message. Example: TEST_PROFILE_IDS=-693519734451
TEST_PROFILE_IDS = {int(x) for x in re.findall(r"-?\d+", os.getenv("TEST_PROFILE_IDS", ""))}
# ------------------------------------------------------------------ reply tracking (IMAP)
REPLY_CHECK_INTERVAL_S = 30 * 60      # check opted-in inboxes every 30 minutes
REPLY_LOOKBACK_DAYS = 60              # only match replies to applications sent in this window
REPLY_MAX_SCAN = 300                  # newest inbox messages scanned (headers only) per check

# ------------------------------------------------------------------ profiles
MAX_PROFILES = 10                     # candidate profiles one Telegram account can manage

# ---- VIDEX mini app (Telegram Web App). Off unless WEBAPP_URL is set.
# WEBAPP_URL: public HTTPS base URL that reaches this process, e.g. https://jobbot.up.railway.app or an ngrok domain.
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip().rstrip("/")
WEBAPP_PORT = int(os.getenv("PORT") or os.getenv("WEBAPP_PORT") or "8080")   # Railway sets PORT
WEBAPP_ON = WEBAPP_URL.startswith("https://")

# ---- Website application forms (webfill.py, pilot). WEBFILL: off | test (TEST_PROFILE_IDS only) | all
WEBFILL = (os.getenv("WEBFILL", "test").strip().lower() or "test")
WEBFILL_PER_SCAN = max(0, int(os.getenv("WEBFILL_PER_SCAN", "5")))   # auto mode: website forms per scan (1-3 min each)
