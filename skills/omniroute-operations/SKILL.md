---
name: omniroute-operations
description: "Use when diagnosing OmniRoute or Hermes model routing."
version: 1.5.0
author: Hermes Agent + USER
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [omniroute, hermes, routing, gateway]
---

## OmniRoute Operations

## When to Use

Any task touching OmniRoute (`:20128`), Hermes model routing, or Telegram `/model` picker contents: missing models, key scope issues, combo CRUD, or gateway restarts. OmniRoute (`:20128`) is the sole gateway on this host (9router-mibp was decommissioned on 2026-10-31).

## Combo CRUD, Model Sync & Fallback Design

Combos are managed over the REST API on `:20128` (no CLI). Endpoints, body shape,
`providerId` resolution and `sync-models` semantics: `references/combo-crud-api.md`.
How to order a fallback chain (VM fan-out, smartest-first ranking) and how to triage
403-credits vs 429-cooldown vs 400-unknown-model before a model enters a combo:
`references/fallback-combo-design.md`.
How to tell the internal `OMNIROUTE_API_KEY` apart from dashboard `sk-` keys, and
decrypt a key out of `api_keys`: `references/api-keys-and-auth.md`.
Bint9 AI relay (`combo-bint9`, 200K ctx, kept in its own `bint9` combo — never in `anti-error`):
`references/bint9-provider.md`.
Kilo AI keyless free gateway (`kilo/*`, `:free` models incl. nemotron-3.5 / kilo-auto/free):
`references/kilo-provider.md` (and the free-lane upstream map:
`references/free-lane-upstreams.md`).
Which providers the installed catalog tags as free (`hasFree` vs
`FREE_APIKEY_PROVIDER_IDS`), how to enumerate them with one script, and the
probe order that separates "key authenticates" from "key has quota":
`references/free-provider-catalog.md`.
Per-model hiding (`modelCompatOverrides` in `key_value`), `/v1/models` vs `/api/models`,
and safe probe habits (a reasoning model returns empty `content` when `max_tokens` is
small — probe with >=300 or you will call a healthy model dead):
`references/model-visibility-and-probes.md`.
VM status check + dynamic `anti-error` reorder (ON/COOLDOWN from SQLite, silent when unchanged):
`references/vm-status-reorder.md`.
Model catalog audit — live upstream `/models` vs what is actually registered per
connection, per-vendor counting, why sibling VMs differ:
`references/model-catalog-audit.md`.

## Failure taxonomy: 403 ≠ 429 ≠ 530 ≠ 404

The user distinguishes "kena limit" from "butuh akun premium" and will correct you if you
blur them. Name the class explicitly, one code per cause:

| Code | Meaning | Action |
|---|---|---|
| `403 needs premium credits` / `model_requires_credits` | Account lacks paid credits for that SKU — the connection is fine | Hide or exclude from combos |
| `429` / `model_cooldown` / `rate_limited_until` | Quota or bucket exhausted for now | Wait out the window, rotate key/IP |
| `530 upstream error` | Model IS registered; the provider's own server is down | Retry later, drop from the combo body meanwhile |
| `502 Bad Gateway` | Upstream account/relay dead | Same as 530 for reporting purposes |
| `404 Model not found` | Wrong id — usually the wrong prefix, not a dead model | Re-probe with the connection's real prefix |
| `401 No active credentials` | Connection disabled / key off, not a model fault | Fix the connection, not the model |
| `402 model_not_in_plan` | Key is valid but the account has no Pass/plan covering that SKU (Token Harbor) | Use a model the plan covers, or top up |
| `403 free_models_disabled` | The account has the free lane switched off upstream — not a quota or key fault | Do not retry; the `:free` ids are unavailable for this key |

`404` is the trap: `bansos/<model>` and `bansos-iskana/<model>` are **different catalogs**.
The bare local-bridge prefix serves a small subset; the per-VM prefixes serve the full list.
A 404 means "this prefix does not register that id", so before calling a model dead,
re-probe it under every sibling prefix of that family.

A **family-wide `gagal` verdict** (every `bansos-*`/`freepi-*` combo failing the sweep at
once) is almost never N dead models — verify before reporting: (1) read
`provider_connections` (`is_active`, `test_status`, `rate_limited_until`) — healthy rows
mean the fault is transient, not the keys; (2) probe one member directly and honor the
`retry_after` in the 530 body (`reset after Ns`) — tunnel 530s to the VM domains clear
themselves within a minute, so retest after the window before calling the upstream dead;
(3) SSH via the jump host to confirm the VM and its local cloudflared are alive, which
distinguishes a dead VM from a tunnel flake. Also distinguish `000` with empty DNS
(hostname not routed through the tunnel at all — a DNS/ingress gap) from `530`
(origin momentarily unreachable) — they have different fixes.

### Combo auto/* latency is chain-walk time, not model time

A `auto/*` combo request that answers in 20-60 s is NOT a slow model — the router is
burning through failed fallback candidates (499 timeouts, 429s) before one answers.
Explicit-prefix models (`agy/...`, `bansos/...`) answer in 1-6 s for the same prompt.
When the user reports "lama banget" on a combo, name the mechanism, offer the explicit
model as the fast path, and offer to rework the combo's candidate pool rather than
diagnosing the serving model.

### `auto/*` combos — anatomy, pinning, and what the seat tells you

Source of truth for the `auto/*` family (shared 9-provider pool, duplicate variant
map, family pinning = pool limiter not quality filter, measured seat/latency per
combo, and how to resolve which model actually served a call):
`references/auto-combos.md`.

## Turning off auto-sync per connection

`autoSync` / `autoFetchModels` live in `providerSpecificData`, so a targeted PATCH works
(no SQL needed, no restart):

```python
PATCH /api/providers/<conn-id>
{"providerSpecificData": {"autoSync": false, "autoFetchModels": false}}
```

A missing key (`None`) is NOT "off" — treat `None` as on and patch it too, then verify
by re-reading `GET /api/providers` and counting `autoSync is True` = 0. Do this before any
"hide the unusable models" request: autosync will re-add whatever you hide.

Also requestable per connection: `GET /api/providers/<id>/models?chatOnly=true&refresh=false`
returns `{models:[{id,name}], degraded, cause}` — the fastest way to enumerate one node's
catalog without touching `/v1/models`.

## Never state availability you did not probe

`/v1/models` is a registry, not a health report. Two opposite mistakes both earn a
correction: calling listed-only models "bisa dipake", or swinging to "cuma 2 yang jalan"
after a few 401/403s. Report in three labelled buckets — **teruji jalan (200)**, **teruji
gagal (+kode)**, **terdaftar tapi belum dites** — and never let the third bucket read as
usable or as dead.

Counts must come from code, not from memory: derive per-family totals with a Counter over
`/v1/models` and paste the computed numbers. Hand-retyping a list from an earlier tool
output drops rows (a 24-connection fleet reported as 18) and burns the user's trust in
every number that follows.

## Verification Pitfalls

- HTTP 200 with empty `content` is not a routing failure: reasoning models spend the
  `max_tokens` budget on `reasoning_tokens` first (check
  `usage.completion_tokens_details.reasoning_tokens`). Retest with `max_tokens` ≥ 200 before
  blaming the combo — a 16-token cap yields `content: ''` and `finish_reason: stop`.
- Report a provider as "missing model X" only after diffing its upstream `/models`;
  a short registry list is usually a partial sync, and catalogs can genuinely differ
  between deployments of the same gateway (see `references/model-catalog-audit.md`).
- When asked for counts per vendor, always say whether the number is entries (per
  `provider/model`) or unique names, and that `auto/<family>` is one alias, not a set.
"Model aktif apa" verification via `call_logs`, context-length label vs discovery vs combo-min,
and the cooldown/resilience endpoints (`/api/resilience/cooldowns`, `/api/resilience/model-cooldowns`):
`references/model-status-and-context.md`.

- `PUT /api/combos/<id>` is a **full replacement** — dump the current combo to
  `/root/.hermes/state/<combo>-backup.json` before overwriting.
