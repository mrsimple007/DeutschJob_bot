# ADR 0004: Status home screen, in-place navigation, interface texts in i18n.py

Date: 2026-12-01 · Status: accepted

## Context
The bot had a flat menu of 14 buttons, 16 commands and English-only texts. Most clients speak Uzbek.

## Decision
1. /start = hello, main commands as text, the profiles as buttons; everything else under ⚙️ Settings.
2. Menu screens edit their own message (`show()`), results stay new messages.
3. Texts live in `i18n.py` as `{key: {"en", "uz"}}` with `t(ui, key, **values)`; English fallback per key.
   No gettext / .po files: two languages, no build step, the repo has no i18n tooling, and keys next to both
   texts are easy to review for a native speaker.
4. Language per Telegram account (`ui_lang`), copied to its profiles because scheduled jobs (auto mode, reply
   tracking) only have the profile row.

## Consequences
- Every new user-facing text needs both languages (a test checks keys and placeholders match).
- A third language means one more column per key.
- Uzbek texts were written by the developer, not a native translator: they need a native speaker's review.
