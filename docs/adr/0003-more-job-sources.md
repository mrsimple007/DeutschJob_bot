# ADR 0003: Add Arbeitnow (Germany) and NAV (Norway) as job sources

Status: accepted, 2026-11-30

## Context

The bot found jobs only through the Bundesagentur Jobsuche API. The owner wanted more sources and Norway as a
second country, for candidates who speak English but no Norwegian. Auto mode applies by email only.

Measured on 2026-11-30 with live data:
- Arbeitnow: 0 of 300 ads contain an email address. About 1,150 jobs are in Germany; many others are in Paris,
  London and Amsterdam. The `visa_sponsorship=true` filter barely changes the result (284 vs 300).
- NAV feed: 16 of 284 active ads (6%) are in English. 9 of those 16 have a contact email. That is roughly 10–15
  English ads with an email per day across all professions.
- Jooble, Adzuna: need keys. Adzuna does not appear to cover Norway. Not measured, not added.
- Indeed, LinkedIn, StepStone, XING, Finn.no: no public search API, and their terms forbid scraping.

## Decision

1. **Arbeitnow** as a **link-only** source for Germany. It's free, needs no key, and `/search` shows the jobs with
   "via Arbeitnow". Auto mode can't use them because there is no email. It can be switched off with
   `ARBEITNOW=0`.
2. **NAV** for Norway, through a sync job. The feed is a change log, not a search, so the bot keeps a small
   table of active English ads and searches it locally. Ads that become inactive or expire are deleted (NAV
   terms). Of the contact persons only the email is stored (data minimisation).
3. Countries are set per profile (`search_countries`). Norway letters are always English. Only Bundesagentur
   jobs carry a reference number in the subject.

## Consequences

- **NAV terms, gray zone.** NAV's API terms say the application function must deep-link to the employer's own
  application. Auto-applying by email to the ad's contact person is not clearly covered. The owner chose to do
  it and will ask NAV when requesting the production token (`NAV_FEED_TOKEN`). Until then the bot uses NAV's
  public test token, which "rotates at irregular intervals" and is meant for trying the API.
- **Low Norway volume.** Expect a few matches per month per candidate, not per day.
- **Arbeitnow commercial use.** Its API terms ask commercial users to contact them and propose a monthly fee.
  The owner has to decide whether this use is commercial.
- Reply tracking matches replies to Norway applications only by message id and sender, not by reference number.
- More outbound traffic: about 400–500 NAV ad fetches per day (4 in parallel), and 15 Arbeitnow pages every
  3 hours while someone searches.