- A **new provider gets its own combo**, appended entry by entry from the models
  that answer. Do not bolt it onto `anti-error`: the user's guard combo is a
  curated 1M chain and one 200K newcomer silently caps its advertised context.
  Ask which combo a new provider belongs to before wiring it anywhere.
- **`/api/models` and `/api/provider-models` are dashboard-shaped, not source of
  truth.** `/api/models` lists native providers only (agy, gemini, typhoon,
  sealion) — openai-compatible/VM-node models never appear there, so a provider
  that looks missing from that view can still be live. Verify against
  `GET /v1/models` (every id as `<prefix>/<model>`) plus `GET /api/combos`. When
  the user says a model "tidak terlihat di dashboard", answer from `/v1/models`
  and name the entry, rather than hunting the dashboard payload.
- **Provider health sweep = account-level, not just model-level.** For a per-account
  health report (e.g. "cek provider agy"), query `provider_connections` for
  `is_active`/`test_status`/`backoff_level`/`rate_limited_until`/token `expires_at`
  per account, and aggregate `call_logs` per `account` over the window (calls, ok,
  fail, avg duration). The failure mix matters: 503 "No capacity available for
  model X" is upstream Google capacity shared across all accounts (rotate-and-retry,
  not an account fault), while repeated HTTP 401 on one account is that account's
  token. Report per-account rows, then classify the errors.
- **`/v1beta` is a second, Gemini-native API surface.** OmniRoute serves
  `GET /v1beta/models` (auth via `x-goog-api-key` header, not Bearer) and
  `POST /v1beta/models/<id>:generateContent` / `:streamGenerateContent?alt=sse`.
  Its model list is also a registry: ids can be listed yet 400 upstream
  ("not available in the active live catalog") — probe before promising.
  This surface is what the agy CLI speaks (see the `agy-omniroute-setup` skill).
- Probe candidates sequentially before adding them; a parallel sweep through the
  gateway returns empty `choices` that look like dead models.
- Answer combo questions from live `GET /api/combos` + `/v1/models`, and state plain
  numbers (entry count, which model actually served the test call). Do not describe
  metadata ordering as a benchmark result unless an eval actually ran.
- When asked why `/v1/models` is so large (hundreds of ids), group ids by the
  segment before `/` and explain: the bansos/freepi fleets are the SAME catalogs
  replicated per VM (one provider connection per VM), so `glm-5.3-flash` legitimately
  appears once per prefix; add Gemini/auto variants and custom combos. The count
  is entries, not unique models — this repetition is what makes VM fan-out work.
- A combo's advertised `context_length` is the **min** over its members, so a single
  low-ctx model silently caps the whole combo — keep large-context combos
  homogeneous and verify from `/v1/models` after every rebuild.

## Answer fast: batch probes, cap round-trips

The user interrupts with "lama banget", "jangan lama", "Omg" the moment a task turns into a long chain of single-purpose tool calls. Rules for every OmniRoute task here:

- **One call, many probes.** Loop the candidate list inside a single `terminal`/`execute_code` call and print a compact table; do not issue one tool call per model, per key, or per endpoint.
- **Cap the exploration.** Two or three probe rounds maximum. If the answer is not clear after that, report what you have plus the one open question — do not keep digging silently.
- **Lead with the verdict.** First line = the answer ("hidup", "kuota habis", "200 semua"), then the table. No narration of the steps taken.
- **When asked for a list, output the FULL table of every entry** — a summarized/abbreviated rendition earns a correction ("kirim list nya"); put the count line before the table, never instead of it.
- **Never re-run a probe you already have output for.** Re-reading the same `/v1/models` or the same SQLite row to "confirm" is what makes these tasks feel endless.
- **Registration is: probe → insert both rows → restart → ONE prefix call.** Do not restart twice, do not re-read the row you just wrote, and do not re-list `/v1/models` to "confirm" the node exists — the prefix call is the confirmation. A task that ends in "cek lagi" loops are the failure mode the user calls out.

## Adding a keyless / OpenAI-compatible upstream by hand (SQL fallback)

`omniroute nodes add` answers `400` for every `--provider` value tried, and `PATCH /api/provider-nodes/<id>` is 405 — when the API path fails, insert the rows directly and restart. Three things decide whether it works:

1. **Node id shape** — `provider_nodes.id` must be `openai-compatible-chat-<suffix>` and `provider_connections.provider` must copy that id **verbatim**; `type` on the node stays `openai-compatible`, `auth_type` on the connection is `apikey`.
2. **Key column** — `provider_connections.access_token` accepts `enc:v1:<plaintext-key>`; the `enc:v1:` prefix with the raw key after it authenticates fine, no scrypt step needed. For apikey connections the key belongs in `api_key` (NOT `access_token`), and the clean path is real encryption, verified end-to-end (provider answered 200 through the gateway): derive `key = hashlib.scrypt(secret, salt=b'omniroute-field-encryption-v1', dklen=32, n=16384, r=8, p=1)` with `secret` = `STORAGE_ENCRYPTION_KEY` from `PATH-TO-OMNIROUTE-ENV` (split on first `=`, strip quotes — Python's `hashlib.scrypt` requires explicit n/r/p, unlike Node's `scryptSync`), then emit `enc:v1:<iv_hex>:<ct_hex>:<tag_hex>` via `cryptography.hazmat.primitives.ciphers.aead.AESGCM` (aes-256-gcm, 16-byte random iv; the tag is the LAST 16 bytes of the ciphertext output, not a separate `getAuthTag` step).
3. **Stale failure state blocks the row** — a connection left at `test_status='error'` with `last_error='Invalid API key'` is skipped forever. Reset `test_status='active'`, `last_error=''`, `backoff_level=0`, `rate_limited_until=NULL` in the same UPDATE, then `systemctl restart omniroute`.

Verify with the **node prefix**, never the bare id: `POST /v1/chat/completions {"model":"<prefix>/<model>"}`. A bare id answers `404 Model not found` even when the node is healthy, and a 20 s hang followed by `403 <!DOCTYPE html>` is a WAF/Cloudflare block on the upstream (honor the `retry_after` in the body), not a bad key.

**A sync can leave a keyless sibling row that poisons the verdict.** After adding a node, `provider_connections` may hold TWO rows for it: the one you inserted with the key, plus an auto-created one with an empty `access_token` (name often just `Free`). The empty row fails auth forever and drags the family's health down, so "invalid bro" reports are usually that row, not your key. Before diagnosing a 401/403 on a fresh node, list the rows (`SELECT id, name, length(access_token), is_active, test_status FROM provider_connections WHERE provider='<node-id>'`) and delete or fill the empty one; then re-probe the prefix.

**Audit keys per connection without the dashboard:** `GET /api/providers/<conn-id>` returns the masked `apiKey` but the full `providerSpecificData` (including `extraApiKeys`) — read that for rotation state, and read SQLite for the rows the API summarises away.

Keyless upstreams worth reusing: Pollinations — node base_url `https://text.pollinations.ai/v1` (the `/openai` suffix 404s), model `openai-fast`, no Authorization header needed.

Apinex (`apinex`, `https://api.apinex.bond/v1`, key `sk-apx…`): the `free/*` lane answers 200 in 2-4 s (`free/glm-5.3-flash`, `free/deepseek-v4.1-flash`, `free/glm-5.3`, `free/glm-5.3-flashx`, `free/deepseek-v4-flash-0731`, `free/deepseek-v4-pro-0813`, `free/gemini-4-hydrogen`, `free/qwen-3.8-max`, `free/minimax-m3.1-flash`, `free/gpt-6-luna`), while the paid SKUs (`claude-opus-5.5`, `claude-sonnet-5.5`) answer 403 "top up your balance" — that is credits, not a bad key. A bare model id 404s; always call it as `apinex/<model>`.

A batch of `dahl_*` keys can authenticate (`/v1/models` → 200) yet every one returns 402 `insufficient_quota` "available tokens exhausted" — do not register such a batch, it only adds 10 dead fallback candidates.

Fortytwo (`ftt`, `https://api.fortytwo.network/v1`, key `sk-ft-…`): 4 models upstream (`qwen/qwen3.8-27b`, `deepseek/deepseek-v4.1-flash-1017`, `deepseek/deepseek-v4.1-flash-1017:free`, `nvidia/nemotron-3.5-super-vl`). Same pattern as Apinex: only the `:free` variant answers (200; paid ones 402 balance exhausted). The api key lives in the `api_key` column, NOT `access_token` (which stays NULL for apikey connections).

