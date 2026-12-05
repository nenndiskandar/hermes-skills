# Kilo AI free gateway (`kilo/*`) — keyless OpenAI-compatible upstream

Use when adding Kilo as an OmniRoute provider or diagnosing its `:free` models.
Kilo's public gateway is **completely keyless** for every model whose list entry
prices `prompt: "-1"` / carries a `:free` suffix — no account, no key, no headers
beyond `Content-Type`. Discovered via the `dsh-our-free-model` repo's `src/kilo.js`.

## Rate limits (verified 2026-11-23)

The free pool is limited **per public IP**, not per account (it is keyless —
"no credential at all"). Evidence: 5 sequential calls from mainhost all 200 while
an Instabox VM (different IP) got 429 the same minute. Upstream-model 429s
("Provider returned error", e.g. ling-3.2-flash) are the upstream provider's own
limit, separate from the IP budget.

## Catalog trimming: hide is the only supported prune

The user wants the Kilo catalog to show ONLY free models. There is **no DELETE
endpoint** for synced provider models (only GET/POST/PUT on `/api/provider-models`
plus `validate-and-add`); hiding via `PATCH /api/provider-models?provider=kilo`
with `isHidden:true` + bare ids is the supported mechanism. Pitfalls learned:

- **Sync re-floods the catalog**: `autoFetchModels:true` + restart re-imports all
  ~465 upstream models. Turn `autoFetchModels`/`autoSync` OFF on the connection
  (PATCH `/api/providers/<id>` with `providerSpecificData`), then hide the paid
  remainder once.
- **`/v1/models` can disagree with `synced-available-models`**: after catalog
  surgery the synced list showed 14 but `/v1/models` still listed 368. Hide from
  the LIVE `/v1/models` list (bare ids, strip the `kilo/` prefix), not from the
  synced list — the PATCH targets the live catalog.
- Final state: 14 free models visible, 354 paid hidden; combos unaffected
  (`kilo` combo 7 entries 1M-only, `anti-error` 28).

## Endpoints

- Catalog: `GET https://api.kilo.ai/api/gateway/models` (471 models, no auth)
- Chat: `POST https://api.kilo.ai/api/gateway/chat/completions` (OpenAI Chat
  Completions shape, SSE streaming supported, no auth)

Free candidates are those with `pricing.prompt` = `"-1"` or `"0"` / `:free` suffix.
Paid ones (`kilo-auto/frontier`, `kilo-auto/balanced`) answer
`PAID_MODEL_AUTH_REQUIRED` — don't add them keyless.

Parse `pricing` strictly: a catalog entry with **no** pricing field is auth-required,
not free — a probe script that defaults missing pricing to `0` masquerades paid
models (claude/gpt/gemini ids) as free and burns probe rounds on
`PAID_MODEL_AUTH_REQUIRED`. Only a `:free` suffix or explicit `-1`/`0` counts,
and even then confirm with one completion before adding.

## Probe results (from mainhost, sequential)

Working keyless (latency, "say ok"):
- `kilo-auto/free` 1.35s — auto-router over the free pool, ctx 256K
- `nvidia/nemotron-3.5-lightning:free` 1.11s, ctx 1M
- `nvidia/nemotron-3-ultra-550b-a55b:free` 1.38s, ctx 1M
- `nvidia/nemotron-3.5-super-vl:free` 1.83s, ctx 1M
- `reflection/beam-free` 1.67s, ctx ~1M
- `dots-studio/dots-3-note-preview:free` 2.87s, ctx 512K
- `baidu/ernie-5.5-flash-preview:free` 3.08s, ctx 1M

Rate-limited at probe time (retry later, not dead): `inclusionai/ling-3.2-flash:free`,
`particle-ai/particle-1:free` (upstream 429 "Provider returned error").
`ling-3.2-flash:free` is chronically slow even when it answers (26s+; a later
re-probe timed out at 60s) — treat repeat timeouts as upstream congestion, not a
dead id. It still scored 4/5 on the smart-bench, so it earns a high slot in a
smartest-first combo despite the latency; warn the user it may be the slow hop.

A `sync-models` re-run while a model is 429-ing upstream can drop it from
`/v1/models` even though its hidden flag is false and the id still exists in the
upstream catalog — check `GET /api/gateway/models` before treating a vanished
free id as dead; it returns on a later sync once upstream recovers.

## Wiring into OmniRoute

Follow the standard OpenAI-compatible pattern (node id `openai-compatible-chat-kilo`,
prefix `kilo`). **CRITICAL pitfall (verified 2026-11-23): the gateway REJECTS any
`Authorization` header on free models — `Bearer <anything>` answers 401
`INVALID_TOKEN`, while NO auth header at all succeeds.** OmniRoute always sends
`Bearer <key>`, so pointing the node straight at `api.kilo.ai` fails with
`authentication expired` even though direct curl without the header works.

**Fix in place: `kilo-bridge.service`** (`/root/.hermes/scripts/kilo-bridge.py`,
listens `127.0.0.1:8788`, strips the `Authorization` header, forwards to
`https://api.kilo.ai/api/gateway`). The OmniRoute node/connection baseUrl is
`http://127.0.0.1:8788/v1`. After wiring, the connection may show
`testStatus=expired` from the pre-bridge 401 — run `POST /api/providers/<conn-id>/test`
once (it validates through the bridge) and the status returns to `active`; no
restart needed. The service is systemd-enabled (`Restart=always`).

