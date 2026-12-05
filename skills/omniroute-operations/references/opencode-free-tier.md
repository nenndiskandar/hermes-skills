# OpenCode free tier (`oc/*`) — protocol, quota, and diagnosis

Use when 9router's `opencode` connection starts answering 502/429/403, or the user asks
"kenapa opencode" / "perbaiki provider opencode". Everything here is upstream behaviour;
decide which of the three buckets you are in BEFORE editing code or touching proxies.

## 1. Classify the upstream answer first

| response | meaning | fix |
|---|---|---|
| `502 fetch failed … ENOTFOUND: opencode.ai` | upstream DNS blip at that moment | nothing durable — re-probe; do NOT disable the connection on one 502 |
| `502 … ECONNRESET: Client network socket disconnected before secure TLS connection` | TLS/network blip | same as above, re-probe |
| `429 FreeUsageLimitError` "Free usage limit reached … subscribe to OpenCode Go" | free bucket exhausted | see §4 |
| `403 FreeTierError` "can only be used from within OpenCode" | client fingerprint/protocol wrong | §2, §3 |
| `400 Model does not support this protocol` | that id is not a chat id | skip model |

A slow drip of `oc/<model>` 502s in `journalctl -u 9router-mibp` is usually a *combat* of the
free tier's upstream deprecating an old client version — read the body before acting. A gateway
that is 502-ing on one provider alone is still healthy: check `GET :20127/api/health` (fast,
~3ms) before restarting anything.

## 2. Endpoint layout (v2)

The live catalog is `GET https://opencode.ai/inference/v1/models` (works unauthenticated) and carries a
per-model `api` block, e.g.

```json
"api": {"chat-completions": {"base_url": "https://opencode.ai/inference/openai/v1",
                          "compatibility": {"reasoning_field": "reasoning_content"}}}
```

So in `open-sse/executors/opencode.js`:

- chat models (and `-free` ids) → `/inference/openai/v1/chat/completions`
- `muse-spark-*` (Responses API) → `/inference/v1/responses`
- Anthropic-shaped ids (`union-alpha`, `claude-*` paid) → `/inference/anthropic/v1/messages?beta=true`
- legacy `/zen/v1/*` paths now return `403 FreeTierError` for free models — never use them

`buildUrl()` prefers the per-model `base_url` from the feed and falls back to the lane above when
the model came from the static registry catalog (static entries carry no `api` block).

## 3. Fingerprint headers that a live probe needs

Any reference client (9router's `OPENCODE_UA`, a gateway rewrite, a curl matrix) must send:

```
User-Agent: opencode/latest/2.2.3/cli      # v2 shape: opencode/<channel>/<semver>/<client>; major must be >= 2
x-opencode-client: cli
Authorization: Bearer public                # free tier is keyless, the token is the literal word
x-opencode-session:      ses_...            # all four carry the SAME canonical session id
x-opencode-session-id:   ses_...
x-session-affinity:      ses_...
X-Session-Id:            ses_...
x-opencode-project:      global
```

- `x-opencode-request` is a v1 header and now earns a 403 — drop it; v2 uses `traceparent`/`b3`.
- `ses_` id shape: 12 hex of `~(ms*0x1000+counter)` over the low 48 bits, counter must stay small
  (0–16), then 14 base62 chars. Mint one per conversation, not per request — a fresh id per call
  burns the quota as `429 FreeUsageLimitError`.
- UA below major 2 is rejected by the upstream with `403 FreeTierError`; bump the version instead
  of chasing headers. The registry's static model list and the live feed drift (`/inference/v1/models`
  currently exposes ~80 ids, most paid; only the `-free` ones plus `big-pickle` are free).
  - The canonical client fingerprint lives in the `dsh-our-free-model` repo (github.com/Ebony-Vinyl/dsh-our-free-model):
  `src/o2a/version.js` holds `V2_CLIENT_VERSION` + `CLIENT_UA`, `src/o2a/headers.js` the full header
  set. When probes start failing, re-clone that repo and copy the CURRENT version string instead of
  guessing — the upstream fingerprints on it, and an outdated UA earns 403 FreeTierError.
