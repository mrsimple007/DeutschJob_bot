# ADR 0006: Website application forms with Playwright + AI field mapping

Date: 2026-12-01 · Status: accepted (pilot)

## Context
Two thirds of Bundesagentur ads link to a website instead of an email. Employers also reply "apply on our portal".

## Decision
- Generic engine: Playwright reads any form; Gemini maps facts to fields; the code validates and fills. No
  per-site scripts (thousands of sites), no autonomous browser agent (slow, costly, hard to control).
- Stop before submit; submit is a separate, explicit step.
- Auto mode may submit by itself (product decision) only when every required field is filled from facts with no
  doubt, never in DRY_RUN, inside the work window. Everything else becomes a preview for the candidate.
- No accounts / logins / CAPTCHA / bot-check bypass: reported and left to the candidate.
- Pilot behind `WEBFILL` (test profiles first); measure before widening.

## Consequences
- Wrong or odd answers are possible on unknown forms; the preview and the strict auto-submit rule limit them.
- Chromium in the bot process: one form at a time, about 300–500 MB while running.
- Job sites change; success rates must be watched (logs: prepared / blocked reason / submitted).
