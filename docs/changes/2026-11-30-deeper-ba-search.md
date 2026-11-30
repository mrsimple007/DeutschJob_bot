# Deeper Bundesagentur search (more jobs with email per day)

Date: 2026-11-30

## What

- `jobs.py`:
  - `MAX_PAGES` goes from 3 to 8 (up to 400 hits per title) and `MAX_JOBS` from 200 to 1,000.
  - Hits are mixed evenly across the profile's titles before the cap. Before, hits were appended title by title,
    so the first one or two titles filled all 200 places.
  - Details are fetched only for jobs not yet in `deutschjob_jobs`. Stored jobs (marked `_d`, i.e. details
    fetched successfully) are reused. A failed detail fetch is not stored, so it is retried on the next scan.
  - The search cache (3 h) stores only the reference numbers in result order (`CACHE_VERSION` v3). Jobs are loaded
    from `deutschjob_jobs`, which keeps cache rows small.
  - Descriptions are capped at 4,000 characters (letters use 3,000).
- `db.py`:
  - `get_jobs`: batched lookup.
  - `upsert_jobs`: in chunks of 100.
  - `recent_employers`: one query per scan for the 30-day cooldown. It replaces `employer_recent`.
- `autopilot.py`: the cooldown uses that set and also blocks a second job from the same employer within one scan.

## Why

Run showed "200 found · 8 new with email · 0 queued" again and again. The pool was capped at 200 and cached, so
every scan saw the same jobs. After a few days they were all already seen or blocked by the employer cooldown.

## How to test

No schema change. Restart the bot.

1. ⚡ Run now on a profile. The first scan of a title set takes about 30 s. The log shows
   `[jobs] 1000 unique jobs: 0 known, fetching details for 1000 new`.
2. Run again after 3 hours, or with other titles. The log shows "… N known, fetching details for M new", with M
   small.
3. Expected: "🇩🇪 Germany: ~1000 found · N new with email". About 25% of the jobs have an email.

To reach 30 applications per day, set the profile's daily limit to 30. Whether 30 new email jobs exist depends on
the titles and the city.

Automated checks (live Bundesagentur API, in-memory DB):
- 6 common titles: 1,000 jobs, 272 with email; the first scan took 28 s with 1,000 detail calls.
- A fresh search reused 999 stored jobs: 1 detail call, 3 s.
- The cache hit keeps the order, and the cache holds reference numbers only.
- Titles are spread evenly in the first 200 (33–34 each).
- `scan_user`: per-country counts, cooldown for a recent employer and for the same employer twice in one scan.

## Risks

- The first deep scan per title set makes up to 1,000 detail requests to the unofficial Bundesagentur API, at
  8 in parallel. If it starts answering 429, lower `DETAIL_CONCURRENCY` or `MAX_JOBS`.
- Jobs stored before this change don't have the `_d` mark, so their details are fetched once more.

## Rollback

Revert the commit. Old cache rows (v2) and the new ones (v3) don't conflict.
