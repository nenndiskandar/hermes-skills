# Muse AI (muse.ai / Hatch) via Local Proxy

## Identity — do not confuse the three Meta products

| Product | What it is | Route into OmniRoute |
|---|---|---|
| meta.ai (Muse Spark) | web chat, `ecto_1_sess`/`hatch_` cookies + `ecto1:` WS token | built-in `muse-spark-web` provider |
| Muse Code / API | Meta developer API, `muse login` device flow | built-in `muse-code` provider |
| **muse.ai (Hatch)** | personal AI app on `muse.ai`, chat over encrypted Noise WS `wss://hatch.metaaivm.com/v1/noise`, cookies are the `hatch_` family on domain `muse.ai` | **no built-in provider — third-party proxy** |

A user pasting cookies with `hatch_sess`/`hatch_native_auth_device` (no `ecto_1_sess`) is handing you muse.ai cookies, not meta.ai ones. Check which product the cookies belong to before configuring anything.

## Third-party proxy: `muse-ai-api`

Source: `github.com/manishkumar1601/muse-ai-api` (Node/tsx, deps include cycletls, protobufjs, noble). It bootstraps per session against the Hatch VM: lease-vm → falls back to scraping gateway URL + vm id from `GET https://muse.ai/` SSR HTML → `/api/hatch/vm/wake` → `/api/hatch/token` + `/api/hatch/noise-notary-token` → Noise_XX_25519_AESGCM_SHA256 WebSocket → exposes OpenAI `/v1/chat/completions` + `/v1/models`.

Deployed on this host: `/opt/muse-ai-api`, systemd `muse-ai-api.service`, port 8787, model id `muse-spark`. Registered in OmniRoute as node "Muse AI" (prefix `muse`, base `http://127.0.0.1:8787/v1`) → addressable as `muse/muse-spark`. Combo `auto-muse` = `muse/muse-spark` first, `omop/glm-5.3-flashh` fallback (the Hatch VM sleeps; expect sporadic `WebSocket connect failed: 502` / empty-content 502 for 10-30s on wake — keep the fallback seat instead of debugging every blip).

## Credentials

Playwright storage state at repo root, `storage_state.json`: `{"cookies":[{"name","value","domain":"muse.ai"},...],"origins":[]}`. Must include `hatch_sess`; the loader silently drops any cookie whose domain is not exactly `muse.ai`. Building it from a pasted cookie header: split on `;`, each part into name/value, domain `muse.ai` for every entry.

`hatch_sess` is a sliding session — Meta re-issues it in `set-cookie` on every successful call, so it self-renews while the proxy is used regularly. Re-paste only after an account logout or auth failures that survive a proxy restart.

## Required source patches (re-apply after `git pull`)

1. **`src/hatch/tls.ts` — SHARED_HEADERS must carry a full browser fingerprint.** Add `Sec-Fetch-Site: same-origin`, `Sec-Fetch-Mode: cors`, `Sec-Fetch-Dest: empty`, plus `sec-ch-ua`, `sec-ch-ua-mobile: ?0`, `sec-ch-ua-platform`, `Accept`, `Accept-Language`. Without these EVERY `POST /api/hatch/*` returns `{"error":"Forbidden"}` 403 while plain GETs succeed — it is a browser-headers gate, not bad cookies. Both the repo default UA (Chrome/154 Windows) and the pasted cookies' real UA must agree; changing User-Agent alone does not fix the 403.
2. **`src/bootstrap/scrape-vm.ts`** — widen the regex to accept the URL-escaped SSR form (`gatewayUrl\":\"wss://<uuid>.metaaivm.com/`) as well as the literal form, else bootstrap dies with `could not resolve vm_id — lease failed and HTML has no activeGatewayUrl` even though the HTML contains the value.
3. **`src/hatch/client.ts`** — WebSocket fallback to the `ws` package (`npm install ws`): `globalThis.WebSocket` is not reliably constructible under tsx and throws `NodeWebSocket is not a constructor` right after a successful bootstrap.

## Verification chain (in order)

1. `curl -s http://127.0.0.1:8787/v1/models` → `muse-spark` listed.
2. `curl -s -X POST http://127.0.0.1:8787/v1/chat/completions -d '{"model":"muse-spark","messages":[...],"max_tokens":40}'` → 200 with content (~13s first call; VM wake adds latency).
3. Only then test through OmniRoute: `POST :20128/v1/chat/completions` with `muse/muse-spark`.

Bootstrap failure modes and their meaning: `lease failed and HTML has no activeGatewayUrl` = scrape regex (patch 2); `vm/wake → 403` = missing Sec-Fetch headers (patch 1); `NodeWebSocket is not a constructor` = patch 3; `401/Forbidden on WS upgrade` = stale token → rerun bootstrap; repeated 502 on connect = Hatch VM asleep, retry.

For failures inside OmniRoute, read `call_logs` (`error_summary`), not journalctl — the proxy's own failure text only lands in the call log.

## Dead ends (do not repeat)

- **`valxyzptr/muse-bridge`** is a generic agent message-queue for 9Router — nothing to do with Meta AI despite the name. Read a repo's README/dependencies before installing it as a provider.
- Pasting `ecto1:` tokens or meta.ai cookies into any muse.ai path — wrong product.
- Rotating User-Agent strings against the 403 — the gate is the Sec-Fetch/sec-ch-ua family.
