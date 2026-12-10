# ADR 0008: Expatrio blocked account as a copy-paste guide, not an auto-fill

Date: 2026-12-10 · Status: accepted

## Context
After /videx, applicants asked for the same help with the Expatrio blocked account. Unlike VIDEX (a public form
that only produces a PDF), Expatrio opens a bank contract in the applicant's name: account with email and
login, terms to accept, a payment, and a passport identity check (IDnow / Postident) that only the applicant can do.

## Decision
- `/expatrio` sends a step-by-step guide with the profile's saved /videx answers as tap-to-copy values. The
  applicant fills the pages on their own device. The bot never opens expatrio.com for them, never accepts terms,
  never creates an account and never handles their login.
- Users: the applicants themselves. Product: "Blocked account only". Default amount 1100 €/month (business
  choice, above the 992 € Expatrio shows as the minimum); 992 € and 1200 € offered.
- The steps before the account were mapped on 2026-12-10 with fake values; the application after "Accept and apply
  now" was not opened (it would accept the terms and create an account), so that part is marked "check on the page".

## Alternatives
- Headless auto-fill and submit (like /videx): rejected. It would create a financial account and accept a contract
  on someone's behalf, handle their login, break on page changes and on bot checks, and a failed run cannot be
  continued by the applicant.
- Fill in the applicant's own browser (extension / page): better experience, much more work, no help on phones.

## Consequences
- No legal or blocking risk, works on phones, survives page changes (the text may get outdated, the flow does not
  break). The applicant still types or pastes each value.
- Part 2 field names need mapping from real screenshots; fees are hard-coded and must be checked from time to time.
