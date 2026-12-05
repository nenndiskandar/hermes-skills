---
name: omniroute-cookie-tips
description: Use when managing web cookie providers in OmniRoute.
version: 1.2.0
author: Hermes Agent + USER
---
# OmniRoute Cookie Providers Tips

## Updating a connection's cookie (the one route that works)

`PUT/PATCH /api/providers/<providerId>/connections/<id>` does not exist (`Unknown API route`), and `PATCH` on the PROVIDER id (`/api/providers/muse-spark-web`) answers `No valid fields to update` — the path segment must be the **connection UUID** (the `id` field from `GET /api/providers`, a 4ee07db3-… style uuid), not the provider id. Don't tour other path shapes first; go straight to:

```
PATCH /api/providers/<connId>  {"apiKey": "<full cookie header>"}
```

Then `POST /api/providers/<connId>/test` and one real completion to verify. `GET /api/providers` shows the stored value display-masked (`name=t7_****Qkg;`) — that masked prefix is how you confirm the new cookie actually landed.

### DB-direct fallback (when no API route fits)

`provider_connections.api_key` can be written straight in SQLite if you replicate OmniRoute's field encryption — verified working (the gateway decrypted a hand-encrypted value and the executor's error text changed accordingly):

- Scheme: AES-256-GCM, key = `scrypt(STORAGE_ENCRYPTION_KEY, "omniroute-field-encryption-v1", 32)`, random 16-byte IV. Ciphertext format: `enc:v1:<iv-hex>:<ciphertext-hex>:<authtag-hex>`. The key lives in `PATH-TO-OMNIROUTE-ENV`.
- `providerSpecificData` is a PLAINTEXT JSON column — non-secret fields (and the muse WS token) go in unencrypted.
- After a direct DB write: `systemctl restart omniroute` (connection cache), then verify with one completion. Write the key/cookie to a scratch file, encrypt via a one-shot `node -e` using the host's `crypto`, update, and DELETE the scratch files immediately — never print or log the plaintext.

## Muse Spark Web (Meta AI, provider id `muse-spark-web`)

Needs TWO credentials: a session cookie AND a WS auth token:
- Session cookie: Meta renamed it from `ecto_1_sess` to `hatch_sess` (the whole `hatch_` family: `hatch_sess`, `hatch_native_auth_device`, `__Host-hatch_one_tap`, `hatch_vml`). OmniRoute ≤3.8.52 still hardcodes the old name.
- WS token: `ecto1:...` from meta.ai DevTools → Network → WS → the "clippy" request's `authorization` query param (URL-encoded `ecto1%3A` — unquote it).

**Executor source patch (when the cookie name changes upstream):** the cookie name is a literal constant in `dist/.build/next/server/chunks/open-sse_executors_*.js` (`let E="ecto_1_sess"`) plus regex literals `/ecto_1_sess=([^;]+)/`. Find the chunk with `grep -rl 'MuseSparkWeb.*fetchFreshAccessToken'`, back it up, replace the name globally, `systemctl restart omniroute`. Verify by firing one completion — the error text switches to the new cookie name, proving the patched chunk loaded. Backup went to `/root/omniroute-patch-backup/`; the patch is LOST on every `npm update omniroute` — re-apply after updates or the provider breaks again with the stale-name error.

**WS token selection (from executor source):** `providerSpecificData.authorization` wins if set; otherwise the executor regex-matches `ecto1:...` inside the apiKey string. So the token can ride in the same credential field as the cookie — no DB surgery needed.

**Auto-refresh needs a browser.** When no valid `ecto1:` token exists the executor launches Playwright to scrape a fresh one; without a browser installed (`~/.cache/ms-playwright` empty) that fails with `browserType.launch: Executable doesn't exist`. Fix paths: user pastes the `ecto1:` token into `providerSpecificData.authorization`, or install Chromium (~170 MB — metered quota, ask first).

### Diagnosing a muse-spark-web that hangs instead of erroring

- **journalctl shows nothing for executor internals — read `call_logs` instead**: `SELECT error_type, error_summary FROM call_logs WHERE provider='muse-spark-web' ORDER BY timestamp DESC` carries the executor's own failure text (`Meta AI WS timed out (readyState=1)`), which the journal never surfaces. Also: streaming requests answer with endless `chatcmpl-keepalive` chunks until the 30s internal WS timeout fires — keepalives are not progress.
- **Isolate credential validity with a raw WS handshake probe (1s, no OmniRoute involved):** TLS-connect to `gateway.meta.ai:443`, send a WebSocket upgrade for `/ws/clippy?<URLSearchParams: x-dgw-appid=1522763855472543, x-dgw-appversion=1.0.0, x-dgw-authtype=15:0, x-dgw-version=5, x-dgw-uuid=0, x-dgw-tier=prod, Authorization=<ecto1: token>, x-dgw-app-origin=meta.ai, x-dgw-app-clippy-request-id=<uuid>, x-dgw-app-clippy-async=true>` with `Origin: https://meta.ai` + the session cookie. `HTTP/1.1 101 Switching Protocols` = cookie AND token valid; the problem is then in the executor's frame/session handling or token freshness, not the credentials.
- `readyState=1` in the timeout error means the socket OPENED and the prompt frame was sent but Meta never replied — a token that handshakes 101 yet times out in the executor points at token freshness (Meta rotates `ecto1:` per session activity); re-grab the newest token from the latest clippy request before deeper debugging. If fresh tokens still time out, suspect IP-flagging of the server egress — the remaining fix is installing Chromium so the token comes from a browser context, not pasting.

## Other providers

- **DeepSeek Web**: uses `userToken` from `chat.deepseek.com` Local Storage. Expires fast (~1 hour) — refresh frequently or automate login; a stale token fails with 401/`SESSION_EXPIRED`.
- **UC Web**: requires `__client`, `uid`, and `sessionId` from Clerk tokens. Check `exp` on token expiration. Install procedure (DB write, not PATCH) in `omniroute-operations` skill → `references/uc-provider.md`.