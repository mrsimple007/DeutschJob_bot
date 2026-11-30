# More job sources: Arbeitnow (Germany, link-only) and NAV (Norway, English ads)

Date: 2026-11-30

## What

**Scope (decided 2026-11-30): only test profiles (`TEST_PROFILE_IDS`) get Norway and Arbeitnow.** Other
profiles search the Bundesagentur only and don't see the country toggles; the NAV sync runs only while a test
profile has Norway on.

- **📍 Location** has country toggles: 🇩🇪 Germany and 🇳🇴 Norway (at least one stays on). Stored per profile in
  `search_countries`.
- **Germany:** Bundesagentur as before, plus **Arbeitnow** jobs that match the profile's job titles (German or
  English) and city. Arbeitnow ads have no email, so they appear in `/search` with an "Open" link and
  "via Arbeitnow". Auto mode skips them.
- **Norway:** English-language ads from **NAV's feed**, matched against the profile's titles. Ads with a contact
  email work like Bundesagentur jobs: Apply, Send, and auto mode. Letters for Norway are always English and
  never mention a move to Germany.
- **English job titles:** new CVs get `job_titles_en`. Older profiles are translated once with Gemini when an
  English source is first searched.
- Subject lines carry a reference number only for Bundesagentur jobs. Other sources have internal ids only.

New files:
- `sources.py`: Arbeitnow client, NAV feed sync, title matching, `find_for_user`.

Changed files:
- `config.py`: source settings (`ARBEITNOW`, `NAV_FEED_TOKEN`, sync interval and limits).
- `db.py`: `delete_jobs`, `state_get` and `state_set`, `nav_upsert`, `nav_delete`, `nav_all`, `any_profile_in`.
- `schema.sql`: section 10, `search_countries` column and the `deutschjob_nav_ads` and `deutschjob_feed_state`
  tables (RLS on).
- `llm.py`: `job_titles_en` in the CV prompt, `translate_titles_sync`, and Norway-aware `write_letter_sync`.
- `handlers.py`: `/search` uses all sources and shows 🇳🇴 and "via …". Location menu with countries. Status
  texts show the countries.
- `autopilot.py`: scans use `sources.find_for_user`.
- `main.py`: `nav_sync` job every 30 minutes.
- `readme.md`, `docs/adr/0003-more-job-sources.md`.

## Why

The owner asked for more job sources and Norway. The ADR has the measured numbers and why other sources were not
added.

## How to test

1. Run `schema.sql` section 10 in Supabase.
2. Optional: set `NAV_FEED_TOKEN` in `.env`. Without it, the public test token is used and logged as a warning.
3. Restart the bot. Open 📍 Location, switch 🇳🇴 Norway on and check the text shows both countries. Within a
   minute the log shows `[nav] sync: {...}`. The first catch-up takes a few runs, 30 minutes apart.
4. `/search` on a profile with an English-friendly job title (e.g. engineer, technician). Expected:
   - Bundesagentur jobs with emails;
   - Arbeitnow jobs marked "🔗 Application via website · via Arbeitnow";
   - 🇳🇴 jobs "via NAV Arbeidsplassen".
5. Apply on a 🇳🇴 job with an email (DRY_RUN=1). Expected: an English letter, a subject without "Reference
   number", and the email going to the test address.
6. Switch Germany off and check only 🇳🇴 jobs appear. Try to switch Norway off as well: "Keep at least one
   country."

Automated checks (outside the repo; fake profile data; live Arbeitnow, NAV and Bundesagentur APIs):
- units: title matching, German location filter, English detection, expiry, NAV job mapping and email choice,
  countries text, button data within 64 bytes, letter prompts (Norway English without reference, BA with
  reference, Arbeitnow without reference), one-time title translation;
- live:
  - Arbeitnow: 1,151 German jobs, 0 with email; the city filter works.
  - NAV sync: skipped without a Norway profile; then 2 runs gave 16 English ads stored, only emails kept from
    contacts.
  - `find_for_user` with both countries: 150 Bundesagentur, 401 Arbeitnow and 6 NAV jobs.

Not tested: the Telegram handlers (location toggle, `/search` cards) in a running bot, and sending to a real
NAV contact (DRY_RUN only).

## Rollback

1. Revert the commit. The bot then ignores the new column and tables.
2. Optionally: `drop table deutschjob_nav_ads; drop table deutschjob_feed_state;
   alter table deutschjob_users drop column search_countries;`
3. To switch off without a revert: set `ARBEITNOW=0`, and switch Norway off for all profiles:
   `update deutschjob_users set search_countries = 'de';`. The NAV job then does nothing.
