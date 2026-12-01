# Website forms: site memory and quick HTTP check

## What
- `sites.py` (new): one row per website host in `deutschjob_webfill_sites` (schema section 14): forms found,
  hard blocks in a row (bot check, country block, login, CAPTCHA, unreachable), soft failures in a row (no form,
  no send button, unfinished form, error), last reason, application system (ATS).
  - `verdict(url)`: skip when 2 hard or 4 soft in a row since the last success, for 14 days (`RETRY_DAYS`).
  - `order(jobs)`: drops those, puts hosts with a success first. `record(...)`: hard reasons count on the page
    that blocked (not on an aggregator that linked to it), soft ones on the job link's host; 404 is not stored.
  - `ats_of(url, html)`: Personio, softgarden, JOIN, Recruitee, d.vinci, onlyfy, rexx, SmartRecruiters, Workday,
    SuccessFactors, Greenhouse, Lever, Workable, Teamtailor, Umantis, concludis, Talention, HRworks, Jobylon.
  - Supabase missing / failing: one warning, the memory keeps working in-process (lost on restart).
- `webfill.precheck(url)` (new): plain HTTP GET with the bot browser's own User-Agent, 12 s, 400 KB, redirects
  followed by hand with the same private-address rule as the browser. Blocks only on clear signs: 404/410 →
  `gone`, connection/DNS failure → `unreachable`, 451 or a country text → `geo`, Cloudflare challenge
  (`cf-mitigated` header, challenge page) → `bot_check`. Bare 403, timeouts, 5xx: the browser decides.
- `webfill_bot.auto_run`: memory → precheck → probe → letter → fill; `run_one` records each fill result;
  `webfill_bot.pick()` is used by `/webtest` and autopilot (known-bad sites do not use up the 4× N tries).
  `/webtest` says how many jobs were skipped because their site failed before.
- `db.sites_all`, `db.site_upsert`.

## Why
In the real-site run 23 of 27 sites failed, most for reasons that repeat (same site, same block) or show in the
first HTTP response. Each cost 10–20 s of browser time and a try.

## How to test
1. Run schema.sql section 14 in Supabase.
2. Restart the bot, `/webtest 5`, then `/webtest 5` again: the log shows `[sites] host -> reason` lines and the
   second run says "N skipped: their site blocked or had no form the last times".
3. `select * from deutschjob_webfill_sites order by updated_at desc;`
Automated (scratchpad): `test_sites.py` (rules, precheck against fixture pages incl. 404 / Cloudflare / redirect /
closed port / private host, batch run skips a site after two CAPTCHAs, DB down), plus the existing
`test_webfill*.py`, `test_webtest.py`, `test_scan_web.py`.

## Rollback
Revert the commit. `drop table deutschjob_webfill_sites;` (optional; unused without the code).

## Risks
- A site blocked by a temporary problem is skipped for up to 14 days (only after 2 / 4 failures in a row).
- From Uzbekistan, sites with a country block are remembered as blocked; after adding an EU proxy, clear them:
  `delete from deutschjob_webfill_sites where last_reason = 'geo';`
- The table holds host names and counters only, no personal data.
