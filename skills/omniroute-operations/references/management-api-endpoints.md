# OmniRoute Management API — curated endpoints

Full catalog: `GET /api/openapi/spec` (bearer `OMNIROUTE_API_KEY`) → parse `endpoints[]`
(`method`, `path`, `tags`, `summary`). It is **not** OpenAPI: `paths` is absent; a parser
that reads `paths` prints 0 on a valid ~370KB spec. `/api/openapi.json` and
`/openapi.json` 404. 1015 endpoints, 128 distinct tag values (only 124 are declared in
`spec.tags` — 4 tags appear on endpoints without a declaration), `info.version` 3.8.52.
Do not assume an endpoint exists or not without grepping the payload:
`scripts/api-index.py -g <word>` does that, `--tags` prints the counts, `-o file` writes
the full tag-grouped index.

All calls: `curl -s -H "Authorization: Bearer $K" http://127.0.0.1:20128<path>`.

## Models

| method | path | use |
|---|---|---|
| GET | `/v1/models` | live catalog the client sees (models get pruned as providers error) |
| GET | `/api/v1/models` | same, management-form |
| GET | `/api/models/catalog` | full catalog with metadata |
| POST | `/api/models/test` | probe one model |
| POST | `/api/models/test-all` | probe everything — cheaper than a scripted sweep |
| POST | `/api/models/alias` | create/update alias |
| GET | `/api/v1/providers/{provider}/models` | models of one provider |
| GET | `/api/v1beta/models` | Gemini-shaped list |

## Combos

`GET /api/combos` → `{combos: [{id, name, models[]}], total}`. Built-in `auto/*` ids are
**not** in this list — `total: 0` after deleting manual combos still serves `auto/*`.

- `POST /api/combos` create · `GET/PUT/PATCH /api/combos/{id}` · `DELETE /api/combos/{id}`
- `GET /api/combos/auto` (built-in set) · `GET /api/combos/metrics` · `POST /api/combos/test`
- `POST /api/combos/duplicate` · `POST /api/combos/reorder`

## Providers / nodes

- `GET/POST /api/providers` · `PATCH/DELETE /api/providers/{id}`
- `POST /api/providers/test-batch` · `POST /api/providers/validate`
- `GET /api/providers/health-matrix` · `GET /api/providers/health-autopilot` + `POST .../actions`
- `GET /api/providers/expiration` (key expiry) · `GET /api/providers/quota-windows`
- auth import: `agy-auth/{import,import-bulk,apply-local}`, `claude-auth/*`, `codex-auth/*`,
  `command-code/auth/*`, `zed/discover`, `volcengine-plan/connect/*`
- `GET/POST /api/provider-nodes` · `PATCH/DELETE /api/provider-nodes/{id}`
- `GET/PUT /api/provider-models` · `POST /api/provider-models/validate-and-add`

## Usage / quota

- `GET /api/usage/model-latency-stats` — per-model/provider latency already recorded
- `GET /api/usage/call-logs` (+ `/filters`, `/{id}`) · `GET /api/usage/combo-health`
- `GET /api/usage/combo-health-dashboard` · `GET /api/usage/combo-scoring-inspector`
- `GET /api/usage/route-explain/{id}` · `GET /api/usage/combo-trace/{id}`
- `GET /api/usage/budget` (+ `POST`) · `GET /api/usage/token-limits` (+ `POST`, `DELETE`)
- `GET /api/usage/provider-limits` · `GET /api/usage/utilization` · `GET /api/usage/{connectionId}`
- `GET /api/quota/pools` (+ `/{id}/usage` for burn rate) · `GET /api/quota/plans/{connectionId}`
- `GET /api/quota/preview` — dry-run enforcement, records nothing

## System / housekeeping

- `GET /api/health` (liveness) · `GET /api/monitoring/health`
- `GET /api/jobs` · `POST /api/jobs/{id}/disable|enable|run-now` · `GET /api/jobs/{id}/runs`
  — disable the health job when it keeps pruning models out of `/v1/models` mid-report
- `GET /api/db-backups` (+ `POST` restore) · `GET /api/cache` / `DELETE /api/cache`
- `GET /api/openapi/spec` you already have; `GET /api/log-export/*` for log shipping
- `GET/POST /api/keys/groups` · `GET /api/keys/{id}/reveal` · `GET /api/keys/{id}/usage-limits`
