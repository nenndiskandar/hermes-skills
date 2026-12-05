---
# Hiding offline models from `/v1/models` — the tested recipe

Goal: `provider-status.py --auto-hide` (cron `d6065ddc2205`) hides models that fail the sweep so they drop out of `GET /v1/models`, and un-hides them back on recovery. `--auto-hide-dry` reports without PATCHing.

## The endpoint (verified live)

`PATCH /api/provider-models?provider=<prefix>` body `{"isHidden":true,"modelIds":["<id>"]}`; `"isHidden":false` restores. Idempotent — re-sending only touches the mark. `GET /api/provider-models` → `hiddenModelsByProvider` shows the current hidden set per prefix. One PATCH accepts hundreds of ids at once, so a whole-catalog trim (e.g. hide every paid id a keyless provider synced) is a single call.

To enumerate a provider's free vs paid split reliably, read the upstream's own
`isFree`/pricing flags via `GET /api/synced-available-models?provider=<node-id>`
(the bare prefix often answers 0 there — use the full node id), rather than
inferring from `/v1/models` after partial hides.

There is **no DELETE endpoint** for synced provider models — hiding is the only
supported prune (GET/POST/PUT on `/api/provider-models`, no DELETE). When the
user asks to "delete" non-free models, deliver it as a hide and say so.

`/v1/models` and `synced-available-models` can disagree after catalog surgery:
the synced list showed the trimmed set while `/v1/models` still listed the full
catalog. When hiding by provider, enumerate from the LIVE `/v1/models` (strip
the `kilo/`-style prefix to bare ids) — the PATCH applies to the live catalog.
And remember the re-flood vector: with `autoFetchModels:true` a restart re-imports
the whole upstream catalog; turn `autoFetchModels`/`autoSync` OFF on the
connection (PATCH `/api/providers/<id>` with `providerSpecificData`) before a
big trim, or the trim must be re-applied after every restart.

## THE bare-vs-full id trap — it is ASYMMETRIC

- **Hide PATCH wants the BARE id** (no `<prefix>/`): for `9rlokal/oc/big-pickle` pass `oc/big-pickle`. Passing the prefixed id answers `ok:true` but leaves the model visible — the exact reason the built-in radar `autoHideFailed` silently fails on connection-based providers.
- **Test endpoint wants the FULL id** for a prefixed/alias model: `POST /api/models/test {providerId:"9rlokal", modelId:"9rlokal/oc/cat-jam-free"}`. Pass bare (`oc/cat-jam-free` or `cat-jam-free`) and OmniRoute resolves `oc` as a provider with no credentials → `No active credentials for provider: oc`, a FALSE NEGATIVE that looks like a definitive offline.
- Same class of id drift: `omop/deepseek-v4.1-flash` is a real id; `omop/deepseek-v4-flash` (no `.1`) answers `Model not found`. Never judge a model id from memory or the user's shorthand — test the literal catalog id.
- When a user reports "padahal X bisa" after an auto-hide run, ALWAYS re-test `X` with its FULL catalog id before believing the hide was wrong; the report JSON stores only `ok`/`latency`, no `error` text, so classification must come from a live re-probe.

## Transient filter (must not hide)

429 (quota/rate-limit), 5xx/502/503/504, 408/timeouts — all recoverable, never auto-hide. Definitive = 400/401/403/404 only. `POST /api/models/test-all autoHideFailed:true` applies the same filter but writes the prefixed id, so it is reliable only for native (non-prefix) providers.

## Always auto-unhide on recovery

A model hidden at one tick and OK at the next stays hidden forever unless the sweep sends `isHidden:false` for every passing model as a side-effect of `0 ok` — so in the auto-hide function, collect all `ok` models and PATCH them `isHidden:false` (idempotent). Without this the catalog shrinks one failure at a time.

## Verification recipe (do this after every auto-hide run)

1. Read `hiddenModelsByProvider` before/after (curl `GET /api/provider-models`) — expect `len(hidden) == number of definitive failures`, roughly `offline - transient`.
2. For each JUST-hidden model, re-probe live with its FULL catalog id (`POST /api/models/test`): it must still fail (`Model not found` / `[4xx]`). Any that now answer `ok` are false positives — un-hide and fix the classifier.
3. Balance the sweep's own report: hidden count per provider should equal the offline count minus transient skips; a provider listed `x offline` but `y hidden` with `x != y` deserves a look (transient accounted for).
4. Never classify from `reports/*.json` — the per-model entry is `{id, ok, latency_ms, ctx}`, no error string. The rule "definitive vs transient" lives at test time in `test_one(...) -> {id, ok, error, code}`.

## Integration (cron)

Provider sweep runs via Hermes cron `d6065ddc2205` → wrapper `/root/.hermes/scripts/provider-status-cron.sh` → `provider-status.py --force --notify --tg-quote-full --auto-hide`. `test_one()` in the script sends `model_id` FULL when the bare part contains a `/` (node/oc-style), which is the correct form for the test endpoint. Script reports are in `/root/omop-sync/reports/<prefix>.json`.

## Client-chunk grep (find a dashboard feature's API fast)

The `/api/provider-models` hide endpoint and the `isHidden` field were found by grepping the built dashboard client: `grep -rl 'isHidden' /root/.nvm/versions/node/v22.23.3/lib/node_modules/omniroute/dist/.build/next/server/` then reading `app/api/provider-models/route.js` and `chunks/_next-internal_server_app_api_models_test-all_route_actions_*.js`. The route file shows the query param and body shape (`provider`, `modelIds`, `isHidden`) at a glance.
