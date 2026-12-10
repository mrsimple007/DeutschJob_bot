# Website forms: send button in pop-ups, covered buttons

## What
- `_BUTTONS_JS` marks buttons inside an open pop-up (`[role=dialog][aria-modal=true]`, `dialog[open]`,
  `.modal.show`); `_final_button` uses only those when a pop-up is open.
- `submit()`: if the click fails, closes cookie banners and tries once more (5 s); then returns `ok: False` with a
  screenshot (the bot shows "could not send" + 🔗 Open the page). No unhandled exception.

## Why
Real run: a Vue/Bootstrap site opened the form in a modal; the bot picked the "Apply" button behind it, the
modal intercepted the click for 10 s and the handler crashed with an unhandled TimeoutError.

## How to test
Scratchpad `test_modal.py` (form in a pop-up with an "Apply" button behind it → sent with the pop-up's button;
covered send button → `ok: False`, nothing sent). `test_webfill*.py`, `test_sites.py`, `test_webtest.py` pass.

## Rollback
Revert the commit.
