# Probing OmniRoute targets: fake 503 vs real outage

Use when a combo returns `503 ALL_TARGETS_SKIPPED` or a model returns `530` and you need
to know whether the model is dead or the combo entry is miswired.

## Read the diagnostic before touching anything

`POST /v1/chat/completions` error body carries `diagnostics`:

| Field | Meaning |
|---|---|
| `poolSize: N, attempted: 0` | Nothing was ever dispatched → **config** problem |
| `excluded: []`, `terminalReason: all_targets_skipped` | Pre-dispatch filter dropped every target |
| `attempted: > 0` + per-target 530/429 | Real upstream failure / rate limit |

`attempted: 0` is the decisive signal: no request left the router, so the model's health is
untested and irrelevant.

## Isolate the wiring in 2 requests

1. `GET /api/providers` → for each connection keep `provider` plus
   `providerSpecificData.prefix`. `prefix -> providerId` is the real router id.
2. Send the same model twice: once with the combos' `providerId`, once with the provider's
own id. Same model id, different providerId, opposite results = the providerId is wrong.

```python
# combo entry "providerId": "auto"   -> 503 ALL_TARGETS_SKIPPED, attempted 0
# same model, providerId "kiro"      -> 200
```

`auto`, `no-think/`, `static-*` are virtual namespaces: valid as a top-level `model` value
in a direct chat request, invalid as a combo target's `providerId`.

## Probe correctly (catalog lies)

`GET /v1/models` is a catalog sync, not a health check — it happily lists models whose
upstream is down. Probe with a real call:

```python
{'model': mid, 'messages': [{'role': 'user', 'content': 'OK'}], 'max_tokens': 8}
# timeout 15-18s; 200 = alive, 530 = upstream down, 404 = model id gone
```

Run probes concurrently (ThreadPoolExecutor, ≤12 workers) and take the first 200 per
family. Sequential probing over ~30 candidates exceeds a 30s tool timeout and looks like a
hang.

## Long runs time out the tool, not the job

Foreground `python3` probes here routinely exceed 30s. If a probe script or
`hermes cron run <id>` hits the tool timeout, re-run it with `background=true,
notify=true` and read `~/.hermes/cron/output/<job_id>/` for the result. A timed-out
foreground call does NOT mean the job failed — verify from the output dir before retrying.
