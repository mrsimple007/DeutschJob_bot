# /run with a country

## What
- `/run norway` | `/run germany` | `/run both` (aliases: de, no, deutschland, norge, norwegen, germaniya,
  norvegiya, all, hammasi, ...). The confirm screen shows that country and "Only this run"; ✅ Yes runs the scan
  for it. The saved 📍 Location (`search_countries`) is not changed.
- The choice travels in the button (`run:yes:no`); only known values are used, anything else falls back to the
  saved setting. Norway still needs a test profile (`sources.allowed_countries`); otherwise a clear message.
- `sources.nav_sync(force=True)`: a one-off Norway run syncs NAV even when no profile has Norway saved.
- Unknown word: "I don't know the country …" with the three options. Menu description of /run mentions it.

## Why
Running one country without switching the profile's location back and forth.

## How to test
`/run norway` → screen says 🇳🇴 Norway, Only this run → ⚡ Yes → result lists Norway only; 📍 Location unchanged.
Automated (scratchpad): `test_run_country.py`; `test_ui.py`, `test_limit.py` still pass.

## Rollback
Revert the commit.
