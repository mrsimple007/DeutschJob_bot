# /videx: fill the German visa form (Skilled worker)

Date: 2026-11-29

## What

New `/videx` command (and a "🛂 VIDEX visa form" button in the main menu). It is not connected to job search.

1. The user picks a visa type. Skilled worker (national D visa) is ready; Job seeker, Study and Schengen show "soon".
2. The bot asks about 70 questions of the official VIDEX long-stay form. Some are prefilled from the CV:
   name, phone, email, city and job title. Answers are given as typed text or buttons (lists, yes/no, countries).
3. Each answer is validated with VIDEX's own live validation rules and lists (public GET endpoints of
   videx.diplo.de, cached for 12 h).
4. A review lists every answer. Any answer can be edited.
5. "Fill VIDEX form now" opens the form in headless Chromium, fills it, clicks "Weiter" and downloads:
   - the barcode PDF the applicant prints and signs;
   - the VIDEX save file (JSON), which can be re-imported on the site via "Daten importieren".

   Both are sent to the chat.
6. On rejection, the user gets VIDEX's message, the affected fields (as question labels), a screenshot and a
   `.txt` answer sheet for filling the form by hand.

New files:
- `videx_spec.py`: questions, cleanup (UPPERCASE Latin, Cyrillic transliteration, dates, phone), validation and
  answer-to-form mapping.
- `videx_fill.py`: Playwright filler (sync, run via `asyncio.to_thread`, one browser at a time).
- `videx_bot.py`: Telegram flow (`/videx`, `vx:` callbacks, free-text answers).

Changed files:
- `main.py`: registers `/videx`, the `^vx:` callbacks, and a `TEXT & ~COMMAND` handler. That handler only acts
  while a VIDEX question is open; no other handler used free text.
- `handlers.py`: menu button, command list, and the `/delete` text now mentions visa answers.
- `db.py`: `get_videx_enc` and `set_videx_enc`.
- `schema.sql`: section 9 adds the `videx_enc` column.
- `requirements.txt`: adds `playwright`.

## Why

The user fills VIDEX for several candidate profiles. Typing about 70 fields by hand per person is slow and
error-prone, because VIDEX accepts only UPPERCASE Latin, strict date formats and length limits. The approach is
in `docs/adr/0001-videx-browser-fill.md`.

## Data protection

- Answers include passport number, birth data, parents and addresses. They are stored only as Fernet-encrypted
  JSON (`deutschjob_users.videx_enc`, same `ENCRYPTION_KEY` as SMTP passwords).
- The data is deleted with the profile row (`/delete`) or with "Forget saved visa answers".
- Values are never logged; logs contain the profile id and question keys only.
- The PDF, the save file and the screenshot are held in memory, sent to the owner's chat and not stored. The
  browser's temporary download folder is removed when the browser closes.
- The data goes to videx.diplo.de, because the site renders the PDF on its server. That happens anyway when a
  person fills the form by hand.
- Answers typed in Telegram stay in the Telegram chat history. That is outside the bot's control.

## How to test

1. Run `schema.sql` section 9 in Supabase.
2. On the server, run `pip install -r requirements.txt`, then `playwright install --with-deps chromium`.
3. In Telegram, open `/videx`, choose Skilled worker and answer with **made-up data** (e.g. MUSTERMANN). Then:
   - try a wrong date (`31.02.1990`) and a Cyrillic place name;
   - use Back and Skip;
   - finish, review, edit one answer, then fill.
4. Expected: a 6-page PDF "Antrag auf Erteilung eines nationalen Visums" with barcodes, plus a `Visumantrag_*.json`.
5. Failure path: VIDEX rejects a 4-digit German postcode. To trigger it, temporarily change the stored answer
   in a test session (as the scratch test does). Expected: the reason, the field label, a screenshot and
   `videx_answers.txt`.
6. Open `/videx`, tap "Forget saved visa answers" and confirm. The column must be null afterwards.

The automated tests ran outside the repo with fake Telegram, DB and crypto objects, real VIDEX rules and a real
fill. They used fake data only:
- end-to-end spec and fill, covering married, a child and two earlier stays; all values appear in the PDF;
- the full Telegram flow: 73 questions, invalid input, Back, Skip, a stale button, edit, review, fill, the
  rejection path, and forget.

## Rollback

1. Revert the commit. The bot runs without Playwright installed: `/videx` would then report "Playwright is not
   installed".
2. Optionally clear stored data: `update deutschjob_users set videx_enc = null;`
3. Optionally drop the column: `alter table deutschjob_users drop column videx_enc;`

## Known limits

- One child row on the web form: further children must be added by hand. The bot says so in the review and
  after filling.
- Up to 3 earlier stays in Germany.
- Only the employer ("Bildungseinrichtung/Firma/Organisation") is offered as the reference type.
- If VIDEX changes its field ids, filling reports "field not shown on the form" and the user gets the answer sheet.
- VIDEX has a CAPTCHA setting (`captchaEnabled`, currently false). If it is switched on, the bot stops and
  sends the answer sheet.
