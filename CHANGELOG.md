# Changelog

## 2026-12-10

### Changed
- `/videx` and `/expatrio` ask **which client** first (all profiles of the account, by name and saved answers)
  and show "👤 Client: NAME" on every screen. `/videx` can add a ➕ New client without changing the active
  profile. Before, both silently used the active profile.
- `/expatrio`: 1 and 4 months added (1, 3, 4, 6, 9, 12).

### Added
- `/expatrio`: step-by-step guide for the Expatrio blocked account (Sperrkonto), with the profile's saved /videx
  answers as tap-to-copy values. Asks profession, months (3–12) and amount per month (1100 € recommended, 992 €
  minimum, 1200 €), shows the total to transfer (blocked amount + 119 € set-up + 9 €/month). Nothing is filled or
  sent on expatrio.com: the applicant fills the pages, accepts the terms, pays and verifies their passport.
  Button on the /videx screen, entry in the `/` menu. See ADR 0008.

## 2026-12-05

### Fixed (website forms)
- ✅ Submit crashed ("Locator.click: Timeout") when the application form was in a pop-up: the page's own "Apply"
  button behind the pop-up was taken as the send button. With a pop-up open, only its buttons count now. A send
  button that stays covered (banner, overlay) is tried once more after closing banners, then reported as "could
  not send" with 🔗 Open the page, instead of an unhandled error.

### Added
- `/run norway`, `/run germany`, `/run both` (also `de`, `no`, `norge`, `deutschland`, `norvegiya`, ...): search and
  send for that country this time only; the saved 📍 Location is not changed. Norway needs a test profile.

### Fixed
- Norway (and Arbeitnow, website forms) did not show for a second profile when only the Telegram account id was in
  `TEST_PROFILE_IDS`. An account id there now covers all of its profiles (`sources.is_test`, `norway_wanted`).
  Admin alerts and the daily summary still leave out only the ids listed.

## 2026-12-01

### Added (website forms: site memory + quick check)
- **Site memory** (`sites.py`, schema section 14): batch runs skip websites that blocked twice in a row (bot
  check, country block, login, CAPTCHA, down) or had no usable form 4 times in a row, for 14 days, and try sites
  that worked before first. Skipped sites no longer use up tries. Works in memory only until section 14 is run.
- **Quick HTTP check** before the browser (`webfill.precheck`, ~1 s instead of 10–20 s): removed job ads (404),
  unreachable sites, country blocks and Cloudflare challenges are skipped without opening Chromium.
- The application system behind each site (Personio, softgarden, JOIN, Recruitee, ...) is logged and stored, to
  decide later which systems get exact fill rules.

### Fixed (website forms, from a run on real sites)
- `/webtest` and auto mode keep trying website jobs until N forms are filled (up to 4× N sites, max 40). Each
  site is checked first without AI or letter (`webfill.probe`); blocked sites are skipped quietly and summed up
  ("Skipped: 6 no form found, 3 bot check / blocked, 2 country block, 1 login").
- Job search boxes on job boards were taken for the application form; only forms that look like an application
  (email / name / upload, no search fields) are used now.
- More "apply" wordings and links ("Direkt zum Job", "Express Bewerbung", links to …/bewerben, …/apply); tips,
  initiative and newsletter links are not followed.
- Firewall pages and bare "Forbidden" pages are reported as blocked.
- Fields without their own label took the first label of the whole box (name typed twice); now the nearest label
  before the field.
- Auto-submit also needs a way for the employer to reach the candidate (email, or name + phone) in the form.
- The AI field mapping gives up after 90 s (an overloaded Gemini made one form hang for 4 minutes).
- The bot also writes its log to `logs/bot.log` (rotating, git-ignored; `LOG_FILE=` empty turns it off).

### Added (website forms test)
- `/webtest [N]` (N = 1–10, default 5): fills the website forms of N new jobs without email for the active profile,
  one after another, **preview only** (screenshot + ✅ Submit / 🔗 Open / ✖ Skip, never submitted by itself). Says
  why when website forms are not on for the profile (`WEBFILL`, `TEST_PROFILE_IDS`).

### Changed (daily limit)
- Daily limit up to **60** (buttons 5 / 15 / 30 / 60). Schema section 13 (run it first; until then choosing more
  than 30 shows a clear message instead of failing silently).
- ⚡ Apply now with the limit used up says "Daily limit reached: N of M today" with a button to change it, instead
  of a result with "0 found". A double tap on "Yes, search and send now" starts only one search.

### Added (website application forms, pilot)
- **🤖 Fill the website form** on website-job drafts and on "apply via portal" replies: Playwright opens the
  application page, Gemini maps the candidate's facts to the fields, the form is filled (CV and letter uploaded)
  and shown as a screenshot + answers with **✅ Submit** / 🔗 Open / ✖ Skip. Logins, CAPTCHAs, bot checks and
  country blocks are reported, never bypassed.
- Auto mode tries up to 3 website jobs per scan and submits by itself only when every required field is filled
  from facts with no doubt (never in DRY_RUN); otherwise it sends the preview. `WEBFILL=off|test|all` (default
  `test`). See `docs/changes/2026-12-01-website-forms.md`, `docs/adr/0006-website-forms.md`.
- Website route for more jobs: Arbeitnow jobs, NAV ads without email (their application link), and Bundesagentur
  ads without a link but with a career / application link in the text. `WEBFILL_PER_SCAN` (default 5).

### Fixed
- Job links: the Bundesagentur API's `externeURL` was read as `externeUrl`, so the employer's application link was
  never used.

