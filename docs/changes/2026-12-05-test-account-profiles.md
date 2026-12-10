# Test account covers all its profiles

## What
`sources.is_test(u)` is true when the profile id **or its owner's Telegram account id** is in `TEST_PROFILE_IDS`.
`sources.norway_wanted()` looks at all profiles of a listed account. The `/webtest` hint mentions the account id.
Unchanged: admin "Send failed" alerts and the daily summary leave out only the ids listed (autopilot.py).

## Why
Extra profiles have their own negative ids. With only the account id listed, the second profile's 📍 Location
screen showed Germany only, without 🇳🇴 Norway.

## How to test
Restart the bot, switch to the second profile, open 📍 Location: 🇩🇪 Germany and 🇳🇴 Norway toggles show. Checked
against the live database (read only): both profiles of the listed account are test profiles, another account
is not.

## Rollback
Revert the commit, or list each profile id in `TEST_PROFILE_IDS`.