## Free-tier leads: test first, never auto-register

When the user forwards a provider lead (channel post, raw API key, base URL):
1. **Probe the endpoint directly with the given key BEFORE touching OmniRoute** — `GET /v1/models` then one `max_tokens:5` completion — and lead the reply with the verdict. A 403 on a fresh key usually means an account-level gate (e.g. Openference requires a ≥$1 credit balance even for its free models), not a bad key; check the provider's pricing/free-API page before diagnosing.
2. **State the registration friction up front** (credit card, minimum balance, region pinning, VAT) — the user decides whether to sign up; do not attempt automated account creation (Captcha/OTP/email verification blocks it).
3. **The user prefers zero-top-up, zero-card providers** — rank recommendations by that first (e.g. Deepgram $200 no card, Alibaba Model Studio free quota with "Free Quota Only" enabled, Berget €5) and say explicitly which ones need a card or balance.
4. A provider whose models are all below the 1M-ctx bar gets registered but NOT added to `anti-error` — say so in the same reply and ask whether to keep it manual-only.

Free-tier intel source: the Telegram channel **INFObansos** (daily free-trial/token/VPS posts) — read via the userbot, see `references/bansos-info-channels.md`.

## Shell Calls: pass an explicit workdir

`terminal` can inherit a stale default cwd (a deleted package directory) and then every
command fails with `cd: ... No such file or directory`, even trivially unrelated ones.
Pass `workdir="/tmp"` (with `cd /tmp &&` if the command chains) instead of debugging the
shell — the failure is the cwd, not the command.

## Reaching the Instabox VMs over SSH

The VMs' own domains (`bansos.DOMAIN-NENDI-WEB-ID`, `freepi.*`, `*.DOMAIN-ZEON-MY-ID`) are
Cloudflare-proxied — SSH to them times out on port 22. Use the Instabox jump
host: `ssh -p 2222 <ibssh_REDACTED>@ssh.instabox.sh` with one `ibssh_` user per VM;
the current VM→user map lives in `/root/.hermes/scripts/vm-keepalive.sh`. From a
VM, read its public IP with `curl -s https://api.ipify.org` before any egress-IP
experiment — per-IP free-tier buckets differ per VM, so test each one, not just
the first.

## Centralize a VM's Hermes on the main-host OmniRoute (retire VM-local omniroute)

When the user wants one OmniRoute to serve everything ("hapus omniroute di VM, arahkan Hermes VM ke omniroute main host"), the sequence is: verify → repoint → retire. Do it in this order so the VM's agent never loses its provider:

