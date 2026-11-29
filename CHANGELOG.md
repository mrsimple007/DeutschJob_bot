# Changelog

## 2026-11-29

### Added
- `/videx`: asks the official German visa form questions, stores answers encrypted per profile, fills
  videx.diplo.de in a headless browser and returns the barcode PDF and the VIDEX save file. Skilled worker
  visa first. See `docs/changes/2026-11-29-videx-skilled-worker.md`.
- Schema section 9: `deutschjob_users.videx_enc`.
- Dependency: `playwright` (plus `playwright install --with-deps chromium` on the server).
