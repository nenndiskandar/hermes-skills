# OmniRoute DB Reference

Source: `PATH-TO-OMNIROUTE-SQLITE` (WAL mode). No `sqlite3` binary — use Python `sqlite3`.

## Tables

- `provider_nodes` (2 rows) — `openai-compatible-chat-*` nodes: `9Router MIBP` → `http://127.0.0.1:20127/v1` (prefix `9r`), `Omni Enjang` → `https://om.DOMAIN-ISKAN-MY-ID/v1` (prefix `omni`).
- `combos` (currently 1 row `AUTO` after deletions, originally 9) — `id`, `name`, `data` JSON with `models: [{id, model, providerId}]`.
- `api_keys` (9 rows) — `id`, `name`, `key` (`sk-*`), `catalog_scope` (`all` vs `combos`), `allowed_combos` (`["combo/*"]` for `hermest`). Known keys: `hermest sk-9b6…` (scope `combos`, 46), `CLIPPER sk-4cc…` / `key sk-624…` (scope `all`, 7289), `9router_API_KEY sk-8ba…` is invalid/unknown.
- `model_capabilities` (465 rows) — per-provider model feature matrix (`tool_call`, `reasoning`, `attachment`, `limit_context`, …).
- `provider_connections` (23 rows) — OAuth/API-key upstreams (`agy`, `github`, `openrouter`, `oc`, …) with `is_active`, `test_status`.
- `key_value` (`namespace,key,value`) — generic KV, not per-row model list.

## Useful Queries

```python
import sqlite3
con=sqlite3.connect('PATH-TO-OMNIROUTE-SQLITE')
cur=con.cursor()
cur.execute("PRAGMA table_info(combos)")
cur.execute("SELECT id,name FROM combos ORDER BY name")
cur.execute("SELECT name,key,catalog_scope,allowed_combos FROM api_keys")
cur.execute("SELECT provider,model_id FROM model_capabilities LIMIT 20")
```

## Scope / Catalog Checks

- `hermest` (`scope=combos`) → `GET /v1/models` returns `AUTO` + 45 `auto/*` = 46. `9r/opencodes` is NOT in this scope and errors 400 on selection; `hermest` needs `AUTO`/`auto/*` as picker entries.
- `CLIPPER`/`key` (`scope=all`) → ~7289 with prefix mix `omni`, `no-think`, `openrouter`, `9r`, etc.
- Probe both `127.0.0.1:20128` and `192.168.1.111:20128`; the latter bypasses localhost timeouts observed with `hermest`.
- Stale cache: `endpoint_model_metadata.json` entry for `https://omni.DOMAIN-NENDI-WEB-ID/v1` can show 12k while live tunnel is blocked (1010).

## 9router-mibp DB (`/root/.9router/db/data.sqlite`)

Next.js app (WAL mode). No `sqlite3` binary — use Python `sqlite3`. Schema differs from OmniRoute.

- `apiKeys` — `id`, `key` (`sk-*`), `name` (e.g. `Default Key`), `machineId`, `isActive`, `createdAt`. Hermes `OPENAI_API_KEY` equals the `Default Key`.
- `combos` — `id`, `name` (e.g. `opencos`), `kind`, `models` (JSON-array string like `["oc/muse-spark-1.2-contributor-free", ...]`), `createdAt`, `updatedAt`.
- `kv` (`scope,key,value`) — `scope='disabledModels'` holds `key=<provider prefix>` → `value=JSON array modelId` filtered by `buildModelsList` before `GET /v1/models`; `scope` values also include `auth`, `customModels:*`, `providerNodes`. Current live after this session: 87 models (23 omop + 22 kios + 24 ox + 7 oc + 7 qd + 4 others), 10 combos (`kios-fast` 18, `kios-big` 4, `kios-mix` 22, `ox-fast` 12, `ox-big` 12, `ox-mix` 24, `omop-fast` 4, `omop-big` 7, `opencos` 7, `Gemini` 3). Empty `disabledModels` = all 87 visible (user preference); 19 omop disabled = 68 live.
- `providerConnections` (2 active) — `openai-compatible-chat-c7d…` (ox) and `259be099…` (kios `https://kiosapi.com/v1`, apiKey masked `sk-nPu...xX1N` — proxy via 9router `Default Key`), `providerNodes` prefix `ox`/`kios`/`omop`/`oc`.
- `proxyPools`, `settings`, `usageDaily`, `usageHistory` — app state; not needed for picker diagnosis.

```python
import sqlite3
con=sqlite3.connect('/root/.9router/db/data.sqlite')
cur=con.cursor()
cur.execute("SELECT sql FROM sqlite_master WHERE name='combos'")
cur.execute("SELECT id,name,models FROM combos")
cur.execute("SELECT id,name,key FROM apiKeys")
```
