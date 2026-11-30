# Changelog

## 2026-11-30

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
