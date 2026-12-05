# Designing fallback combos (bansos / freepi / anti-error)

## Fan out over VMs, not just over models

The bansos and freepi fleets are the same upstream replicated on several VMs:
prefixes `bansos|freepi` (local host, ports 17070 / 8787) and
`bansos|freepi-{utama,NENZHXM-OLD,VM-NAME,iskana}` (remote VMs).

Order entries model-major, VM-minor: all four VMs of the strongest model first,
then all four of the next model, and so on. That way a single dead VM fails over
to a healthy VM of the same model instead of degrading to a weaker model.

```
1. freepi-utama/deepseek-v4-flash
2. freepi-NENZHXM-OLD/deepseek-v4-flash
3. freepi-VM-NAME/deepseek-v4-flash
4. PROVIDER-deepseek-v4-flash
5. freepi-utama/deepseek-v4.1-flash   ...and so on
```

A 4-model x 4-VM combo is 16 entries; 10 models x 4 VMs is 40. That size is
normal, not a mistake. Guard combos keep 2 native fast models at the top
(gemini flash-lite, agy gemini-flash-tiered), the VM fan-out in the middle, and
one strong native model as last resort.

## Only ship models that actually answer

Probe every candidate before it enters a combo. Two distinct failures look
similar and must not be mixed up:

- `403` with `code: model_requires_credits` / "needs premium credits" — a
  permanent paywall for that account. Exclude the model from free combos; it will
  never recover by waiting. Each paywalled entry also costs ~30–40 s before
  OmniRoute falls back, so after finding one, sweep **every** combo for it
  (`select name,data from combos where data like '%<model>%'`) — a paywalled model
  parked in a different combo is the usual reason requests feel slow while the
  combo you are debugging looks clean. Then hide it per provider
  (`references/model-visibility-and-probes.md`) so it cannot be re-added.
- `429` / `model_cooldown` with `reset_seconds` + `retry_after` — transient
  thermal/rate cooldown. Keep the model but retest after the reset.
- `429` "one request at a time" — the upstream allows no concurrency for that
  model. Keep it, but at the bottom of the priority list and only test it
  sequentially.
- `400` "unknown model: X" — the VM's upstream catalog drifted from what
  OmniRoute synced. Drop the model or re-sync that provider.

On this fleet roughly a third of the freepi catalog (gemini-4-*, abliterated-*,
*-pro, kimi-*, gemma-4-uncensored, glm-4.7-heretic) sits behind the 403 credit
wall; only the flash tier is actually free.

## Probe sequentially or in small batches

Firing all candidates at once through the gateway produces empty bodies / `null`
`choices` and looks like the model is broken. Retest sequentially before
declaring anything dead — most "failures" from a parallel sweep answer fine on a
sequential retry. Use a tiny prompt (`"hi"`, `max_tokens: 8`) so cooldown models
fail fast, then confirm the finished combo with one real call to the combo name.

## Purpose-specific combos (task-targeted chains)

Build a dedicated combo when the user wants a named model for a class of work
("combo buat UI", "combo buat Android") instead of hand-picking a model each time.
Recipe — same discipline as the guard combo, just a smaller candidate pool:

1. Ask what the work is; pick a candidate pool from `/v1/models` whose models are
   strong for that domain (e.g. frontend code → claude-sonnet + gemini flash;
   Kotlin/Compose → claude-sonnet + claude-opus-thinking + multimodal gemini;
   add a strong code model from a VM for depth).
2. **Filter to ctx ≥ 1M only** — the advertised context is the min over members;
   one 256K model relabels the whole combo and defeats the purpose.
3. Order by expected fitness, best first: the domain-strongest model at #1,
   reasoning/multimodal next, fast iteration tier after, VM/code models then cheap
   reserves. If a benchmark (`smart-bench.py`) has actually been run, use its
   ranking; otherwise say plainly the order is domain reasoning, not a benchmark.
4. `POST /api/combos` with `strategy:"priority"`; `providerId` can be the bare
   prefix for these pools (verified working for agy/gemini/freepi/bansos/kilo).
5. Verify ctx from `/v1/models` and fire one real call at the combo name; quote the
   model that served it.

Current task combos on this host (both 1M ctx, both verified):
- `ui` — 8 models: claude-sonnet-4-6, gemini-3.8-flash-tiered, gemini-3.1-pro,
  claude-opus-thinking, then freepi glm/deepseek, bansos hy4, kilo beam-free.
  Aimed at web/generic UI (fast flash tier high for quick iteration).
- `android` — 10 models: claude-sonnet-4-6, claude-opus-thinking, gemini-3.1-pro,
  gemini-3.8-flash-tiered, freepi-utama kimi-k3.1-pro + deepseek-v4-pro, then the
  same cheap reserves plus kilo particle-1. Aimed at Kotlin/Jetpack Compose
  (reasoning + screenshot-to-code high, flash tier demoted).

When the user asks the difference between two such combos, answer plainly: same
headline model, different priority order and a couple of domain-specific entries —
not different underlying models.

## Ordering "smartest first"

