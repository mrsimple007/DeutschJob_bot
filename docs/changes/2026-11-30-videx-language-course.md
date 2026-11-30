# /videx: Language course visa

Date: 2026-11-30

## What

`/videx` offers a second ready visa type: **🗣 Language course (national D visa)**.

- Same VIDEX long-stay form as Skilled worker. The purpose of stay is set to **"Sprachkurs"**. On the live form,
  this purpose adds no extra fields (checked 2026-11-30).
- The reference is the **language school** ("Bildungseinrichtung/Firma/Organisation"). Its field of activity is
  suggested as "Bildung".
- The question "job you will do in Germany" is not asked. It is optional on the form.
- Living costs are prefilled as `SPERRKONTO` (blocked account). The formal declaration of commitment
  (Verpflichtungserklärung) is always "no". Sponsor-funded applications are not supported yet.

Answers are still one encrypted set per profile, shared by all visa types:
- shared between both visa types: personal, family, parents, profession, home address, passport, earlier stays,
  "Stay" yes/no questions and declarations;
- separate for the language course (prefix `lc_`): entry date, stay until, school and its contact person, living
  costs, address in Germany. A profile's skilled worker employer is never reused as the school.

Skilled worker keeps its original answer keys, so its saved answers still load. Only some question labels changed
wording (e.g. "Employer in Germany: name").

Changed files:
- `videx_spec.py`: `_skilled()` became `_long_stay(visa)`, configured by `_LONG`. Adds the `language` visa type.
- `videx_bot.py`: list questions show a suggestion button (used for "Bildung"). Updated the "comes next" text.
- `readme.md`: VIDEX section.

## Why

The applicants the owner processes apply for language course visas, not skilled worker visas.

## How to test

No schema or dependency change. The deploy steps of 2026-11-29 still apply if not done yet.

1. `/videx` → "🗣 Language course". Answer with **made-up data**.
2. On a profile that already has Skilled worker answers, personal and passport questions are skipped. The school
   questions are asked fresh.
3. Expected suggestions: field of activity "Bildung", living costs "SPERRKONTO".
4. Fill. Expected PDF: "Sprachkurs / Language course", the school name, `SPERRKONTO`, and the course end date.

Automated checks (outside the repo, fake data, live VIDEX):
- language course end-to-end fill: the PDF contains Sprachkurs, the school, SPERRKONTO and the end date;
- Telegram flow for the language course: 72 questions, invalid input, Back, Skip, a stale button, edit, review, the
  rejection path and fill;
- Skilled worker: the same flow test and the end-to-end fill, unchanged results.

## Rollback

Revert the commit. Stored `lc_*` answers stay in the encrypted blob but are unused. "Forget saved visa answers"
or `/delete` removes them.

## Known limits

- Blocked account only. A sponsor with a Verpflichtungserklärung needs extra fields (authority, date, sponsor
  details), which are not mapped yet.
- Same limits as Skilled worker: one child row, up to 3 earlier stays.
