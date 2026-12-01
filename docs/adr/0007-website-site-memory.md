# ADR 0007: Site memory and a quick HTTP check before the browser

Date: 2026-12-01 · Status: accepted

## Context
Website forms (ADR 0006) failed on 23 of 27 real sites, mostly bot checks, country blocks, logins and pages
without a form. Every batch run tried the same failing sites again, each with 10–20 s of Chromium time.

## Decision
- Remember per website host what happened (Supabase table, no personal data) and skip hosts that keep failing,
  for a limited time (14 days), in batch runs only. Manual taps always try.
- Hard blocks count against the page that blocked, soft failures against the job link's host, so an aggregator
  is not skipped because one employer behind it uses a CAPTCHA.
- Check with a plain HTTP request first and skip only on unambiguous signals; never bypass a bot check, and use
  the bot browser's real User-Agent (no disguise).
- Record the application system per host, to choose later which systems get exact fill rules (next step).

## Alternatives
- Local JSON file: simpler, but the bot's state lives in Supabase everywhere else.
- Stealth browser / CAPTCHA services: rejected (site terms, IP bans, spam-like applications).

## Consequences
- Fewer wasted tries and faster runs; one more table (schema section 14).
- Stale memory after a site changes or after adding a proxy: limited by the 14-day retry, can be cleared by SQL.
