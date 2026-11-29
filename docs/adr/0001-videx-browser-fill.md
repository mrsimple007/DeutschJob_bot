# ADR 0001: Fill VIDEX through its web form in a headless browser

Status: accepted, 2026-11-29

## Context

VIDEX (videx.diplo.de) is the German Foreign Office's online visa application form. It has no submission API. It
prepares a printout with barcodes that the applicant signs and brings to the appointment. We want the bot to
produce that printout from answers collected in Telegram.

What we observed on 2026-11-29:
- An Angular single page. Element ids equal the data-model paths (e.g. `antragsteller.pass.passnummer`).
- Public JSON endpoints serve validation rules (`validation-metadata`) and dropdown lists (`valuelists`).
- "Weiter" validates in the browser, then `POST /api/visum-antrag/pdf` renders the PDF on the server.
- No CAPTCHA (`captchaEnabled: false` in `/api/visa-env-config`).

## Options

1. **Fill the web form in headless Chromium (chosen).** Uses the same path as a human. The form's own
   validation and conditional logic run, and we get exactly the PDF a person would get.
2. **Build the save JSON and import it via "Daten importieren".** Fewer browser steps, but the import format
   isn't documented (nested value-list objects). Breakage would be silent.
3. **Call `POST /api/visum-antrag/pdf` directly.** Fastest, but it skips the form's validation, relies on an
   undocumented API and looks like scraping rather than use of the form.

## Decision

Option 1. The questions and validation live in `videx_spec.py`, keyed by element id. Validation uses VIDEX's
live rules. `videx_fill.py` sets fields by id and reads back text values to catch truncation. It reports
missing or invalid fields, so a changed form fails loudly and the user gets an answer sheet as a fallback.

## Consequences

- The server needs Chromium (`playwright install --with-deps chromium`, about 300 MB). Fills are serialised
  (one browser at a time) to bound memory.
- A fill takes about 10–60 s.
- Field ids can change when VIDEX is updated. The filler then lists the failing fields. The spec has to be
  updated by running the probe again.
- The web form only renders one child row. Additional children are a documented manual step.