**Fleet deployment: kilo-bridge runs on ALL 5 Instabox VMs + main host, exposed per-VM and registered in OmniRoute as `kilo-<vm>` prefixes.**

- Deployed on VMs at `/opt/kilo-bridge/kilo-bridge.py` (system unit `kilo-bridge.service`, enabled, `Restart=always`) — same script as main host, listens `127.0.0.1:8788` on each VM. Verified active + `/v1/models` 200 on: VM-MAIN, VM-ANDROID, VM-NENDI1996, VM-ISKANA-OLD (rum), VM-NAME2.
- Public per-VM endpoints (CNAME `kilo.<zone>` → that VM's tunnel + ingress `http://127.0.0.1:8788` before catch-all; all verified 200 on `/v1/models`):
  - VM-MAIN → https://kilo.DOMAIN-NENDI-WEB-ID/v1
  - VM-ANDROID → https://kilo.DOMAIN-ISKAN-MY-ID/v1
  - VM-NENDI1996 → https://kilo.DOMAIN-NENDI-MY-ID/v1
  - VM-ISKANA → https://kilo.DOMAIN-RUM-MY-ID/v1
  - VM-NAME2 → https://kilo.DOMAIN-ZEON-MY-ID/v1
- OmniRoute prefixes (all `openai-compatible-chat-kilo-<suffix>` nodes, keyless `sk-local`, active): `kilo-utama/`, `kilo-android/`, `kilo-VM-NAME/`, `kilo-iskana/`, `kilo-USER/`. Each synced 511 models, then trimmed free-only (12 visible, 499 hidden) matching the `kilo` prefix — `autoFetchModels`/`autoSync` disabled on all five connections so restarts don't re-flood. One completion per prefix verified 200 (`kilo-auto/free` and `nemotron-3.5-lightning:free` all answered).
- Deployment recipe: scp script + setup script to `/tmp/` on each VM, setup installs to `/opt/kilo-bridge/` + writes system unit via `sudo -n` (VMs: SSH as `user`, sudo NOPASSWD). DNS/ingress writes via cf-manager loopback API; provider registration via OmniRoute API. Pitfalls: POST `/api/provider-nodes` returns **201 with `{"node": {...}}`** (not the 200/`data` shape) — parse that or the follow-up connection step gets skipped; the bare `kilo` id in `/v1/models` has no `/`, so free-set parsing must skip slash-less ids.
- Free catalog per kilo prefix (12 ids, the hide-trim target set): `reflection/beam-free`, `particle-ai/particle-1:free` (1.05M ctx) · `baidu/ernie-5.5-flash-preview:free` (1.02M) · `nvidia/nemotron-3.5-super-vl:free`, `nvidia/nemotron-3.5-lightning:free`, `nvidia/nemotron-3-ultra-550b-a55b:free` (1M) · `recursive/flint-v1.0:free`, `liquid/lfm-3-1.7b:free` (262K) · `stealth/glyph-cluster`, `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`, `kilo-auto/free` (256K) · `openrouter/free` (200K).
- 429s on `kilo-auto/free` or any free id right after deployment are the per-IP upstream budget, not a broken bridge — verify with a different free model (e.g. `nemotron-3.5-lightning:free`) before concluding the VM's lane is dead.

Current combo placement (user-approved): the ≥1M `kilo/*` free models are in
`anti-error` — the mainhost `kilo/` ids PLUS the full `kilo-<vm>` fleet (the same
5 models × 5 VM prefixes, model-major VM-minor), ~53 entries total, advertised
ctx stays 1,000,000. The dedicated `kilo` combo is
**1M-ctx only** (7 models, sub-1M ids removed) and ordered by the smart-bench
ranking — `particle-1:free` first (best score per token), nemotron/ling middle,
`nemotron-3.5-lightning:free` last (worst score). Apply the same 1M-only rule to
any NEW provider combo: the advertised context is the min over members, so one
256K id silently relabels the whole combo.

## The OpenCode free lane is not usable from this host — do not rewire it

The `dsh-our-free-model` repo also fronts OpenCode's free gateway
(`opencode.ai/inference/v1`, `Bearer public`). That lane answers
`FreeUsageLimitError` from the mainhost AND from every Instabox VM (5 different
public IPs in one session) — the quota is a shared pool, not per-IP, so rotating
exits does not help. Its local standalone gateway (port 18900) was set up,
verified, and then removed at the user's direction; only the Kilo lane was kept.
If asked to retry OpenCode free models, probe one call first and report the
quota error instead of rebuilding the gateway.

The synced catalog (~500 ids) is hidden down to the free set
(`references/hiding-offline-models.md`); all 22 DeepSeek ids on Kilo are paid
(`401 PAID_MODEL_AUTH_REQUIRED` keyless) — free DeepSeek on this host comes from
freepi/bansos, not Kilo.

## Note on reasoning models

`reflection/beam-free` and the nemotron reasoning ids spend tokens on a `reasoning`
field before `content`; a `max_tokens` too small shows empty content — same
"empty-but-alive" trap as every reasoning upstream. Use max_tokens 2000+ for probes.