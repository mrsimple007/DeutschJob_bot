# VIDEX mini app (Telegram Web App)

## What
- `/videx` shows **📱 Open VIDEX app** (when `WEBAPP_URL` is set) above the visa types. The chat flow is unchanged.
- The app (`webapp/videx.html|css|js`): choose the visa type (remembered), upload photos / PDFs + notes, 🧠 Read
  with AI, then every applicable question grouped by section with the right input (text, DD.MM.YYYY date, phone,
  email, country with autocomplete, option buttons or a dropdown). 🤖 marks, AI suggestions with "Use", AI
  readings that failed validation with the reason, errors under the field, "Not applicable" for optional
  questions, "show only what's missing", progress bar. Telegram's main button shows "N answers left" (jumps to the
  first missing one) or **Create PDF**. Telegram theme colours; English / Uzbek chrome.
- Server (`videx_web.py`, aiohttp in the bot's event loop): `GET /videx/`, `/videx/static/*`,
  `/videx/api/init|state`, `POST /videx/api/answer|analyse|fill|forget_ai`, `/healthz`.
  All form logic stays server-side (`videx_spec.applicable/check/match_country`, `videx_bot.extract`); after
  each answer the page gets the new state, so conditional questions appear and disappear exactly as in the chat.
- `videx_bot.py`: `extract()` (AI reading, shared) and `deliver_fill()` (fill + send PDF / failure report with
  the bot, shared) split out of the chat handlers; failure reports from the app offer "📱 Fix in the app".
- `main.py`: starts / stops the server in `post_init` / `post_shutdown` when `WEBAPP_ON`.
- Config: `WEBAPP_URL`, `PORT` / `WEBAPP_PORT`. Dependency: `aiohttp` (already installed with the bot's other
  packages; now listed).

## Update: drag and drop, delete saved answers
- Upload area is a drop zone: drag photos / PDFs onto it (or anywhere on the page) or tap to choose. Files show as
  a compact list (icon, name, size, ✕), never as image previews. Checked in the page before upload: type (by
  MIME or extension), 10 MB each, 8 files, 40 MB total, duplicates skipped. Files without a MIME type (some HEIC /
  PDF on phones) get it from the extension.
- "Saved data" card with **🗑 Delete saved answers** (Telegram confirm dialog): `POST /videx/api/forget` deletes
  `videx_enc` of the profile, the 🤖 marks, and ends an open chat /videx session of that profile.
- Startup log `[videx-app] off: WEBAPP_URL is not set | not an https:// URL` when the app is off.

## Update 2: fixes from the first real test
- **Questions were not shown** (bug since the first version): the sections list was passed to `replaceChildren`
  as one array, which the browser turned into text. Fixed (spread). Found with a headless-browser test.
- **Drop did not work** in Telegram's webview: the real file input now covers the drop zone (invisible), so a
  dropped file is taken by the browser itself; JS drag events only add the highlight. Files dropped elsewhere on
  the page are added too.
- **No file count limit** in the page. The page shrinks photos (long side 2000 px, JPEG) before upload; the server
  sends the files to Gemini in parts of ≤ 12 MB (Gemini's inline limit is ~20 MB) and merges them: notes go with
  the first part, a value read differently from two documents becomes a suggestion to check. Server abuse caps:
  60 files, 20 MB per file, 120 MB per upload.
- **Scan runs in the background** (`POST /api/analyse` returns at once, the page polls `GET /api/scan` and shows
  "part i of n"). If the page is closed or reloaded, the scan finishes and the reopened page shows the result.
  The app asks before closing while a scan runs (`enableClosingConfirmation`) and swipe-down-to-close is off
  (`disableVerticalSwipes`).
- **Result view**: a "Scan result" card lists what the AI filled (label: value) and what is missing; each line
  jumps to its field. AI-filled fields have an orange edge, missing ones red.
- **3. Finish**: 💾 *Save answers (JSON)* (`POST /api/export`, the JSON file with sections, questions, keys and
  values is sent to the chat) and 📄 *Create PDF* (or "N answers left", which jumps to the first missing one).

## Security
- Telegram `initData` HMAC check (bot token from env), max age 24 h, on every API call; profile ownership
  (`tg_id == owner` or `owner_id == owner`) on every call (object-level access).
- Uploads: MIME allow-list, 10 MB per file / 40 MB total / 8 files, read in chunks (stops early), request size
  cap; files dropped from memory after reading. 15 AI readings / profile / day; one analysis or fill at a time.
- Page: CSP (`script-src 'self' https://telegram.org`, no inline script/style), `nosniff`, `no-referrer`,
  `no-store`. All server data is inserted with `textContent`. No access log (URLs carry profile ids); logs hold
  keys and counts only, never answer values.
- An open chat `/videx` session of the same profile is pointed at the app's saved answers, so it cannot
  overwrite them.

## How to test
1. Railway: Settings → Networking → Generate Domain; set `WEBAPP_URL=https://<name>.up.railway.app`; redeploy;
   open `/healthz`. Local: `ngrok http 8080`, `WEBAPP_URL=https://<id>.ngrok-free.app`, restart.
2. `/videx` → 📱 Open VIDEX app → choose Language course → upload a passport photo (test data) + notes → 🧠.
3. Edit fields; change "married" / "children" answers and watch questions appear / disappear.
4. Fill everything → Create PDF → the PDF arrives in the chat.
5. Open the page in a normal browser: it must say "Open this page from the bot" and every API call returns 401.

Automated (scratchpad, fake data, placeholder bot token): `test_webapp.py` (signature: valid / tampered / old /
wrong key; 401 / 403 for someone else's profile; answer validation, country by name, options, remove,
not-applicable 409; upload type / size / empty / quota; AI marks; fill incomplete 409, started, PDF to the
owner's chat for extra profiles; static path traversal), and the chat flow tests still pass.
Not tested: a real Telegram client, a real Railway / ngrok deployment, Gemini quality on real documents.

## Rollback
Unset `WEBAPP_URL` (server and button disappear) or revert the commit. No schema change.
