# ADR 0002: Draft VIDEX answers with Gemini from free text and document photos

Status: accepted, 2026-11-30

## Context

Answering about 70 VIDEX questions one by one is slow. The owner already has the applicant's information as
notes, a passport scan and the school letter. They want to send these once and let the bot fill the form.

## Options

1. **Gemini drafts, the bot validates, the user confirms (chosen).** Gemini returns answers keyed by question.
   Each value then runs through the same VIDEX validation as a typed answer. Values Gemini marks "unsure" are only
   offered as a suggestion. The review marks AI answers with 🤖.
2. **Fill-in template without AI.** The bot sends a template and the user pastes it back filled. Nothing goes to a
   third party, but it's barely faster than the questions and gives no help with the passport.
3. **Gemini fills, then straight to VIDEX.** Fastest, but a misread passport number or date ends up on an official
   form unseen.

## Decision

Option 1, with Gemini via the bot's existing key pool and model chain (`llm.gemini_json`).

- The declarations (criminal record, deportation, disease) are never taken from the AI. They are always asked
  with buttons, because they are legal statements by the applicant.
- The prompt forbids guessing and asks for the MRZ for passport fields. Countries are ISO3 codes. List answers
  must be option keys, and unknown keys are dropped.

## Consequences

- **Personal data goes to Google**: passport images, birth data and parents' names. The owner accepted the free
  tier, under which Google may use inputs to improve its products. Switching to a paid key (no training use)
  needs no code change, only a different `GEMINI_API_KEY`. The bot tells the user before they send files.
- Photos are held in process memory (`ctx.user_data`, no persistence configured) until the analysis and dropped
  right after it, or on Stop. They are not uploaded to storage. Telegram keeps them in the chat history.
- Logs contain counts and question keys, never values or file content.
- Accuracy depends on the model and the photo quality. Validation catches format errors but not a plausible
  wrong value (e.g. one wrong digit in a passport number). That is what the 🤖 review marking is for.
