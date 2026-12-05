# Hiding models per provider, and probing models without false negatives

## Two model catalog endpoints, two purposes

- `GET /v1/models` — everything registered, including paywalled/premium entries
  (500+ ids on this host). This is what combo builders and clients can reach.
- `GET /api/models` — the curated UI list (a few dozen). A model absent here can
  still be callable by full id through `/v1/models`.

So "it isn't in the picker" does not mean "it can't be called", and vice versa.
When auditing exposure, always check `/v1/models`.

## Probe with a real token budget, or you will misjudge the model

A reasoning model answers `200` with `content: ""` when `max_tokens` is too small:
reasoning tokens are drawn from the same budget. Symptom: run with
`max_tokens: 16` and every DeepSeek/GLM-class model looks dead.

- Use `max_tokens: 300` (never below 200) for any health probe.
- Confirm the diagnosis from `usage.completion_tokens_details.reasoning_tokens`
  before blaming the combo or the provider. If reasoning ≈ completion, the budget
  was the problem, not the model.

## Probe sweeps: keep them short

Premium-wall hits cost 30–40 s each (OmniRoute waits out the error before
falling back), so a 15-call sweep over several providers runs for minutes.

- Probe **one canonical provider first** (e.g. `freepi-utama/<model>`) to
  classify a model, then fan out only over the ones that passed.
- Cap a sweep at ~6 calls; if a batch is still running when the answer is
  already known, kill it (`process_manage action=kill`) and report the partial
  result instead of waiting.

## Excluding a model without deleting it: `modelCompatOverrides`

There is no REST route for per-model visibility. The dashboard toggle writes to
SQLite directly, and so must you.

Table: `key_value` in `PATH-TO-OMNIROUTE-SQLITE`

- `namespace = 'modelCompatOverrides'`
- `key` = provider *node* id, e.g. `openai-compatible-chat-freepi-utama`
  (from `provider_nodes.id`, **not** the connection uuid)
- `value` = JSON array of entries; hide with `{"id": "<model>", "isHidden": true}`

```python
# read-modify-write, preserving other flags on the same entry
r = c.execute("select value from key_value where namespace='modelCompatOverrides' and key=?", (prov,)).fetchone()
idx = {e['id']: e for e in json.loads(r[0])} if r and r[0] else {}
for m in targets:
    e = idx.get(m, {'id': m}); e['isHidden'] = True; idx[m] = e
c.execute("insert or replace into key_value(namespace,key,value) values('modelCompatOverrides',?,?)",
          (prov, json.dumps(list(idx.values()))))
```

Rules:

1. `cp` the SQLite file to `storage.backup.<timestamp>.sqlite` first — writes go
   to the live DB the service is using.
2. Hide, don't delete: flapping the flag back is the undo, and deleting loses the
   other per-model overrides already stored in the same array.
3. Verify with `GET /v1/models`: total count drops by exactly the number hidden
   and the ids disappear; then call the surviving sibling model to prove the
   provider still serves.
4. Cache check: the count changing immediately confirms the read path is live;
   no service restart is needed.

## Don't reach for the global `hidePaidModels` switch

`settings.hidePaidModels` hides every model with `seen_models.is_free = 0`. That
flag also marks genuinely working free-tier models (e.g. `deepseek-v4.1-flash`,
agy Claude/Gemini aliases), so flipping it globally removes usable entries from
every combo picker. Use `modelCompatOverrides` for a targeted hide.

## Same upstream, different catalogs

Sibling VMs of one fleet can expose different model sets: the local bridge
(e.g. `freepi` -> `127.0.0.1:8787`) and the remote VMs each sync their own
catalog snapshot at different times. Before declaring a model "missing from the
fleet", compare live `GET <base>/v1/models` on each base URL — a model that was
retired upstream (`deepseek-v4-flash` superseded by `v4-pro`) will exist only on
VMs synced before the change, and a partial sync (registered << live) is the
usual cause of a provider looking empty.