1. **Verify reachability + auth from the VM BEFORE touching anything**: `ssh <vm> "curl -s -o /dev/null -w '%{http_code}' -H 'Authorization: Bearer <main-host-key>' https://omni.DOMAIN-MY-AI-MY-ID/v1/models"` → must be 200. The main-host gateway is exposed via tunnel at `https://omni.DOMAIN-MY-AI-MY-ID/v1` (401 without key = reachable). If the LAN IP (`http://192.168.1.111:20128`) returns 000 from the VM, the tunnel URL is the path — VMs cannot reach the main host's LAN.
2. **Repoint BOTH config keys on the VM's Hermes** (run as the VM's hermes user with `HERMES_HOME` exported):
   - `hermes config set model.base_url https://omni.DOMAIN-MY-AI-MY-ID/v1` — this is the one Hermes actually dials; updating only `custom_providers` is not enough.
   - `hermes config set custom_providers.0.base_url ...` — **`custom_providers` is a LIST, not a dict**: `hermes config set custom_providers.omniroute.base_url` fails with `TypeError: segment 'omniroute' is not a numeric index`. Find the index first (`python3 -c "import yaml; ..."` over the VM's config.yaml) and use the numeric segment.
   - Sync the key: the VM's `$HERMES_HOME/.env` must carry the MAIN HOST's `OMNIROUTE_API_KEY` (read it from `PATH-TO-OMNIROUTE-ENV`), not the VM's old local key.
3. **Retire the VM-local gateway**: `sudo systemctl disable --now omniroute.service` on the VM, confirm `is-active` = inactive and port 20128 free. Leave local companion services (bansos :17070) alone — the VM's `BANSOS` custom provider stays pointed at localhost.
4. **Gateway restart on the VM is the user's step**: the main-host session CANNOT restart the VM's hermes-gateway (see the self-protection block in hermes-agent troubleshooting — it also catches base64-encoded and script-file workarounds). Give the user the one-liner: `sudo -u user -H bash -lc 'export XDG_RUNTIME_DIR=/run/user/$(id -u); systemctl --user restart hermes-gateway'`. Verify the new base_url with `hermes config get model` afterwards.

The VM's local `/data/home/.omniroute/` data can stay on disk — disabling the service is enough; do not delete storage unless told.

## Remote Runner & Instabox Deployment Pattern (legacy local-gateway variant)

When running Hermes Agent on remote runner instances (such as Instabox) with its OWN local OmniRoute proxy (`http://127.0.0.1:20128/v1`):
- **Local vs Remote Base URL**: Configure Hermes `base_url` to `http://127.0.0.1:20128/v1` for zero-latency internal routing, while relying on Cloudflared tunnel (`https://omni.DOMAIN-NENDI-WEB-ID/v1`) for external access. (VM-MAIN has since moved to the centralized pattern above — this variant applies to hosts that still run their own gateway.)
- **Bulk Config Transfer**: When synchronizing large model catalogs (e.g. 160+ custom providers/combos) across SSH, use base64 encoding (`base64.b64encode` / `base64.b64decode`) to prevent YAML quoting errors, EOF truncation, or shell escaping issues.
- **Companion Daemons**: Run supporting routers like `bansos` on local ports (e.g., `17070`) with `--bg` flag to provide lightweight free-tier harness support.

## Retiring/Deleting Providers & 9router-mibp Status

- **9router-mibp on MAIN HOST (`:20127`) was decommissioned (2026-10-31)** and later **re-deployed as Docker on VM-MAIN (2026-11-24)** — see the vm-credentials skill for the install recipe and API quirks (auth_token cookie, masked API keys, catalog vs active models). Do not probe `:20127` on the MAIN HOST (nothing listens there); the 9router now lives only on the VM.

- **Completely Removing a Provider from OmniRoute via SQLite**:
  When an upstream provider is permanently decommissioned:
  ```python
  import sqlite3, json
  con = sqlite3.connect('PATH-TO-OMNIROUTE-SQLITE')
  # 1. Delete connections & nodes
  con.execute("DELETE FROM provider_connections WHERE provider=? OR id=?", (node_id, conn_id))
  con.execute("DELETE FROM provider_nodes WHERE id=?", (node_id,))
  # 2. Prune models from combos
  for cid, data_str in con.execute("SELECT id, data FROM combos").fetchall():
      data = json.loads(data_str)
      models = [m for m in data.get('models', []) if provider_prefix not in m.get('providerId', '') and provider_prefix not in m.get('model', '')]
      if len(models) != len(data.get('models', [])):
          data['models'] = models
          con.execute("UPDATE combos SET data=? WHERE id=?", (json.dumps(data), cid))
  con.commit()
  ```
  Follow up with `systemctl restart omniroute`.

## Combo health sweep (auto/* ms/timeout/gagal)

Separate cron job **`751cca53a820`** (`every 60m`, `no_agent`, deliver `telegram:TG-GROUP-ID:6321`) runs `/root/.hermes/scripts/combo-health.py`: probes every explicit combo and `auto/*` model in `/v1/models` via `POST /api/models/test {providerId: pid, modelId: rest}` (if no slash, both fields are the combo name). Workers 4-6, timeout 25-30s.

Report format (kemauan user): **Tabel monospace `<pre>` dikelompokkan per keluarga** (MODELS, CODING, REASONING, VISION, TIERS & TASKS, CUSTOM COMBOS).
- Header tiap keluarga: `── <FAMILY> (N) ──────────────────`
- Kolom: `MODEL` (width 24, left-aligned), `LAT` (width 6, right-aligned, e.g. `1.2s`, `TIME`, `FAIL`), `POOL` (width 4, right-aligned candidate count).
- Di dalam keluarga: combo OK terurut tercepat dulu (lat ascending), lalu timeout/fail di bawah.
- Seksi `── BERMASALAH ──────────────────────` di bawah tabel untuk daftar detail kegagalan `✗ <mid> (verdict Xs: error)`.
- Rekap delta `Turun: ...` / `Pulih: ...` dan `⚡ Tercepat: ...` (top 5).
- Laporan kirim sendiri ke Telegram via Bot API langsung (`HTML <pre>`, chunk 3800 char); cron stdout diam kecuali kegagalan kirim (`GAGAL ...`).
- Identik diterapkan di Server Utama (`/root/.hermes/scripts/combo-health.py` → grup PROJECT-NAME topik 6321) dan Instabox (`PATH-TO-HERMES/scripts/combo-health.py` → grup PROJECT-NAME-2 topik 1015 via bot Instabox `@BOT`).
- Delta antar-run di state file `combo-health-prev.json`, salinan teks terakhir di `combo-health-last.txt`. `AUTO` dan `auto-muse` built-in alias — `/api/models/test` menolaknya (`No active credentials`); jangan probe. Detail node-vs-model, batas fallback, dan anatomi config combo: lihat `references/combo-routing.md`.

**Porting the sweep to a second OmniRoute host (Instabox).** The probe logic is host-local, so copy the script and swap three constants: `BASE` stays `127.0.0.1:20128` (each host serves its own gateway), `ENV` → that host's `server.env` (Instabox: `/data/home/.omniroute/server.env`), `STATE` → `~/.hermes/state/combo-health-prev.json` on that host. Do not point it at the tunnel — a remote sweep measures the tunnel, not the gateway. Probe each host separately and label the report per host ("COMBO HEALTH INSTABOX"), because combo names overlap while contents differ. Mechanism/commands for creating the Instabox job live in `instabox-ollama-operations`.

Probe result shape worth knowing before you panic at a low OK count: `gagal / HTTP 502 Bad Gateway` on a single-model combo means one upstream account is dead, `timeout` on an `auto/*` combo with a large candidate count means the gateway is burning through the fallback chain (25-30s is normal, not a hang). Report both under a `BERMASALAH` section instead of dropping them — the main-server format lists only OK combos, but then the user cannot see what broke. A near-zero OK count across the whole report (e.g. OK 2/61) is a different pattern from a few failures: it means the sweep environment was degraded (catch-up congestion, gateway under load), not that 59 combos died — check one or two suspects by hand before reporting the number as fact.

- `AUTO` and `auto-muse` are built-in aliases with no providerId — `/api/models/test` rejects them (`No active credentials`); only the real `auto/*` combos are testable. Do not try to probe the aliases.
- `auto-muse` combo needs the `muse` provider enabled in OmniRoute credentials; `401 No active credentials for provider: auto-muse` means the provider key is off, not that the combo is gone.
- Cron stdout = silent unless failure: the script posts its own report to Telegram, so no wrapper grep needed — but keep the `GAGAL`-only stdout contract so delivery notices only fire on real failures.

## Error triage: "cek error omniroute" = model-level, bukan service-level

Saat user minta "rangkum error omniroute" / "kenapa error", yang dimaksud hampir selalu **kegagalan per-model** (timeout, 429 limit/kuota, 5xx upstream, model ke-hide) — BUKAN crash startup service. Menjawab dengan dump `journalctl` migration bikin user membalas "bukan itu maksudnya". Urutan cek:

1. **Combo health** — `cat /root/.hermes/state/combo-health-prev.json` (verdict ok/timeout/gagal per combo dari sweep) + `hermes cron list | grep -A6 'combo health'` untuk status run terakhir. **Check freshness before trusting the snapshot**: `hermes cron list` shows `[paused]` for disabled jobs, and a paused combo-health job leaves `combo-health-prev.json` frozen — `stat -c '%y'` the file and treat a days-old snapshot as historical, not current. When the snapshot is stale, probe live (direct `max_tokens:200` calls per combo member) instead of reporting the old verdicts as today's state. To get fresh data immediately instead of waiting for the next cron fire, run `python3 /root/.hermes/scripts/combo-health.py --force` — it posts its own report to Telegram; a `GAGAL: HTTP Error 503` on stdout means the Telegram send failed while the sweep state files still updated, so check `combo-health-last.txt` before assuming the sweep itself broke. When re-interpreting a sweep report, remember its verdicts come from `/api/models/test` (the gateway's own probe path, subject to gateway-side cooldowns and probe-pool behavior), so they can disagree with a direct `/v1/chat/completions` completion on the same combo — when they conflict, the direct completion wins.
2. **Kegagalan per model** — `GET /api/usage/call-logs`, `GET /api/usage/combo-health`, atau JSONL dari `scripts/model-health-sweep.py` / `scripts/probe-models.py`. `429`/`model_cooldown` = limit upstream (tunggu atau rotasi key/IP), `402` = billing upstream, `timeout`/`5xx` = upstream transient, `404 Model not found` = id mati atau ke-hide. **413 `This conversation is too long`** = context chat yang meminta sudah tembus batas upstream; OmniRoute menandai koneksinya `rate_limited_until`/backoff sehingga VM lokal yang sehat ikut terlihat COOLDOWN — baca `error_summary` di `call_logs` untuk membedakan dari 530 tunnel. Cooldown ini hilang sendiri setelah jendelanya lewat; `/clear` pada chat mencegah pengulangan. **Catatan**: Probe `oc/*` (OpenCode free tier) sering kali menampilkan `model_cooldown` karena batas bucket IP harian — ini normal, bukan kegagalan model. Lihat `references/opencode-free-tier.md` untuk aturan baca-baca lengkap tentang free-tier buckets dan fingerprint headers.
3. **Baru** journal service kalau 1-2 bersih.

Format laporan (kemauan user): **bahasa Indonesia dan diartikan, jangan mentah** — jangan tempel baris log. Kelompokkan per penyebab (limit/kuota, timeout, model mati, key upstream mati), sebut model yang kena, lalu satu kalimat penyebab mekanismenya + tindakan (rotasi key, tunggu cooldown, unhide, reorder combo). Kalau pertama kali menjawab dan user membalas "bukan itu maksudnya", TANYA dulu apa yang dimaksud sebelum mengulang dump yang sama — menebak terus dari sumber yang sama hanya menumpuk koreksi.

## Cron log-watchdog scripts: write, verify, deliver

Pattern for any "kirim ke Telegram kalau ada X" cron script (log greps, cert checks, VM pings):
1. Script posts its own Telegram message via Bot API (`HTML <pre>`, chunk ~3900 chars) and prints NOTHING on success, only `GAGAL ...` on delivery failure — cron stdout then stays quiet on healthy runs. **Always set `Content-Type: application/json` on the Bot API POST** — without it Telegram answers `400 message text is empty` even when the JSON body is valid.
2. Read tokens from `/root/.hermes/.env` via `line.startswith(name + "=")` parsing; tool display redacts secrets (`***`) — verify the actual value with `python3 -c "print(repr(open(path).read()))"` style probes before assuming a key is a placeholder.
3. The `cronjob_manage create` call needs: `script` as a BARE filename (must live in `$HERMES_HOME/scripts/`), a `prompt` line even with `no_agent=true`, `no_agent=true` for script-only jobs, and `deliver` as the exact `platform:chat:thread` target.
4. Verify by running the script by hand first (`python3 .../script.py`; exit 0 + empty stdout = healthy run), then `hermes cron list` to confirm schedule/delivery.
5. Telegram forum topics: discover thread IDs by querying the sessions DB (`sqlite3 ~/.hermes/state.db "SELECT DISTINCT chat_id, thread_id FROM sessions WHERE thread_id IS NOT NULL"`) or asking the user — never guess a thread id. Current standing target for laporan: `telegram:TG-GROUP-ID:6321`.

## Log watchdog cron (job `c3b037041fa6`)

