# Combo CRUD & Model Sync via OmniRoute HTTP API

OmniRoute has no CLI for combos on this host — drive them over the REST API on
`http://127.0.0.1:20128`. Auth header: `Authorization: Bearer $OMNIROUTE_API_KEY`
(value lives in `PATH-TO-OMNIROUTE-ENV`; the service default is `test123`).

## Endpoints

| Purpose | Call |
|---|---|
| List combos | `GET /api/combos` -> `{total, combos:[{id,name,strategy,models:[...]}]}` |
| Create combo | `POST /api/combos` -> `201` |
| Update combo | `PUT /api/combos/<comboId>` -> `200` (replaces the whole model list) |
| List provider nodes | `GET /api/provider-nodes` |
| Model catalog | `GET /v1/models` (OpenAI shape; `id` = `<prefix>/<model>`) |
| Re-sync one provider | `POST /api/providers/<providerConnectionId>/sync-models` |

`PUT` takes the same body as `POST` and is a full replacement — always send the
complete desired model list plus `name` and `strategy`, never a partial patch.

`GET /api/combos/<id>` returns the single entry (same shape as one element of the
list) — use it as the read-modify-write source, dump it to
`/root/.hermes/state/<combo>-backup.json` first, mutate `models`, `PUT` the whole
object back, then re-read to confirm the order actually changed. Reordering a
priority combo is just this: `models = [m for m in models if not m['providerId'].startswith('agy')] + [agy entries]`
sends the deprioritised provider to the tail without touching any other field.

## Body shape

```json
{
  "name": "freepi",
  "strategy": "priority",
  "models": [
    {"id": "freepi-vm-1", "kind": "model", "model": "freepi-utama/deepseek-v4-flash",
     "providerId": "openai-compatible-chat-freepi-utama", "weight": 0}
  ]
}
```

- `id` per entry is arbitrary-but-unique within the combo (`<combo>-model-N` is fine).
- `strategy: "priority"` = first alive entry wins, which is what fallback chains want.
- `weight` is `0` for priority combos (only meaningful for weighted strategies).

## providerId is the connection/node id, not the prefix

`providerId` must be the provider id string. For native providers (`gemini`, `agy`)
it is literally the provider name. For openai-compatible nodes it is the full node id
`openai-compatible-chat-<uuid>` (VM nodes use readable ids such as
`openai-compatible-chat-freepi-utama`).

Resolve prefix -> providerId from sqlite, not by guessing:

```python
import sqlite3
con = sqlite3.connect('PATH-TO-OMNIROUTE-SQLITE')
nodes = {prefix: pid for pid, prefix in
         con.execute("SELECT id, prefix FROM provider_nodes").fetchall()}
```

In practice the POST/PUT combo body also resolves a **bare prefix** as
`providerId` (`freepi`, `bansos`, `kilo`, `gemini`, `agy`, and per-VM prefixes like
`freepi-utama` all worked and served calls) — use the prefix for a quick
purpose-combo build, and fall back to the full node id only if a combo fails to
route. Other endpoints are stricter: `sync-models` needs the connection id.

## Model sync (new upstream models not appearing in /v1/models)

`sync-models` wants the **provider_connections.id**, not the node id and not the
prefix:

```python
rows = con.execute("SELECT id, name, provider_specific_data "
                   "FROM provider_connections WHERE name LIKE '%FreePI%'").fetchall()
# then: POST /api/providers/<rows[0]['id']>/sync-models
```

The response reports `syncedModels`, `availableModelsCount`, and
`modelChanges{added,removed,updated}` — `added:0` plus a total equal to
`availableModelsCount` means nothing new upstream, not that sync failed.

## Re-auth / key rotation

`GET /api/providers/<id>/models` returns `{"error":"Connection not found"}` —
that path takes the connection id, so a prefix or node id there looks like a
broken provider. Prefer `/v1/models` for discovery.

## Nested combos (combo-ref) — supported, tested

A combo entry may be a reference to another combo instead of a model:

```json
{"kind": "combo-ref", "comboName": "kilo"}
```

The gateway expands nested refs recursively (bounded passes; unresolvable refs
advertise context 0 or are omitted). Verified live: a combo of
`[combo-ref kilo, combo-ref bint9]` advertises the nested min-ctx and serves
inference through the nested chain. A failed nested call reports
`Maximum combo retry limit reached` with a `poolSize` diagnostic — check the
MEMBER combos' health first (a 530/429 upstream on the referenced combo's
models produces this), it is not a nested-combo syntax problem.

Keep the `anti-error` guard combo FLAT (explicit model entries, one per
VM/prefix) — the user declined the nested restructure; combo-refs are for new
utility combos, not for rewriting anti-error.

## 9router combos are a DIFFERENT API — do not reuse this file's shapes

9router (Docker `:20127`, e.g. on VM-MAIN) has its own combo endpoint,
`POST /api/combos` with cookie auth, and its rules differ from OmniRoute's:

- `models` is a plain **array of strings** (`["freepi/deepseek-v4.1-flash",
  "bansos/beam-free"]`). The OmniRoute object shape (`{id, kind, model,
  providerId, weight}`) is accepted at create time but fails at routing with
  `500 {"error":{"message":"a.includes is not a function"}}` — always rewrite,
  never copy an OmniRoute combo body across.
- **The LAST entry in the array is the primary**; earlier entries are fallbacks
  (mirror image of OmniRoute's priority-first). Put the smartest alive model last.
- Auth for admin calls: login `POST /api/auth/login {password: INITIAL_PASSWORD}`
  and send `Cookie: auth_token=<tok>` manually (cookie jars don't retain it).
- Verify a combo the same way as OmniRoute (3-question ladder + check the
  `model` field of the response), but strip a trailing `data: [DONE]` from the
  non-stream body before `json.loads`.

Full recipe and pitfalls: the "Combo 9router (fallback chain)" section of the
`vm-credentials` skill.
