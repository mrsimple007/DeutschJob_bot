# /expatrio: blocked account copy-paste guide

## What
- New command `/expatrio` (also "🏦 Blocked account (Expatrio) guide" on the `/videx` screen, and in the `/` menu
  in English and Uzbek). Code: `expatrio_bot.py`; wired in `main.py` (`ex:` callbacks).
- Three button questions: profession (Expatrio's own 14 options), months (3 / 6 / 9 / 12) and amount per month
  (**1100 € recommended**, 992 € minimum, 1200 €). Then three messages:
  1. Part 1, the steps on expatrio.com before the account, mapped on 2026-12-10 ("Blocked account only" link,
     profession, insurance later, age, dependents, amount, duration, skip insurance offer, terms). Shows the total
     to transfer: blocked amount + 119 € set-up + 9 € per month (1100 × 12 → €13 427; 992 × 12 → €12 131, which
     matches Expatrio's calculator).
  2. Part 2, account and application, with the profile's saved /videx answers as tap-to-copy values (name, birth,
     nationality, passport, address, phone, email, language school or employer). Marked "not mapped yet, check
     on the page". Missing values say where to take them from.
  3. Part 3, what only the applicant does: confirm email, transfer the money, get the blocked account
     confirmation, `SPERRKONTO` in /videx, IDnow / Postident and activation after arrival.
- Nothing is automated on expatrio.com and nothing is sent there. Choices live in `ctx.user_data` only; no new
  table, no new dependency. Values are never logged (only the profile id and how many values are missing).

## Why
Applicants for language-course and study visas need a blocked account; most of what Expatrio asks is already
saved in /videx. See ADR 0008 for why it is a guide and not an auto-fill.

## Known gaps
- Part 2 is unmapped (behind Expatrio's login). Send screenshots of those pages to map field names and order.
- Fees (119 € + 9 €/month) are hard-coded as shown on 2026-12-10: `SETUP_FEE`, `FEE_PER_MONTH`.
- English only, like /videx.

## How to test
1. Restart the bot, `/expatrio` → Language student → 12 months → 1100 € (recommended).
2. Expect three messages: total €13 427; values from /videx; tap a grey value → copied.
3. With a profile that has no /videx answers: values say "not saved…" and a "🛂 Save passport data in /videx" button.
4. `/videx` shows the "🏦 Blocked account (Expatrio) guide" button.
Automated (scratchpad, fake data): `extest/test_expatrio.py`, 52 checks.

## Rollback
Revert the commit (removes the module, the command, the menu entry and the /videx button). No data to clean up.