`every 30m`, `no_agent`, script `/root/.hermes/scripts/omniroute-log-watchdog.py`, deliver `telegram:TG-GROUP-ID:6321`. Grep `journalctl -u omniroute.service --since '24 hours ago'` untuk `error|fatal|panic|unhandled|exception`, kirim ke TG hanya kalau ada hit (diam kalau bersih). Ini menangkap noise **service-level** saja — untuk kegagalan model pakai combo health / call-logs di atas, jangan menunggu job ini.

## API key source of truth (401 dari script lokal)

`PATH-TO-OMNIROUTE-ENV` adalah `EnvironmentFile` milik `omniroute.service` dan memuat `OMNIROUTE_API_KEY` yang LIVE. `/root/.hermes/.env` menyimpan salinannya sendiri dan gampang drift: script yang baca `.hermes/.env` kena `HTTP 401 Unauthorized` padahal `curl` dengan key server.env sukses. Cek pertama pada 401 dari script lokal: `grep OMNIROUTE PATH-TO-OMNIROUTE-ENV` lalu samakan nilai di `.hermes/.env` (atau baca langsung dari server.env di script cron).

This applies to EVERY `/v1/*` and `/api/*` call, including plain `curl http://localhost:20128/v1/models` from the same host — without the header the gateway answers `{"error":{"message":"Authentication required",...}}`, which is an auth gap, not a gateway outage. Standard probe shape: `KEY=$(grep OMNIROUTE_API_KEY PATH-TO-OMNIROUTE-ENV | cut -d= -f2); curl -s -H "Authorization: Bearer $KEY" ...`. To summarize the catalog, group ids by the segment before `/` and report count per prefix.

- **Startup fatal `MigrationSafetyAbortError: Detected N pending migrations (threshold is 50)`** = tabel migration tracking kehapus/di-wipe; service menolak boot. Jalan keluarnya `OMNIROUTE_MAX_PENDING_MIGRATIONS=0` di `PATH-TO-OMNIROUTE-ENV` (sudah terpasang di host ini) lalu `systemctl restart omniroute`. Jangan hapus DB-nya.

## Rangkuman error omniroute: jawab dengan interpretasi, bukan dump

User asks "rangkum error omniroute" expecting an interpreted summary in Indonesian — explain WHAT each error means mechanically and what to do, never paste raw log lines. When the first answer misses the user's intent, STOP and ask what they meant before producing a second dump from the same source; re-dumping the same journal with different wording only stacks corrections. (The model-level vs service-level split is above in "Error triage".)

## Scheduled provider status (Hermes cron, not Linux crontab)

The provider sweep runs as Hermes cron job **`d6065ddc2205`** (`no_agent`, deliver `telegram:TG-GROUP-ID:6321`), not from `crontab`. Its schedule and enabled state are user-togglable — read the real state with `cronjob_manage action=list` (or `hermes cron list`) before describing it as running, and switch it with `hermes cron pause|resume d6065ddc2205`. The CLI has no flag for script arguments, so the job calls a wrapper that carries them and keeps stdout quiet — the script posts its own report:

```bash
# /root/.hermes/scripts/provider-status-cron.sh
#!/bin/bash
OUT=$(/usr/bin/python3 /root/.hermes/scripts/provider-status.py --force --notify --tg-quote-full --auto-hide 2>&1)
printf '%s\n' "$OUT" >> /root/omop-sync/cron.log
printf '%s\n' "$OUT" | grep "GAGAL"   # only delivery failures reach cron delivery
```

## Watchdog cron job lifecycle: one job per concern, update don't duplicate

Before creating a new watchdog cron, check `hermes cron list` for an existing job covering the same signal (log grep, combo health, cert, CPU) — the user accumulates these and a near-duplicate doubles the Telegram noise. When a job misbehaves (agent-mode jobs chat back `[SILENT]` meta-commentary, wrong delivery target, noisy format), fix the EXISTING job via `cronjob_manage action=update` (set `no_agent=true` for script-only jobs, set `deliver` to the exact `platform:chat:thread` target) rather than creating a replacement. When the user says a VM/monitoring job is no longer wanted, `cronjob_manage action=remove` it — but leave its script in `$HERMES_HOME/scripts/` unless told otherwise, so it can be re-wired later without rewriting.

### Pause/resume and catch-up runs

`hermes cron resume <id>` re-arms the job and immediately fires a CATCH-UP run for the missed schedule (`Dispatch: ⚠ catch-up after missed fire ... Nd Nh late`). Do not diagnose gateway health from the catch-up report: it executes while the scheduler drains every backlogged job at once, so probes compete with each other and the report shows mass 25s timeouts with a near-zero OK count that reflects congestion, not health. It also overwrites the delta state file, so the next regular run will show an inflated `Pulih:` list — tell the user that is expected, not a recovery event. Verify real health with direct probes (one `POST /api/models/test` per suspect combo) before/while the catch-up runs, and judge the first REGULAR run after resume, not the catch-up one.

Related mechanics: `hermes cron status <id>` does not exist — use `hermes cron list` (or bare `hermes cron`). Resume/edit commands may print `⚠ dashboard [default] pid N: unit restart still pending` — clear it with `systemctl restart hermes-dashboard.service` (run as root directly; `sudo` is not in PATH on this host) and allow a few seconds before the dashboard rebinds on :9119 (curl answers 000 then 302).

## Quick: "Refresh List Model"

When the user just asks to refresh the model list (no symptom reported), do NOT tour the whole diagnostic. Two probes, one cache write, one short report:

1. Confirm the gateway is up: `systemctl is-active omniroute` or `curl -s -m 5 http://127.0.0.1:20128/api/health` → `{"status":"ok",...}`.
2. Read `custom_providers` in `/root/.hermes/config.yaml` FIRST and probe only what is listed there. Currently that is `omniroute` alone (`http://127.0.0.1:20128/v1`, `OMNIROUTE_API_KEY`).
3. Write the cache entries for those providers only, with the stdlib recipe in **Fix: Stale `provider_models_cache.json`**, or run `python3 /root/.hermes/skills/omniroute-operations/scripts/refresh-model-cache.py` (it reads `custom_providers` itself and skips unconfigured gateways; `--prune` drops their leftover keys).
4. Reply in Indonesian, 2-3 lines: model count per gateway plus "list sudah di-refresh". No tables, no step narration, no diagnostics the user did not ask for.

## Check bansos-router Updates & Service Maintenance

When user asks "cek bansos router" or "bansos update", verify the upstream repo status:

```bash
# Latest commit on main
curl -s https://api.github.com/repos/USER/bansos-router/commits/main | jq -r '.sha, .commit.author.date, .commit.message'

# Current models catalog
curl -s https://raw.githubusercontent.com/USER/bansos-router/models.json | jq '.data[] | select(.owned_by=="bansos") | {id: .id, name: .name}'
```

Report: latest commit date/message + model count. Do NOT run full diagnostic unless user reports symptoms.

### bansos-router Deployment & Patching Rules (Host & Instabox)

When updating `bansos-router` (Host: `/root/.nvm/versions/node/v22.23.3/lib/node_modules/bansos-router`, Instabox: `PATH-TO-BANSOS-ROUTER`):
1. **DNS Rebinding Bypass**: In `dist/cli/index.js`, ensure `isHostTrusted(req)` returns `true` so Cloudflare Tunnel / reverse proxies do not trigger `403 Forbidden Host`.
2. **Settings Access Security**: In `handleAdmin` of `dist/cli/index.js`, inspect `req.headers.host`. Allow access if host is LAN/loopback (`192.168.`, `127.0.0.1`, `localhost`). Reject public domain access (e.g. `bansos.DOMAIN-NENDI-WEB-ID`) with HTTP `403 Forbidden: settings cannot be changed via public domain`.
3. **UI Footer**: In `dist/ui/assets/index-*.js`, hide the right-side GitHub link (`className: "hidden"`).
4. **v0.6.2 Bundling Pitfall (`clientDisconnectSignal`)**: In `dist/cli/index.js`, if request handler references `clientDisconnectSignal(res)` and fails with `ReferenceError`, inject fallback `function clientDisconnectSignal(res) { return { signal: null, aborted: false }; }`.
5. **FreePi Bridge Companion**: `freepi-bridge` requires one-time interactive OAuth via `npx free-pi-cli@latest` run directly by the user in an interactive TTY to create `~/.free-pi/agent/credentials.json`. An agent cannot perform headless login without pre-existing credentials.