### Added (VIDEX mini app)
- `/videx` → **📱 Open VIDEX app**: a Telegram Web App to upload documents, let the AI fill the form, check and edit
  every answer on one screen and create the PDF (arrives in the chat). English / Uzbek. Served by the bot itself
  (`videx_web.py`, `webapp/`), on when `WEBAPP_URL` is set (Railway domain or ngrok). Telegram `initData` auth,
  profile ownership checks, upload limits. See `docs/changes/2026-12-01-videx-mini-app.md` and
  `docs/adr/0005-videx-mini-app.md`.
- Env: `WEBAPP_URL`, `PORT` / `WEBAPP_PORT`. Dependency: `aiohttp` (listed).
- Mini app fixes: the questions were not shown (render bug); drag and drop now works in Telegram; no file count
  limit (photos shrunk, AI reads in parts); the AI scan runs in the background with progress and survives a
  closed page; a result card lists AI-filled and missing answers; **💾 Save answers (JSON)** to the chat next to
  **📄 Create PDF**.
- Mini app: drag and drop files (shown as a list of names and sizes, no previews) and **🗑 Delete saved answers**.
  The bot logs why the app is off when `WEBAPP_URL` is missing or not https.

### Changed (interface)
- /start shows a short hello, the main commands and the account's profiles (each opens its card). Everything else
  is in ⚙️ Settings. Menu buttons update the same message with ⬅️ Back. 📊 My applications (/history) replaces
  the separate /stats and /history texts.
- The `/` command menu lists /start, /search, /run, /profiles, /history, /videx; all others still work when typed.
- **Uzbek (Latin) interface**, chosen on the first /start or in ⚙️ Settings → 🌐 Language; notifications follow it.
  Schema section 12. See `docs/changes/2026-12-01-interface-menus-uzbek.md` and `docs/adr/0004-menus-and-interface-language.md`.

### Added (reply tracking)
- New reply outcome **Apply via portal** (`portal`): the employer asks for the application through their career
  portal or online system. Shown with 🌐 in Telegram (with the portal link when the email has one) and as a blue
  "Apply via portal" Outcome in the sheet. Schema section 11. See `docs/changes/2026-12-01-reply-portal-outcome.md`.

## 2026-11-30

### Changed (applications)
- New cover-letter prompt: a specific opening, 2–3 requirements of the ad answered with real profile facts, a
  register that fits the job and the candidate's German level, and a list of banned stock phrases. A check flags
  stock phrases, wrong length, missing parts and numbers not found in the profile or the ad, then asks for one
  rewrite.
- The email is now a short personal message (40–90 words) with the cover letter attached as a PDF, instead of the
  full letter twice. See `docs/changes/2026-11-30-letter-prompt.md`.

### Fixed (database connection)
- `httpx.ReadError: [Errno 35] Resource temporarily unavailable` under parallel load: Supabase now uses one
  HTTP/1.1 connection pool shared safely by all threads, instead of supabase-py's single HTTP/2 connection.
  See `docs/changes/2026-11-30-supabase-http1.md`.

### Changed (deeper German search)
- Bundesagentur search looks much deeper: up to 400 hits per title and a pool of up to 1,000 jobs (was 200), with
  the profile's titles mixed evenly before the cap (before, the first one or two titles filled all 200 places).
- Job details are fetched once and reused from `deutschjob_jobs`; only new jobs cost a request. A failed detail
  fetch is not stored, so it is retried. The search cache holds reference numbers only.
- Auto mode checks the 30-day employer cooldown with one query per scan instead of one per job.
  See `docs/changes/2026-11-30-deeper-ba-search.md`.

### Added (job sources)
- **Norway** (NAV Arbeidsplassen feed, English-language ads only) and **Arbeitnow** (Germany, link-only) next to
  the Bundesagentur. Per-profile countries in 📍 Location. Norway letters are always English.
  See `docs/changes/2026-11-30-job-sources-arbeitnow-nav.md` and `docs/adr/0003-more-job-sources.md`.
- Schema section 10: `search_countries`, `deutschjob_nav_ads`, `deutschjob_feed_state`.
- Env: `NAV_FEED_TOKEN` (optional), `ARBEITNOW` (default on).
- Env: `TEST_PROFILE_IDS`: test profiles are left out of admin "Send failed" alerts and the daily summary.
- Norway and Arbeitnow are switched on **only for test profiles** (`TEST_PROFILE_IDS`); other profiles search
  the Bundesagentur only, as before.
- ⚡ Run now: shows the profile's countries and offers "🇳🇴 Add Norway"; updates Norway's ads before
  scanning; the result is broken down per country (found, new with email, queued); Arbeitnow jobs are counted
  as link-only, not as "no email".

### Fixed
- `/videx`: the PDF caption, review and question headers show the applicant's name from the form answers
  (first names + surname), not the bot profile's name.

### Added
- `/videx`: **Language course** visa (purpose "Sprachkurs", language school as reference, blocked account).
  Its trip, school, funding and German address answers are stored separately from Skilled worker.
  See `docs/changes/2026-11-30-videx-language-course.md`.
- List questions can show a suggested answer button.
- `/videx` **🤖 Auto** mode: send notes and passport/school photos, Gemini drafts the answers, the bot validates
  them and asks only what's missing. Declarations are always asked. See `docs/changes/2026-11-30-videx-ai-autofill.md`
  and `docs/adr/0002-videx-ai-extraction.md`.

## 2026-11-29

### Added
- `/videx`: asks the official German visa form questions, stores answers encrypted per profile, fills
  videx.diplo.de in a headless browser and returns the barcode PDF and the VIDEX save file. Skilled worker
  visa first. See `docs/changes/2026-11-29-videx-skilled-worker.md`.
- Schema section 9: `deutschjob_users.videx_enc`.
- Dependency: `playwright` (plus `playwright install --with-deps chromium` on the server).
