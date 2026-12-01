# Reply outcome "Apply via portal"

## What
- Reply classification has a new category `portal`: the employer asks the candidate to apply, or re-submit,
  through their online application system, career portal or careers page.
- New outcome `portal` in `deutschjob_applications.outcome` (schema section 11).
- Sheet: Outcome "Apply via portal" (blue), added to the dropdown. Existing tabs get the new dropdown and colors
  the first time the bot touches them after a restart, and on /sync.
- Telegram: "🌐 Apply via the company's career portal", with the portal link when the email has one.
- The link is kept only if the same URL appears in the email text. HTML-only emails now keep link targets
  ("text (url)") so a "click here" portal link is not lost.
- Ranking: acknowledged/other < portal < interview/rejected/bounced. A later automatic reply ("we received your
  application") does not hide a portal request; an interview or rejection still replaces it.

## Why
Three replies on 2026-11-30 (DESY, Hoffmann SE, Covestro) asked for the application through the company's
portal. They were classified "other", so the sheet kept "Waiting" and nothing told the client to act.

## How to test
1. Run schema.sql section 11 in Supabase.
2. Optional: run the section 11 `select`, check the rows, then the `update` to move earlier portal replies.
   Set those rows' Outcome in the sheet to "Apply via portal" by hand (the bot only writes Outcome when a new reply arrives).
3. Restart the bot, then /replies → check now. A new portal reply shows 🌐 in Telegram and "Apply via portal" in the sheet.

## Rollback
Revert the commit. In SQL: `update deutschjob_applications set outcome = 'other' where outcome = 'portal';`
then re-create the check constraint without `'portal'`.
If the code runs before section 11, a portal reply is stored as `other` in the DB (logged warning); the sheet
and the notification still show the portal status.
