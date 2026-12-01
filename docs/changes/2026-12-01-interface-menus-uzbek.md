# Simpler menus, in-place navigation, Uzbek interface

## What
- **Start screen** (`/start`, `handlers.home_view`): a short hello, the main commands (/search, /run, /profiles,
  /history, /videx) and the account's profiles, one line each (auto on/off and today's count, location, ⚠️ no CV /
  no email). Buttons: one per profile (opens its card), ➕ New profile, ⚙️ Settings (+ 🛠 Admin for admins).
  Was a flat menu of 14 (+2) buttons. Without a CV it says "send your CV here".
- **⚙️ Settings** (`settings_view`): auto + limit, location, email, replies, CV, letter language, note, files,
  profiles, interface language, delete. Labels show the current value (e.g. "🤖 Auto: ON · 15/day").
- **📊 My applications** (`apps_view`): replaces /stats and /history: today, totals, replies, the last 10
  applications with status and outcome icons, and "Check replies now".
- **In-place navigation** (`handlers.show`): a tapped menu button edits its own message, with ⬅️ Back. Typed commands
  still send a new message. Job lists, letters, results and notifications are still new messages; result
  messages get "🏠 Menu", which opens the menu below them (`nav:new`) so the result stays visible.
- **Email screen** gets "📨 Send me a test mail" and "🔌 Disconnect" (asks first).
- **Profile card**: 13 → 9 buttons ("⚡ Apply now" and "⚙️ Settings" replace Run/Search/Sender/Replies/Files).
- **Run now**: confirmation, progress and result in one message.
- **Commands**: the `/` menu lists `/start`, `/search`, `/run`, `/profiles`, `/history`, `/videx` (Uzbek
  descriptions for Uzbek Telegram apps). `/profiles` shows all profiles with details. All other commands still
  work when typed.
- **Uzbek (Latin)** interface: `i18n.py` (English + Uzbek per key, English fallback). First `/start` asks for the
  language. Stored in `deutschjob_users.ui_lang` on the account row and copied to its profiles, so notifications
  (auto-apply queued / sent / failed, employer replies) use it. Schema section 12, which also adds `portals` to
  `deutschjob_client_stats`.

## Not translated yet (English in both languages)
VIDEX questions, admin screens, `/sheet`, attachment upload replies, error details from mail servers / Gemini,
Gemini's reply summaries, the daily admin digest.

## Why
14 equal buttons and 16 commands gave no starting point and no status. Clients are mostly Uzbek speakers.

## How to test
1. Run schema.sql section 12 in Supabase (section 11 too, if not done).
2. Restart the bot (`DRY_RUN=1`). `/start` → language picker → pick 🇺🇿 → hello, commands, profiles.
   Tap a profile → its card; `/profiles` → all profiles.
3. Walk ⚙️ Settings → each item → ⬅️ Back: the same message must change, no new messages.
4. 📊 My applications → 🔄 Check replies now.
5. ⚙️ Settings → 🌐 Language → English: home in English.
6. Without section 12: everything works, the language is kept only until the bot restarts (logged warning),
   and the 🌐 count shows 0.

Automated: scratchpad `test_ui.py` (fake Telegram, in-memory DB): picker, every Settings screen, in-place edits,
consent flow, disconnect confirm, Uzbek texts, i18n keys/placeholders, callback data ≤ 64 bytes, HTML tags.

## Rollback
Revert the commit. `alter table deutschjob_users drop column ui_lang;` and re-create the stats view from section 5.
