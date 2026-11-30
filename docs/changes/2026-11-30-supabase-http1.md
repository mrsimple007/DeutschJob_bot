# Supabase client: HTTP/1.1 connection pool (fixes "[Errno 35] Resource temporarily unavailable")

Date: 2026-11-30

## What

`db.py` creates the Supabase client with its own `httpx.Client`:
- `http2=False`: an HTTP/1.1 connection pool, at most 20 connections;
- timeouts: 30 s read, 10 s connect, 60 s write (for CV and attachment uploads up to 10 MB).

The database (postgrest) and storage clients both use it. Auth isn't used by the bot.

## Why

The bot calls Supabase from many threads at once (`db.arun` → `asyncio.to_thread`, concurrent Telegram updates,
scans, NAV sync). supabase-py 2.x opens one shared **HTTP/2** connection (`http2=True` in
`postgrest/_sync/client.py`), and that isn't safe to use from several threads. On macOS it fails with
`httpx.ReadError: [Errno 35] Resource temporarily unavailable`. The deeper searches and the Norway sync made more
calls overlap, so the error showed up more often.

## How to test

1. Restart the bot. Run ⚡ Run now and /search in parallel on two profiles. No `ReadError` in the log.
2. Upload a CV (storage upload) and send an application. Both must still work.

Automated check (outside the repo): the real `db.py` against a local fake Supabase server, with a placeholder key.
- requests go over HTTP/1.1 to `/rest/v1/<table>` with the `apikey` header;
- the postgrest and storage clients use the shared client;
- 400 parallel calls from 40 threads, 0 errors.

## Rollback

Revert the commit. The client then goes back to supabase-py's default HTTP/2 connection.