## Multi-user support (API keys + teams)

OmniRoute is multi-user capable: issue one API key per client with scoped models/combos
(`POST /api/keys`, `POST /api/keys/{id}/access`), group keys via `/api/keys/groups`, and use
`/api/teams` plus `/api/teams/{id}/usage` for per-key billing attribution; per-key caps live
at `/api/keys/{id}/usage-limits`. This host still runs one shared key, so usage cannot be
attributed per person until separate keys are issued.

Pitfall: `GET /api/openapi/spec` returns `{info, servers, tags, endpoints[], schemas}` — the
route list is `endpoints` (each `{method, path, summary}`), NOT standard OpenAPI `paths{}`.
Read `endpoints` when discovering management routes instead of guessing paths.

## Token Harbor as External Provider

### Registering & getting a Token Harbor API key

Token Harbor signup is at `https://tokenharbor.ai/login?mode=signup` — **not** `/register` (404). After signup, verify email via the disposable inbox (e.g. VoltMail), then create an API key in the dashboard. Keys look like `thk_live_…`.

Test the key externally before wiring into OmniRoute — probe with a model the plan
actually covers, not a `:free` id (those answer `403 free_models_disabled`):
```bash
curl -s -X POST https://tokenharbor.ai/v1/chat/completions \
  -H "Authorization: Bearer thk_live_<your-key>" \
  -H "Content-Type: application/json" \
  -d '{"model":"mimo-v2.6-flash","messages":[{"role":"user","content":"Hi"}],"stream":false}'
```
Expected: `200 OK`. A `402 model_not_in_plan` on every model means the key is real
but the account bought no Pass — report that instead of registering a dead provider.

### Wiring Token Harbor into OmniRoute

1. Add the key to `PATH-TO-OMNIROUTE-ENV`:
   ```
   OMNIROUTE_TOKENHARBOR_API_KEY=thk_live_...
   ```
2. Restart OmniRoute (`systemctl restart omniroute.service` or bounce the node process on `:20128`).
3. OmniRoute internal calls require a **provider/model prefix** or a combo name — bare model IDs like `mimo-v2.5:free` return `Unable to determine provider`. Use:
   - `bansos-big/<model>` — combo fallback chain
   - `anti-error/<model>` — anti-error combo
   - `openai/<model>` — if an OpenAI-compatible node exists

If `No active credentials for provider: <prefix>` appears, the provider connection/node isn't configured in OmniRoute SQLite (`provider_connections` + `provider_nodes`) or the key isn't loaded in `server.env`.

---

## Anti-Error Combo Best Practices

**User preference (evolved): `anti-error` = VM fan-out, 1M ctx homogeneous, ranked smartest-first by a real eval.** The old "15 models, sorted by context size, one model per provider" recipe is superseded — the user now wants the bansos/freepi VM fleet as the body of the combo, ties broken by an actual benchmark, and nothing that drags advertised ctx below 1M.

### Rules

- **Everything in the combo must be 1M ctx** — advertised combo ctx is the min over members, so one 200K entry silently labels the whole combo 200K. Leave great models out if they are 128K/400K; say so explicitly in the report.
- **Fan out model-major, VM-minor** — all four VMs of the strongest model, then the next model. A dead VM fails over to the same model on another VM instead of degrading quality.
- **Rank by eval, not by latency or metadata.** Run `python3 scripts/smart-bench.py`
  (`--models a/b c/d`, or no args to bench every model at/above `--min-ctx`, default
  1M): five questions at temperature 0 — island logic, Collatz n=27, format-following,
  the +20%/−20% trap, trailing zeros of 100!. It prints `score/5`, completion tokens
  and avg latency per model, ranks score desc → tokens asc → latency asc, and writes
  JSON to `--out`. Latency alone ranks cheap flash models at the top, which is not
  what "paling pintar" means. Run it serially; a parallel sweep returns empty
  `choices` and inflated latencies.
- **User overrides the eval.** If the user says a given model feels smarter, that ordering wins over the benchmark — keep it as given.
- **Gemini is never position 1-2** unless the user says otherwise ("Gemini jangan 1,2"); native agy/gemini belong at the top of the *smartest* tier only when the eval puts them there, and at the bottom as last-resort guards otherwise. Ask before adding native fallbacks to a fleet combo.
- **Benchmark rank never keeps Gemini at the top.** Even when the user asks for a benchmark-ordered chain (e.g. "reorder menurut livebench.ai"), the follow-up instruction is to demote the whole `gemini/*` + `agy/*` family to the very end — apply the benchmark order to the non-Gemini body and pin the Gemini/agy family last in the same edit, rather than waiting for a second command.
- **Combo naming: no version numbers** — overwrite the existing combo, don't create `-v2`.
- **Cooldowns stay ON (standing user decision)** — never disable connection/model cooldowns; when asked, explain the tradeoff instead of changing config (see `references/model-status-and-context.md`).
- **`maxRetries` = 1 (standing user decision).** It lives in the combo runtime config, not the models array: schema default is 2 (range 0–10, `retryDelay` 1000 ms). Set it as `config.maxRetries` AND `routes.chat.config.maxRetries` in the combo's `data` JSON (direct SQL UPDATE on `combos.data`), then `systemctl restart omniroute`. Retry count is per model — 1 means a failing model is tried once before failover to the next chain entry, which is what the user wants to avoid spamming dead upstreams.

### Workflow

1. Back the combo up: `GET /api/combos` → write the entry to `/root/.hermes/state/<combo>-backup.json` (`PUT` is a full replacement).
2. List candidates from `/v1/models` and read `context_length` per id — build the candidate pool out of the 1M ones only.
3. Probe each candidate once with a tiny prompt (`"hi"`, `max_tokens: 8`) sequentially; drop 403-`model_requires_credits` permanently, retest 429s later.
4. Run `python3 /root/.hermes/skills/omniroute-operations/scripts/smart-bench.py --models ...` on the survivors; it prints `score/5`, total completion tokens and avg latency per model and writes the result JSON. This is `--models` (space-separated ids), not the old `--models a,b` form.
5. Build the entry list: score tier desc → tokens asc → latency asc; keep the VM fan-out shape inside each tier.
6. `PUT /api/combos/<id>` with the full list, then verify advertised `context_length` from `/v1/models` and fire 2-3 real calls at the combo name — quote the model that actually served them in the reply.

### Pitfall: serving token budget

`max_tokens: 10` on a reasoning model returns an empty `content` (the budget is spent on `reasoning_content`) — that looks like a dead model in a parallel sweep. Use `max_tokens: 2000+` for real checks and treat "empty content but 200 OK" as alive.

### Pitfall: Combo API Returns 0 After Create

API `/api/combos` POST bisa return `{combos: [], total: 0}` setelah create — cache issue. **Solution:** Insert directly via SQL (lihat workflow di atas), bypass API. Verify via `SELECT id, name FROM combos`.

### Pitfall: SinarCloud Duplicate Entry After Provider Delete

When deleting SinarCloud provider via `name='SinarCloud'`, **always check for duplicate entries** using UUID in `provider_connections` and `prefix='sinar'` in `provider_nodes`. The entry `sinar-cloud-1` (no UUID) may have a sibling row with full UUID (e.g., `UUID-EXAMPLE`). Deleting only by name leaves the UUID row active, so models still appear in `/v1/models` and combos.

**Fix:** Delete both:
```bash
sqlite3 PATH-TO-OMNIROUTE-SQLITE "DELETE FROM provider_connections WHERE name='SinarCloud';"
sqlite3 PATH-TO-OMNIROUTE-SQLITE "DELETE FROM provider_nodes WHERE prefix='sinar' OR name LIKE '%Sinar%';"
```

After delete, verify: `curl -s --max-time 5 http://127.0.0.1:20128/v1/models` should show 0 SinarCloud models.

**This was the root cause of: "malah error omniroute bro" — provider appeared deleted but UUID sibling kept models alive.**