Rank from `/v1/models` metadata: `context_length`, `max_output_tokens`, and
presence of `thinking` / `effort_tiers` — the 1M-context models with high effort
tiers go first, 128K flash models later, concurrency-limited models last. Say
plainly that this is spec-based inference, not a benchmark, unless a real eval
was actually run. The user's own feel for which model answers best outranks the
metadata ordering; when they confirm an order, keep it as given.

## Combo context_length = MIN over members, not the first model

OmniRoute advertises a combo's context as the minimum `context_length` of every
model in it (plugin source: `Math.min(...contextValues)`). One 200K model
anywhere in the list labels the whole combo 200K in `/v1/models` and the Telegram
`/model` picker — the user sees 'Context: 200,000' and asks why. Build
large-context combos from models of equal context; never pad with a
smaller-context 'backup'. `max_output_tokens` is advertised as a min too. The
`computed_context_length` column in the `combos` row is a cached value the plugin
reuses when present — after changing membership, verify advertised ctx from
`/v1/models`, not from the DB column.

## Dynamic VM-status check (script `vm-status-check.py`)

`/root/.hermes/scripts/vm-status-check.py` (Hermes cron `ef6b386dc49c`, every 5m,
no_agent, topic 6321) does NOT shoot models. It reads `provider_connections`
from SQLite (`test_status`, `error_code`, `rate_limited_until`, `backoff_level`,
`is_active`) and classifies each VM as ON / COOLDOWN / OFF — `530.0` (dead tunnel)
and backoff/cooldown windows are COOLDOWN. Reorders `anti-error` (ON prefixes
on top), then stays SILENT when the ON set and combo order are unchanged vs
`/root/.hermes/state/vm-connection-status.json`. Only a status change triggers a
Telegram report (Turun/Pulih + Top-5). Supersedes the old `vm-health-reorder.py`
which probed one model per VM.

## Dynamic VM-health reorder (legacy script `vm-health-reorder.py`)

`/root/.hermes/scripts/vm-health-reorder.py` (Hermes cron `ef6b386dc49c`, every 30m,
no_agent, deliver topic 6321) probes one cheap model per VM (local + all 5 remote
VMs), sorts alive VMs by latency ahead of dead ones, and `PUT`s the reordered
`anti-error` — native agy entries always stay on top, per-VM buckets keep their
internal order, delta (Turun/Pulih) is reported to Telegram. State:
`/root/.hermes/state/anti-error-prev.json`. The script posts its own TG report
(via `TELEGRAM_BOT_TOKEN` + `TELEGRAM_HOME_CHANNEL(_THREAD_ID)` from `.env`) and
must include the `Content-Type: application/json` header on the Bot API call —
without it Telegram answers `400 message text is empty` even for a valid body.
Per-VM combos (`freepi-utama`, `bansos-utama`, ...) were also created: one combo
per VM holding that VM's 1M-ctx models, smartest family first. The old model-
major `freepi` combo (40 entries) and `anti-error` still exist alongside them.

## Baseline chains on this host

- `freepi` — 40 entries, 10 freepi models x 4 VMs, deepseek-v4-flash first.
- `bansos` — 16 entries, 4 free bansos models x 4 VMs, deepseek-v4.1-flash-free first.
- `kilo` — 7 entries, 1M-ctx only, smart-bench ranked (particle-1 first,
  nemotron-3.5-lightning last).
- `ui` — 8 entries, 1M ctx, web/generic UI work (see purpose combos above).
- `android` — 10 entries, 1M ctx, Kotlin/Compose UI work (see purpose combos above).
- `anti-error` — 28 entries, all 1M ctx, ranked smartest-first by the 5-question
  eval (`scripts/smart-bench.py`): tier 5/5 = agy/claude-sonnet-4-6,
  agy/gemini-3.8-flash-tiered, freepi/glm-5.3-flash (local + 4 VM copies);
  tier 4/5 = freepi/deepseek-v4-flash x5 (local + 4 VMs), bansos/hy4-flash-free x5;
  tier 3/5 = bansos nemotron-super-vl x4 VM, bansos ling-3.2, bansos tidepool.
  User approved agy at positions 1-2 after seeing the eval.
  Positions 24-28 are the kilo tail (nemotron trio, beam-free, ling-3.2): an
  external keyless provider whose free-pool limit is per public IP, so it is
  parked LAST on purpose — heavy rotation would burn the shared IP budget and
  429 every kilo model at once, and its latencies (3-12s) exceed the fleet's.
  When asked why an external free provider sits at the tail: shared per-IP quota
  + unbenched quality + higher latency = emergency reserve, not lineup.
  `bansos/deepseek-v4.1-flash-free` (200K ctx), `bansos/glm-5.3-flash-free`
  (400 unknown model), and `bint9/combo-bint9` (200K ctx, own `bint9` combo)
  belong in no 1M guard combo.

Back up an existing combo's JSON before overwriting it (dump `GET /api/combos` into
`/root/.hermes/state/<combo>-backup.json`); `PUT` silently discards the old list.
