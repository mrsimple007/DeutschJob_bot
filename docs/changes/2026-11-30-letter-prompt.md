# Stronger cover letter and a short email text

Date: 2026-11-30

## What

`llm.write_letter_sync` returns `{subject, body, email, lang}`:
- **body**: the cover letter, attached as a PDF. 150–230 words in 4 short paragraphs:
  - a greeting, by name if the ad names a contact person;
  - a specific opening;
  - 2–3 requirements of the ad, each answered with a real fact from the profile;
  - practical details only from the candidate's note;
  - a plain close.
- **email**: the text the application is sent with, 40–90 words: the role, the single strongest fact, the
  attachments, then name and phone.
- **subject**: "Bewerbung als <title> – Referenznummer <refnr>" for Bundesagentur jobs, without the reference
  for other sources, and without gender tags such as (m/w/d).

How it should sound, as written into the prompt:
- plain and specific, with varied sentence length;
- the register follows the job;
- for German A1–B1 candidates, simple and correct German, so the letter matches how they speak in the interview;
- per-language lists of banned stock phrases ("Hiermit bewerbe ich mich", "I am writing to express", "passionate",
  "dynamisch", …);
- no em dashes, exclamation marks, bullets or placeholders.

`_letter_issues` checks the draft:
- banned phrases, em dashes and exclamation marks, placeholders;
- length, the closing and the name;
- **numbers that appear neither in the profile, the note nor the ad**, which catches invented facts.

If anything is found and at least 30 s are left before the deadline, Gemini rewrites once with the list of
problems. The rewrite is used only if it is complete and has fewer problems. Otherwise the first draft is kept.

`mailer.send`: the email body is `letter["email"]` when the letter PDF is attached. Without the PDF (PDF error)
or for older letters without `email`, the full letter is the body as before.

Previews (manual apply and auto-apply notices) show the email text under the letter.

## Why

The owner asked for stronger, more human letters and messages. The same long letter in the email body and in the
PDF read as automated.

## How to test

With DRY_RUN=1:
1. Apply on a Bundesagentur job and on a 🇳🇴 job (test profile). Read both letters, the email text and the
   subject.
2. Look for stock phrases, invented numbers and (m/w/d) in the subject. The log shows
   `[letter] … rewriting once (…)` when the check found something.
3. The test mail has a short text and the PDF attached.

Automated checks (fake Gemini, fake data): the prompt content for German, Norway and Arbeitnow (reference,
country, language, banned list), the check (banned phrase, em dash, invented number, length), rewrite chosen or
rejected, a failed rewrite, and no rewrite when time is short.

**Not tested: the quality of real Gemini output.** Judge it with step 1.

## Rollback

Revert the commit. Stored letters with an `email` field keep working with the old code, which ignores the field.