## Combo Creation Format (SQL INSERT when API fails)

Combos disimpan di tabel `combos` dengan kolom `data` (JSON). Format wajib:

```json
{
  "name": "combo-name",
  "strategy": "priority",
  "models": [
    {
      "id": "unique-model-id",
      "kind": "model",
      "model": "provider/model-name",
      "providerId": "node-id-atau-prefix",
      "weight": 0
    }
  ]
}
```

**Pitfall:** `providerId` harus ID node yang ada di `provider_nodes` (bukan nama provider). Combo akan 404/502 kalau `model` atau `providerId` nggak ketemu.

**Create via SQL (ketika API `/api/combos` POST gagal):**
```python
import sqlite3, json, uuid, time
con = sqlite3.connect('PATH-TO-OMNIROUTE-SQLITE')
cur = con.cursor()
now = time.strftime('%Y-%m-%dT%H:%M:%SZ')
combo_id = str(uuid.uuid4())
combo_data = json.dumps({...})  # format di atas
cur.execute("INSERT INTO combos (id, name, data, sort_order, created_at, updated_at) VALUES (?, ?, ?, 0, ?, ?)",
            (combo_id, 'combo-name', combo_data, now, now))
con.commit()
```

**Verify:** `SELECT id, name FROM combos` lalu test via `/v1/chat/completions` dengan `model: <combo-name>`.

## Provider Cleanup — Delete dari 2 Tabel

Saat menghapus provider (error-prone atau decommissioned), **hapus dari DUA tabel**: `provider_connections` (match `provider` = id node ATAU nama) dan `provider_nodes` (match `prefix` ATAU `name`), lalu prune combo yang mereferensikan prefix itu (parse `combos.data` JSON, filter `models`, `UPDATE` kembali). Stop service sebelum DELETE dan start lagi setelah commit — menghindari DB lock. Cek juga provider duplikat lama yang menunjuk upstream yang sama dengan provider baru (mis. satu upstream diwakili dua node) — hapus yang lama supaya `/v1/models` tidak menghitung dua kali.

```bash
sqlite3 PATH-TO-OMNIROUTE-SQLITE \
  "DELETE FROM provider_connections WHERE provider IN ('cohere', 'mistral', 'dahl'); \
   DELETE FROM provider_nodes WHERE prefix IN ('cohere', 'mistral', 'dahl');"
```

**Daftar provider error-prone (hindari):** `cohere` (24% error rate, 429 rate-limit), `mistral` (12% error, 502+429), `dahl` (2.6% error, 400+502). Model dari provider ini sering timeout atau return 429.

**Verify cleanup:**
```bash
sqlite3 PATH-TO-OMNIROUTE-SQLITE \
  "SELECT COUNT(*) FROM provider_connections WHERE provider IN ('cohere','mistral','dahl'); \
   SELECT COUNT(*) FROM provider_nodes WHERE prefix IN ('cohere','mistral','dahl');"
```

Kedua harus `0`. Restart `omniroute.service` setelah cleanup.

**Pitfall: Combos jadi invalid setelah provider dihapus** — Combo yang pakai model dari provider yang dihapus akan return 404/502 saat dipanggil (`Model not found` atau `Bad Gateway`). Setelah cleanup provider, **cek semua combo** via `GET /api/combos` dan test via `/v1/chat/completions`. Combo yang invalid harus di-recreate dengan model ID yang masih valid dari `/v1/models`. Workflow:

1. Backup combos lama: `SELECT id, name, data FROM combos`
2. Delete combo invalid: `DELETE FROM combos WHERE name='old-combo'`
3. Create combo baru dengan model aktif (lihat `/v1/models` untuk list model yang masih valid)
4. Test: `POST /v1/chat/completions` dengan `model: <combo-name>`

## Adding New OpenAI-Compatible Provider (SinarCloud Pattern)

**Use when:** Adding new provider that uses OpenAI-compatible API (SinarCloud, Crown, Bansos, OMOP, etc.).

**Critical rule: `provider` di `provider_connections` harus persis ID node di `provider_nodes`, bukan tipe generik.** Node id berformat `openai-compatible-chat-<suffix>`; menulis `provider='openai-compatible-chat'` (tanpa suffix) atau node id buatan sendiri (`<prefix>-node`) bikin semua request balas `No active credentials for provider: <node-id>` walaupun barisnya `is_active=1`. `type` di node tetap `openai-compatible`, `auth_type` = `apikey`.

**Cara paling aman: lewat API, bukan SQL mentah** (API yang membuat id + enkripsi key yang benar):

```bash
KEY=$(grep OMNIROUTE_API_KEY PATH-TO-OMNIROUTE-ENV | cut -d= -f2)
# 1. node (providerIdSuffix menentukan id -> openai-compatible-chat-<suffix>)
curl -s -X POST -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
  -d '{"type":"openai-compatible","name":"Nama Provider","prefix":"prefix","apiType":"chat","baseUrl":"https://host/v1","providerIdSuffix":"prefix"}' \
  http://127.0.0.1:20128/api/provider-nodes
# 2. connection (pakai node.id dari respons langkah 1)
curl -s -X POST -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
  -d '{"provider":"openai-compatible-chat-prefix","url":"https://host/v1","name":"Nama Provider","apiKey":"sk-EXAMPLE","isActive":true,"prefix":"prefix"}' \
  http://127.0.0.1:20128/api/providers
# 3. API membuat connection dengan isActive:false -> aktifkan via SQL, lalu sync
#    UPDATE provider_connections SET is_active=1 WHERE id='<conn-id>';
curl -s -X POST -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' -d '{}' \
  http://127.0.0.1:20128/api/providers/<conn-id>/sync-models
```

Kalau tetap pakai SQL: id node wajib `openai-compatible-chat-<suffix>` dan kolom `provider` di connection menyalin id itu persis. Sesudah sync, model muncul di `/v1/models` sebagai `<prefix>/<model>`. Provider yang pernah gagal 401 ditandai `test_status='expired'` dan dilewati terus — reset `test_status`, `error_code`, `last_error`, `backoff_level`, `rate_limited_until` sebelum tes ulang.

**Batch-add N upstreams (one prefix per VM/host):** loop the same three calls, one suffix per prefix — `POST /api/provider-nodes` (suffix = prefix) → `POST /api/providers` → `UPDATE provider_connections SET is_active=1 WHERE id=...` → `POST /api/providers/{id}/sync-models`. Then verify with counts, not vibes: `GET /v1/models` and group ids by the part before `/` — each prefix should show the upstream's model count (e.g. 38 for bansos, 24 for freepi). Only after that test one completion per prefix with `max_tokens:5`; a prefix that lists models but fails chat is an auth/upstream problem, not a routing one.

**Keyless upstreams that REJECT the Authorization header:** some free gateways
(Kilo) answer 401 to `Bearer <anything>` and only succeed with NO auth header at
all — while OmniRoute always sends `Bearer <key>`. The fix is a local header-strip
bridge (tiny stdlib proxy that drops `Authorization`, forwards the rest) used as
the node's baseUrl — not a placeholder-key hunt. After wiring, clear the
connection's stale `test_status='expired'` with one `POST /api/providers/<id>/test`
through the bridge; no restart needed. See `references/kilo-provider.md`.

**Editing a provider node's baseUrl: `PATCH /api/provider-nodes/<id>` is 405 and
`PUT` requires the FULL body** (`type`, `name`, `prefix`, `apiType`, `baseUrl`) —
a partial PUT answers field-level 400s. Updating only the connection's
`providerSpecificData.baseUrl` leaves the node pointing at the old upstream, so
the dashboard node page shows a stale endpoint while inference silently uses the
connection's URL; fix the node too and verify both.

`GET /api/provider-connections` can answer with an empty body on this build — read the rows straight from SQLite instead (`SELECT id, provider, name, is_active, test_status, last_error FROM provider_connections WHERE provider LIKE '%<prefix>%'`), which also shows the `test_status` that decides whether the connection is even tried.

### Step-by-Step: Add SinarCloud Provider

