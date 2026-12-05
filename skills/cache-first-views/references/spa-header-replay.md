# SPA Header Replay

Recover the exact header set a first-party SPA sends, then replay it server-side when cookies alone 401.

## Procedure

1. Get a DevTools Network export as `fetch("url", {"headers": {...}, "body": ..., "method": ...})` blocks.
2. Parse the blocks to enumerate the real endpoints plus the required headers: accept, accept-language, client fingerprint headers (e.g. device-id), priority, referer, user-agent, and content-type for POSTs.
3. Confirm the cookie export values are full-length on disk before asking for a re-export — chat previews often look truncated when the file is complete.
4. Store `{cookie, deviceId, accessToken, msisdn}` server-side, gitignored, auth file chmod 600.
5. Replay the header set exactly with one direct upstream call before wiring the proxy; for multi-call pages fetch the sub-endpoints in parallel and merge them into one cache payload with a per-call status each.

## Pitfalls

- Treat a missing client fingerprint header as the first suspect on a cookie-valid 401 — its absence rejects even perfect cookies.
