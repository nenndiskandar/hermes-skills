# Model Catalog Audit (`:20128` vs upstream)

Use when a provider in OmniRoute appears to have fewer models than its siblings, when a
model "disappears" from the picker, or before reporting counts per vendor/family.

## Rule of thumb

The registry inside OmniRoute is a **snapshot** of what each connection exposed at sync
time. Never answer "provider X has no model Y" from the registry alone — query the
connection's upstream `/models` and diff.

## Procedure

1. List connections with their upstream base URL (base URLs live inside
   `provider_specific_data`, not in a `base_url` column), plus last sync time:

   ```python
   import sqlite3, json
   c = sqlite3.connect('file:PATH-TO-OMNIROUTE-SQLITE?mode=ro', uri=True)
   cols = [r[1] for r in c.execute('pragma table_info(provider_connections)')]
   for r in c.execute("select * from provider_connections"):
       d = dict(zip(cols, r))
       try: psd = json.loads(d.get('provider_specific_data') or '{}')
       except Exception: psd = {}
       print(d['name'], '|', psd.get('baseUrl'), '| synced:', d.get('synced_models_at'))
   ```

2. Fetch each upstream live catalog with urllib (no shell pipeline needed):

   ```python
   import json, urllib.request
   ids = [m['id'] for m in json.load(urllib.request.urlopen(base + '/models', timeout=25))['data']]
   ```

   These free-gateway connections normally serve `/models` without a key; if it 401s, pass
the connection's `api_key` as `Authorization: Bearer`.

3. Get the registered list from the gateway (`:20128/v1/models`, key from
   `references/api-keys-and-auth.md`) and diff by suffix:

   ```python
   pushed  = {i.split('/', 1)[1] for i in reg_ids if i.startswith(prefix + '/')}
   missing = sorted(set(live_ids) - pushed)   # live but never registered
   stale   = sorted(pushed - set(live_ids))   # registered but gone upstream
   ```

4. Interpret the diff before acting:
   - `stale` non-empty → model removed upstream; drop it from combos.
   - `missing` large (e.g. 15 of 28 registered) → partial sync at last `synced_models_at`;
     a re-sync adds them, no combo edit needed.
   - `missing` covers a whole SKU whose *name family* is absent upstream (upstream serves
     `v4-pro`, sibling VMs still list `v4-flash`) → catalogs genuinely differ per
     deployment; other VMs keep the old SKU from an earlier snapshot. Do not invent it.

## Counting models for a report

Distinguish the three numbers explicitly or the user will misread them:

| Number | Definition |
|---|---|
| entries | every `provider/model` id, so one SKU on 5 VMs = 5 |
| unique | distinct model names regardless of provider |
| combos | `auto/<family>` and `combo/<name>` are single aliases, not model sets |

`auto/<family>` is stored in `key_value` as one `{"provider":..., "connectionId":...}`
pair — it routes to a connection and adds exactly 1 entry. Never count it as N models.

Grouping helper that works on these catalogs (family = vendor-ish substring of the name):
deepseek, glm, gemini, gemma, gpt, qwen, kimi, hy4/hunyuan, solar, ling/inkling, mimo,
particle, uncensored/abliterated/heretic, else alias or other.

## Why sibling VMs of the same product differ

Each deployment keeps its own catalog snapshot: the central bridge on `127.0.0.1:8787`
syncs on one date, remote VMs on others — so each holds whatever its own upstream listed
then. Divergence is expected, not evidence of a broken connection.