```bash
# 1. Stop service (avoid DB lock)
systemctl stop omniroute.service
sleep 2

# 2. Insert provider connection (copy OMOP pattern)
sqlite3 PATH-TO-OMNIROUTE-SQLITE "
INSERT INTO provider_connections 
(id, provider, auth_type, name, is_active, api_key, priority, provider_specific_data, created_at, updated_at)
VALUES 
('sinar-conn-1', 'openai-compatible-chat-sinar', 'apikey', 'SinarCloud', 1, 'sk-YOUR-API-KEY', 50, 
 '{\"prefix\":\"sinar\",\"apiType\":\"chat\",\"baseUrl\":\"https://ai.sinarcloud.com/v1\",\"nodeName\":\"SinarCloud\",\"autoSync\":true,\"autoFetchModels\":true}', 
 datetime('now'), datetime('now'));
"

# 3. Insert provider node (type=openai-compatible, NOT openai-compatible-chat)
sqlite3 PATH-TO-OMNIROUTE-SQLITE "
INSERT INTO provider_nodes 
(id, type, name, prefix, api_type, base_url, created_at, updated_at)
VALUES 
('openai-compatible-chat-sinar', 'openai-compatible', 'SinarCloud', 'sinar', 'chat', 'https://ai.sinarcloud.com/v1', datetime('now'), datetime('now'));
"

# 4. Restart service
systemctl start omniroute.service
sleep 8

# 5. Verify
sqlite3 PATH-TO-OMNIROUTE-SQLITE "SELECT id, name, prefix FROM provider_nodes WHERE prefix='sinar';"
curl -s "http://127.0.0.1:20128/api/provider-nodes" -H "Authorization: Bearer test123" | python3 -c "import sys,json; d=json.load(sys.stdin); nodes=d if isinstance(d,list) else d.get('nodes',[]); print(f'API nodes: {len(nodes)}'); [print(f'  - {n.get(\"name\")} ({n.get(\"prefix\")})') for n in nodes if 'sinar' in n.get('prefix','').lower()]"

# 6. Verify models synced
curl -s "http://127.0.0.1:20128/v1/models" -H "Authorization: Bearer test123" | python3 -c "import sys,json; d=json.load(sys.stdin); sinar=[m for m in d.get('data',[]) if 'sinar' in m.get('owned_by','').lower() or m.get('id','').startswith('sinar/')]; print(f'SinarCloud models: {len(sinar)}')"
```

### OMOP Config Pattern (Reference)

**provider_connections:**
- `provider`: ID node persis (`openai-compatible-chat-<suffix>`), bukan tipe generik
- `auth_type`: `apikey` (NOT `api_key`)
- `provider_specific_data`: JSON dengan `prefix`, `apiType`, `baseUrl`, `nodeName`, `autoSync`, `autoFetchModels`

**provider_nodes:**
- `type`: `openai-compatible` (NOT `openai-compatible-chat` — ini bedanya!)
- `api_type`: `chat`
- `base_url`: Full URL dengan `/v1`
- `prefix`: Lowercase, no spaces (e.g., `sinar`, `omop`, `bansos`)

### Model ID Format

Models dari provider baru accessible via `sinar/<model-path>` format:
- `sinar/deepseek/deepseek-v4-1-flash` ✅
- `sinar/anthropic/claude-sonnet-4-6` ✅

**Pitfall:** Model ID di response OmniRoute akan strip prefix `sinar/` — response `model` field akan `deepseek/deepseek-v4-1-flash`, bukan `sinar/deepseek/deepseek-v4-1-flash`.

### Dashboard Cache Issue

After adding provider via SQL, dashboard mobile/browser mungkin tidak langsung menampilkan provider baru. **Solution:** Hard refresh browser (Ctrl+Shift+R atau clear cache). API sudah return provider baru (`GET /api/provider-nodes` shows it) — dashboard cache issue only.

**Model sync publishes to `/v1/models`**: after `POST /api/providers/{id}/sync-models` the models DO appear in the global list as `<prefix>/<model>` (verified: 38 for bansos, 24 for freepi). If they do not, the cause is a malformed node/connection id (see the critical rule above), not a missing manual-add step. Judge the sync by counting ids per prefix from `/v1/models` and then running one `max_tokens:5` completion per prefix.

### Verify Provider Works

Test model directly:
```bash
curl -s -X POST "http://127.0.0.1:20128/v1/chat/completions" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer test123" \
  -d '{"model":"sinar/deepseek/deepseek-v4-1-flash","messages":[{"role":"user","content":"Hi"}],"max_tokens":20}'
```

Expected: `200 OK` dengan response JSON. Kalau `401` = API key invalid. Kalau `model_not_found` = prefix salah atau models belum sync.

**Pitfall: Reasoning-heavy models** — Some SinarCloud models (DeepSeek, Claude) return `reasoning_content` field. Model mungkin pakai semua tokens untuk reasoning, leaving `content` empty. Solution: Increase `max_tokens` (100+) atau pilih model lain.

## SQLite Corruption Recovery

Database `PATH-TO-OMNIROUTE-SQLITE` bisa corrupt (error `database disk image is malformed`). Recovery:

1. **Stop service:** `systemctl stop omniroute.service`
2. **Restore dari backup:** `cp PATH-TO-OMNIROUTE-SQLITE.bak.* PATH-TO-OMNIROUTE-SQLITE`
3. **Hapus WAL files:** `rm -f PATH-TO-OMNIROUTE-SQLITE-wal PATH-TO-OMNIROUTE-SQLITE-shm`
4. **Start service:** `systemctl start omniroute.service`

Backup tersedia di `PATH-TO-OMNIROUTE-SQLITE.bak.*` (timestamped).

## References

- `references/omniroute-db.md` — table schemas and scope/catalog queries for OmniRoute.
- `references/model-probing-and-free-tiers.md` — enumerate what an API key really sees, map prefix→connection, probe unlisted `<prefix>/<model>` ids.
- `references/auto-combos.md` — anatomy of the built-in `auto/*` family.
- `references/bansos-provider.md` — **bansos provider configuration**: `OMNIROUTE_MODEL_PROVIDER=bansos-big`, primary model `bansos/deepseek-v4.1-flash-free`, bansos-router repo update status, and all available bansos model IDs.
- `references/openapi-spec.json` — full OpenAPI spec (1015 endpoints, v3.8.52). Fetch live: `GET /api/openapi/spec`.
- `references/our-free-model-standalone.md` — the dsh-our-free-model standalone local gateway (port 18900, OpenAI + Anthropic endpoints): verified run recipe, lane behaviour, and the paused-deployment status.


## OmniRoute API Quick Reference (v3.8.52)

OpenAPI spec: `GET /api/openapi/spec` (1015 endpoints). Key endpoints:

### Core Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/v1/chat/completions` | OpenAI-compatible chat |
| `GET` | `/v1/models` | List all models |
| `GET` | `/api/health` | Health check |
| `GET` | `/api/combos` | List combos |
| `POST` | `/api/combos` | Create combo |
| `DELETE` | `/api/combos/{id}` | Delete combo |
| `GET` | `/api/provider-connections` | List connections |
| `POST` | `/api/provider-connections` | Create connection |
| `DELETE` | `/api/provider-connections/{id}` | Delete connection |
| `GET` | `/api/provider-nodes` | List nodes |
| `POST` | `/api/provider-nodes` | Create node |
| `DELETE` | `/api/provider-nodes/{id}` | Delete node |
| `GET` | `/api/quotas` | Quota status |
| `GET` | `/api/usage/call-logs` | Call logs |
| `GET` | `/api/provider-stats` | Provider stats |
| `POST` | `/api/system/restart` | Restart service |

### Combo JSON Format

```json
{
  "name": "combo-name",
  "strategy": "priority",
  "models": [{
    "id": "unique-id",
    "kind": "model",
    "model": "provider/model",
    "providerId": "node-id",
    "weight": 0
  }]
}
```

### SQLite Tables

- `provider_connections` — Auth configs
- `provider_nodes` — Display nodes (prefix routing)
- `combos` — Fallback chains (`data` = JSON)
- `call_logs` — Request history
- `quota_snapshots` — Usage history

### Auth

`Authorization: Bearer <OMNIROUTE_API_KEY>` (default: `test123`). Key di `PATH-TO-OMNIROUTE-ENV`.