- The OpenCode free bucket is consumed by the HOST's egress IP, not by the OmniRoute
  connection — a direct probe from the host (`curl` with `Bearer public` + the v2
  headers) tells you whether the bucket is empty before any wiring work. If the bare
  probe answers `429 FreeUsageLimitError`, adding the provider to OmniRoute is
  pointless until the bucket resets (~07:00 WIB); pick a different free upstream
  (e.g. Kilo, see `references/kilo-provider.md`) for that session.
- **The bucket is shared across every Instabox VM too** — all VMs egress from
  different IPs but hit the same exhausted free heap (`FreeUsageLimitError` from
  mainhost and each VM alike), so IP rotation between VMs does NOT reset it; only
  the daily reset (or a paid OpenCode Go account) does. Treat "all VMs 429 at
  once" as bucket exhaustion, not per-VM failure. The dsh-our-free-model standalone
  gateway adds a ~30 min local lane cooldown on top of the upstream 429.

## 4. `429 FreeUsageLimitError` = IP bucket, not account

The free heap is **per egress IP / per key, daily, and shared across every `*-free` model** —
switching model does not reset it. Upstream sends `Retry-After` pointing at UTC 00:00 (observed
~74 000 s, i.e. up to 24 h). Implications:

- Do **not** disable/reactivate the `opencode` connection to "fix" a 429, and do not auto-hide the
  models — they are not dead, the bucket is empty.
- Do **not** store a long local cooldown. A gateway that caches `Retry-After` in memory (magpie-class
  bug) keeps refusing even after the egress IP changes; `parseError` should surface
  `retryAfterSeconds` and mark `poolScoped: {reason: "ip-limit"}` so a pool rotation can retry.
- Convert the wait to local time before reporting: `Retry-After` is seconds; reset ≈ next UTC
  midnight = 07:00 WIB.
- The only durable fixes are (a) wait for the reset, (b) move egress via
  `connectionProxyEnabled` / `connectionProxyUrl` on the 9router `providerConnections` row (never a
  loopback-baseUrl connection). Confirm the size of the limit first — a shared-IP bucket is also
  consumed by anything else on this host hitting `opencode.ai`.

## 5. Verification shape

```bash
K=$(python3 -c "import sqlite3;c=sqlite3.connect('/root/.9router/db/data.sqlite');print(c.execute('SELECT key FROM apiKeys WHERE isActive=1 LIMIT 1').fetchone()[0])")
curl -s -m 45 -X POST http://127.0.0.1:20127/v1/chat/completions \
  -H "Authorization: Bearer $K" -H 'Content-Type: application/json' \
  -d '{"model":"oc/big-pickle","messages":[{"role":"user","content":"Say OK"}],"max_tokens":200}'
```

Report the body, not the HTTP status: a 502 body names the real cause (`ENOTFOUND`, `ECONNRESET`)
and a 429 body says which bucket. Also read `Retry-After` with `curl -D -` — it is the only
reliable reset signal the upstream gives.

## 6. Patch-and-build loop for the 9router fork

Editing `open-sse/executors/*` is not enough — bundle first, then restart, then poll:

```bash
cd /root/9router-mibp-version
export PATH=/root/.nvm/versions/node/v22.23.3/bin:$PATH
node --check open-sse/executors/opencode.js      # cheap syntax gate before the build
npm run build                                    # postbuild copies to .next/standalone
systemctl restart 9router-mibp
for i in $(seq 1 40); do c=$(curl -s -o /dev/null -w '%{http_code}' --max-time 3 http://127.0.0.1:20127/api/health); [ "$c" = 200 ] && break; sleep 2; done
```

Then prove the model list is still sane (`/v1/models` must show the `oc/*` ids; if it collapses to
~1900 ids, the static-catalog fallback kicked in — reactivate a real `providerConnections` row).
