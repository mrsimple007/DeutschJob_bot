# /videx and /expatrio: choose the client first

## What
- `/videx` and `/expatrio` start with **"Whose form / account? Choose the client"**: one button per profile of
  this Telegram account, labelled with the client's name from the saved visa answers (as in the passport), else
  the profile name, and how many answers are saved. Every following screen shows **👤 Client: NAME**.
- `/videx` has **➕ New client** (an empty profile, up to `MAX_PROFILES` = 10). It is not made the active profile,
  so job search keeps running on the current one. **👥 Other client** goes back to the list.
- With only one profile there is no list: the flow opens for it directly (with ➕ New client in /videx).
- The chosen client is remembered per flow (`user_data["vx_pid"]`, `["ex_pid"]`) and checked on every pick: only
  profiles this account owns (`handlers.owned_profile`); a deleted client falls back to the active profile.
  VIDEX answers, "Forget saved visa answers", the mini app button and the Expatrio button all use the chosen client.
- `/expatrio`: month buttons are now 1, 3, 4, 6, 9, 12 (two rows). The /videx button for missing values and
  "🔁 Change choices" keep the same client.
- Code: `videx_bot.py` (`clients`, `client_pick_kb`, `picked_client`, `client_pid`, `new_client`, `client_menu`),
  `expatrio_bot.py`.

## Why
One account manages many clients; the flows used the active profile silently, so answers could land on the
wrong client.

## How to test
1. Account with 2+ profiles: `/videx` → list with names → pick one → menu shows "👤 Client: …" → answer a question
   → the answer is saved on that client (open /videx again, the count changed only for them).
2. `/videx` → ➕ New client → menu for "New profile"; `/profiles` shows it; the active profile did not change.
3. `/expatrio` → pick a client → 4 months → 992 € → total €4 123, header shows the client.
Automated (scratchpad, fake data): `extest/test_expatrio.py`, 71 checks.

## Rollback
Revert the commit. Profiles created with ➕ New client stay (delete them in /profiles if not wanted).
