# /videx: AI auto-fill from notes and document photos

Date: 2026-11-30

## What

After choosing the visa type, `/videx` asks how to fill:
- **🤖 Auto from text + photos**: the user sends any number of messages (notes in any language) and up to 8
  photos, images or PDFs (max 10 MB each), then taps **🧠 Analyse now**.
- **✍️ Answer questions**: the previous flow, one question at a time.

Auto:
1. Gemini gets a prompt listing every question (key, type, label, hint, options) plus the notes and files. It
   returns `{"answers": {...}, "unsure": [...]}`.
2. `videx_spec.ai_accept` validates every value like a typed answer: VIDEX rules, transliteration, dates, country
   matching and list keys.
   - Valid and sure: stored, marked 🤖.
   - Unsure: not stored, but offered as a suggestion button when the question is asked.
   - Invalid: not stored, and the question shows what the AI read and why it is invalid.
   - Declarations (criminal record, deportation, disease) and unknown keys: ignored.
3. The bot asks only the remaining questions, including the declarations, then shows the review. 🤖 marks the
   AI answers. An AI answer the user edits loses the mark.
4. If Gemini is overloaded, the collected messages are kept and the user taps Analyse again.

Changed files:
- `videx_spec.py`: `NEVER_AI`, `AI_PROMPT`, `ai_prompt()`, `ai_accept()`. `summary_rows` also returns the key.
- `videx_bot.py`: mode choice, `start_collect`, `on_media`, `analyse`, collect mode in `on_text`, AI
  suggestions and notes in questions, 🤖 marks in the review. New callbacks: `vx:auto`, `vx:man`, `vx:go`.
- `main.py`: `on_media` in handler group -1 for photos and documents. It takes them only while auto-fill is
  collecting and then stops the CV and attachment handlers. Otherwise they pass through as before.
- `readme.md`, `docs/adr/0002-videx-ai-extraction.md`.

## Why

The owner has the applicant's information as notes and scans. Typing it into about 70 questions was the slow part.

## Data protection

- Notes and files go to Google Gemini (free tier, accepted by the owner, see ADR 0002). The user is told before
  sending.
- Files live in memory only until the analysis (or Stop). They are not stored in Supabase or Storage.
- Logs: counts and keys only.

## How to test

No schema or dependency change.

1. `/videx` → Language course → **🤖 Auto**. Use **made-up data** only: a typed note with name, birth date and
   place, parents, school, and a German postcode with 4 digits (to see the invalid path).
2. Optional: a photo of a passport **specimen** (sample images published by authorities), never a real person's.
3. Tap Analyse. Expected: a summary message, then only the missing questions. The invalid postcode is asked with
   the AI's reading shown, and the three declarations are asked.
4. Review: AI answers have 🤖. Edit one and the mark disappears.
5. Fill and check the PDF.
6. Send a photo outside /videx and check the old message about /files still appears.

Automated checks (outside the repo, fake Gemini and Telegram, fake data):
- auto flow: inbox counting, empty-Analyse guard, Gemini busy then retry, prompt content (declarations not
  included), cleanup and validation of AI values, declarations and unknown keys dropped, unsure value offered as
  a suggestion, invalid value shown, photos cleared after analysis, 🤖 marks in the review;
- the manual flow for both visa types, with a real VIDEX fill, and the rejection path.

**Not tested:** the real Gemini model on real-looking input. The extraction quality (MRZ reading, transliteration)
has to be checked with step 1–2 above.

## Rollback

Revert the commit. Stored answers stay compatible: auto-fill writes the same keys as the questions.
