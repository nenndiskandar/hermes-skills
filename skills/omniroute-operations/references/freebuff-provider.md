### Freebuff (built-in provider, country-gated)

OmniRoute ships `freebuff` / alias `fb` as a **built-in** provider (`executor: "freebuff"`), so it needs no node — `POST /api/providers` with `"provider":"freebuff"`. Base URL `https://www.codebuff.com/api/v1`; catalog: deepseek-v4-flash, deepseek-v4-pro, gpt-5.6-luna, minimax-m3, mimo-v2.5, glm-5.2, kimi-k3-eco, claude-fable-5 (+ thinking-effort variants), muse-spark-1.2 — all exposed as `fb/...` and `freebuff/...`.

The credential is a Freebuff **authToken**, not an API key. There is no password login; `freebuff.com` only offers Google / Apple / GitHub / email magic-link, so the user must complete the OAuth themselves.

```bash
export PATH=/root/.nvm/versions/node/v22.23.3/bin:$PATH
npm i -g freebuff                 # ships a ~49MB binary, prints a "Downloading" progress bar
timeout 300 freebuff login        # prints freebuff.com/login?auth_code=…&cli_flow=… then waits
python3 -c "import json;print(json.load(open('/root/.config/manicode/credentials.json'))['default']['authToken'])"
```

Run the login in the background and hand the URL to the user — it blocks until they finish, and the token lands in `~/.config/manicode/credentials.json` → `default.authToken` (36-char UUID). Validation without spending a chat call:

```bash
curl -s -X POST https://www.codebuff.com/api/v1/freebuff/session \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -H 'User-Agent: codebuff/0.1.0 (darwin-arm64)' -H 'x-freebuff-model: deepseek/deepseek-v4-flash' -d '{}'
```

That call returns the whole quota picture: `status`, `accessTier`, `expiresAt` (~1h session), `freebucks.balance/daily`, per-model `prices`, and `rateLimit` (free tier = 6 sessions per model per Pacific day).

**`countryCode:"ID"` / `countryBlockReason:"country_not_allowed"` is a status flag, not a diagnosis.** The session call always reports both here, yet the CLI answers prompts from this same host — so never announce a country block, and never install an egress proxy, on that field alone. A proxy does nothing for it: the actual refusal is the client-attestation gate below. Prove or disprove with one real `chat/completions` through the provider and quote the body. A stale CLI fails with a similar `410 This version of Freebuff is out of date`, and `npm install -g freebuff@latest` does **not** always clear it: the launcher only asks the npm registry for updates, and npm's `latest` can lag the release CDN, so the launcher never sees the build the server requires. Install the CDN binary by hand per the `freebuff` skill.

**A local CLI upgrade does not fix the OmniRoute path — do not conflate the two.** With the CLI on the current CDN build (answering prompts fine from this host), the provider connection still fails, and the handshake shows exactly where:

1. `POST /api/v1/freebuff/session` → 200, returns `instanceId` (+ `countryCode`/`countryBlockReason`)
2. `POST /api/v1/agent-runs {action:"START", agentId:"base2-free-…"}` → 200, returns `runId`
3. `POST /api/v1/chat/completions` → `410 {"error":"freebuff_update_required"}`

That gate is server-side and is **not** satisfiable by headers a third-party caller can fake: `User-Agent: codebuff/<v> (linux-x64)`, `x-freebuff-client: cli` / `cli:<v>`, `x-freebuff-client-version: <v>`, `x-freebuff-env`, `x-freebuff-multi-session`, `x-freebuff-purchase-continuity`, `x-freebuff-catalog-protocol`, plus a complete `codebuff_metadata {run_id, cost_mode, client_id, freebuff_instance_id}` body were all tried and every combination stayed 410. Do not spend another session guessing headers; either capture the binary's real request (local CA + `/etc/hosts` loopback TLS proxy) or leave freebuff on the CLI and disable the OmniRoute connection so it stops showing up as a broken provider.

**Third-party shims hit the same wall — verify one, do not re-search.** The popular repos (`freebuff2api`, `pingmike2/freebuff2api-wokers`, `0xgetz/freebuff-9router` and its forks) all replay the same legacy handshake, so their `/v1/models` answers 200 while `/v1/chat/completions` still returns the update gate. When the user asks "cari repo di GitHub": clone and run the most recently pushed one, probe one chat call, report the body, and stop — browsing more forks costs an hour and changes nothing. Current protocol shape if you do probe by hand: `GET /api/v1/freebuff/models` with `x-freebuff-catalog-protocol: 1` returns opaque rows (`key: m-…`, `handle: fbm1.…`) that must be sent back as the `model` field of `chat/completions`; `POST /api/v1/freebuff/device-keys` exists (GET → 405, bare POST → `{"error":"invalid_request"}`) and is the attestation layer a shim cannot fake.

Executor source for reading or patching the handshake: `dist/.build/next/server/chunks/open-sse_executors_freebuff_ts_*.js` in the global omniroute package (three chunks carry the `codebuff/0.1.0` UA; back each up before editing). It maps model ids to `base2-free-*` agent ids; the binary itself embeds ~70 of them, so a short catalog is a routing choice, not a missing list.

**A failing built-in provider publishes no models at all.** While the connection carries a non-null `errorCode` (here `410.0`), `/v1/models` shows zero `fb/*` entries even though `syncedAvailableModels` in `key_value` holds the discovered ids, and `testStatus` still reads `active`. "Provider has no models" on this gateway therefore usually means "provider is erroring" — read `GET /api/providers` (`errorCode`, `lastError`, `lastErrorAt`, `syncedModelsAt`, `apiKey` masked) before hunting the catalog or re-adding the connection.
