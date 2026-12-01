# ADR 0005: VIDEX mini app served by the bot process

Date: 2026-12-01 · Status: accepted

## Context
Checking ~60 VIDEX answers one chat message at a time is slow. A Telegram Web App can show all answers on one
screen. It needs a public HTTPS URL; the bot used long polling and had no web server.

## Decision
- aiohttp server **inside the bot process** (same event loop, started in `post_init`), not a separate service:
  it shares the VIDEX cache, the Playwright lock, the bot (to send the PDF) and open chat sessions. Railway gives
  the HTTPS domain; ngrok for local tests. Off unless `WEBAPP_URL` is set.
- **Server-driven form**: the page renders what `/api/state` returns and posts single answers; `videx_spec` stays
  the only place with questions, conditions and validation. No build step, no framework: one HTML, CSS and JS file.
- Auth by Telegram `initData` HMAC, no cookies or own sessions.
- AI marks (🤖, suggestions, invalid readings) are kept in memory per profile; losing them on restart only removes
  the hints, not answers.

## Alternatives
- Separate web service + shared DB: two deployments and a way to send the PDF; not worth it for one screen.
- Edit-any-answer screen in chat: no hosting, but clumsy for 60 fields.

## Consequences
- The bot process now accepts inbound HTTP: one more attack surface, covered by HMAC auth, ownership checks,
  upload limits and CSP.
- One instance only (in-memory marks, Playwright lock), which matches the bot's single polling instance.
