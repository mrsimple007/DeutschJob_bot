# Website application forms (pilot)

## What
- `webfill.py`: Playwright (async) opens a job's application page, closes the cookie banner ("only necessary"
  first, also in shadow DOM), follows "Jetzt bewerben / Apply" links and buttons (new tabs, iframes, up to 3 hops),
  reads the form (labels, types, options, required), asks Gemini to map the candidate's facts to the fields
  (`plan_sync`, JSON), validates the answers against the field (option lists, types), fills text / selects /
  radios / checkboxes, uploads CV, letter PDF and attachments, goes through "Weiter" steps (max 5), and **stops
  before submitting** with a screenshot. `submit()` clicks the send button and checks for a confirmation.
- Stops and reports instead of filling when the page has a **login**, a **CAPTCHA**, a **bot check** (Cloudflare),
  a **country block**, or no form. These are never bypassed.
- `webfill_bot.py`: Telegram side.
  - Draft of a website job (✍️ Apply on a job without email): **🤖 Fill the website form**.
  - "🌐 Apply via portal" reply with a link: **🤖 Fill the portal form** (uses the link from the employer's mail).
  - Result: screenshot + filled answers (🤔 = not certain) + still-empty required fields, with **✅ Submit**
    (only when nothing required is empty), **🔗 Open the page**, **✖ Skip**. The form stays open 30 minutes.
  - Submitted → status `applied_manual` ("Applied (website)" in the sheet).
- **Auto mode** (decision: auto-submit allowed): jobs without email whose link is not the Bundesagentur page are
  tried after the email queue, max 3 per scan (`WEBFILL_PER_SCAN`), within the daily limit, the employer
  cooldown and the work window (or ⚡ Run now). The bot submits by itself only when **every required field was
  filled from the facts with no doubt**, never in `DRY_RUN`. Otherwise the candidate gets the preview. A summary
  follows: "N sent · N waiting for you · N need a manual application". Auto website applications count toward the
  daily limit.
- Pilot switch `WEBFILL`: `test` (default, `TEST_PROFILE_IDS` only), `all`, `off`.
- Fix: the Bundesagentur v6 API names the application link `externeURL`; `jobs.py` read `externeUrl`, so the
  employer's / job board's link was never used and "Open" always went to the BA page.
- Consent text for auto mode mentions website forms (EN / UZ).

## Which jobs get a website route (`webfill_bot.apply_url`)
| Job | Route |
|---|---|
| Bundesagentur with email | email (unchanged) |
| Bundesagentur with `externeURL` | that link |
| Bundesagentur without link | an application / career link written in the ad text (`www.firma.de/karriere/…`, Personio, softgarden …); a plain homepage or social link is not used; nothing found = skipped (applying on arbeitsagentur.de needs a BA login) |
| Arbeitnow | its job page (was skipped as "link only") |
| NAV without email | the ad's `applicationUrl`, else the NAV ad page ("Søk her" is followed) |
- Bundesagentur jobs stored before the `externeURL` fix get the link from the fresh search result and are saved again.
- Norwegian button words added (søk her, gå til søknad, neste, send søknad, takk for din søknad).
- `WEBFILL_PER_SCAN` env, default 5 (was fixed at 3); still within the daily limit and the employer cooldown.

## Real-site run (fake candidate, real Gemini, nothing submitted), after the fixes
27 job sites (one per site), target 5: **4 forms filled** (mein-pflegejob, bewerbung.jobs, jobs-oberlausitz,
crabster). Skipped: 10 no form found, 5 bot check / firewall / Forbidden, 4 country block (the run was from
Uzbekistan), 1 CAPTCHA, 1 login, 1 form without a send step, 1 timeout (AI overloaded; the AI mapping now has a
90 s limit). The first run, before these fixes, filled 2 of 12. Roughly 1 in 6 website jobs gives a fillable form
from Uzbekistan; `/webtest` therefore tries up to 4× the wanted number (max 40).

## /webtest
`/webtest [N]` (1–10, default 5) picks N new website jobs of the active profile (no email, a web route, one per
employer, best match first) and fills them one after another in preview mode: nothing is submitted without
✅ Submit. Useful because in auto mode email jobs use the daily limit first. Not in the / menu.

## Facts the AI may use
CV profile (name, email, phone, city, languages, experience, education), the cover letter, the profile **note**
(put salary, start date, address, work permit, salutation there: the AI uses them only from there) and the job.
Never invented: missing facts leave the field empty and block auto-submit.

## Safety
- No CAPTCHA solving, no logins, no account creation, no bot-check bypass.
- Requests to private / internal addresses (localhost, 10.x, 169.254.x, *.internal …) are blocked: job links come
  from the internet. Downloads off. One form at a time; max 3 open previews; sessions expire after 30 minutes.
- Form labels are treated as untrusted data in the prompt. Answer values are never logged (only counts and keys).
- A prepared form can be submitted only by the profile it was prepared for.

## Measured on real sites (read-only probe, 20 job sites, run from Uzbekistan)
7 form found (5 with a send button), 3 country block (expected to pass from an EU server), 3 Cloudflare bot check,
1 login, 6 no form found. Expect roughly a third of website jobs to reach a fillable form, and fewer to be complete
enough for auto-submit. **Run the Railway service in an EU region** (some German job sites block other countries).

## How to test
1. `WEBFILL=test`, your profile in `TEST_PROFILE_IDS`, `DRY_RUN=1`.
2. 🔎 Find jobs → a job "Apply on the company website" → ✍️ Apply → 🤖 Fill the website form.
3. Check the screenshot and answers. In DRY_RUN tap ✖ Skip (✅ Submit really sends).
4. ⚡ Run now: website jobs are tried in the background; previews arrive, nothing is auto-submitted in DRY_RUN.
Automated (scratchpad, local fixture pages, fake planner): `test_webfill.py` (job page → new tab → form, cookie
banner, salutation left empty, privacy ticked / newsletter not, CV upload, confirmation; required unknown →
no auto-submit; note answers it → auto ok; two-step form; iframe; CAPTCHA / login / no form blocked; private
address refused; session per profile) and `test_webfill_bot.py` (manual fill → preview → Submit → status; Skip;
missing field → no Submit; portal link from reply; not-allowed profile; auto: submitted / waiting / skipped,
DRY_RUN never submits). Not tested: real Gemini mapping quality, real submissions.

## Rollback
`WEBFILL=off` (buttons and auto mode off), or revert the commit. No schema change.
