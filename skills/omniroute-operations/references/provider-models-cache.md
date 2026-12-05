## Fix: Stale `provider_models_cache.json` (Telegram Shows Fewer Than Live)

When live `curl http://127.0.0.1:20127/v1/models` shows new combos but Telegram `/model` does not, or a second `custom_providers` entry (e.g. `OMNIroute` on `:20128`) is invisible:

1. Confirm live per gateway with its correct auth — both `:20127` and `:20128` need a bearer key now (keyless `:20127` → `401 Missing API key`):
   ```bash
   LK=$(python3 -c "import sqlite3;print(sqlite3.connect('/root/.9router/db/data.sqlite').execute('SELECT key FROM apiKeys WHERE isActive=1 LIMIT 1').fetchone()[0])")
   curl -s http://127.0.0.1:20127/v1/models -H "Authorization: Bearer $LK" | python3 -c "import json,sys; ids=[m['id'] for m in json.load(sys.stdin)['data']]; print(len(ids), ids)"
   K=$(grep -oP '(?<=OMNIROUTE_API_KEY=).*' /root/.hermes/.env); curl -s http://127.0.0.1:20128/v1/models -H "Authorization: Bearer $K" | python3 -c "import json,sys; print(len(json.load(sys.stdin)['data']))"
   ```
2. Check cache keys: `cat ~/.hermes/provider_models_cache.json | python3 -c "import json; j=json.load(open('/root/.hermes/provider_models_cache.json')); [print(k, len(v['models']), v.get('fp','')[:8]) for k,v in j.items() if '9router' in k or '20127' in k or 'omniroute' in k.lower() or '20128' in k or k=='custom:9router']"` — stale fingerprint has old `at` and fewer models; a missing key for the non-current provider (e.g. no `custom:http://127.0.0.1:20128/v1#<fp>`) explains a vanished OMNIroute row.
3. **Refresh by writing the cache directly with stdlib Python — the reliable path.** No Hermes imports, no venv dependency, works from `execute_code`. Probe both gateways and write BOTH key shapes (`custom:<name>` and `custom:<base_url>#<fp>`) because the picker reads whichever matches the current config form:
   ```python
   import json, urllib.request, hashlib, time

   cache_path = "/root/.hermes/provider_models_cache.json"
   now = int(time.time())
   try:
       cache = json.load(open(cache_path))
   except Exception:
       cache = {}

   def store(name, base, models):
       fp = hashlib.blake2b(json.dumps(models, sort_keys=True).encode(), digest_size=16).hexdigest()[:16]
       entry = {"models": models, "fp": fp, "at": now, "ttl": 3600}
       cache[f"custom:{name}"] = dict(entry)
       cache[f"custom:{base}#{fp}"] = dict(entry)

   with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:20127/v1/models"), timeout=10) as r:
       store("9router", "http://127.0.0.1:20127/v1", [m["id"] for m in json.loads(r.read()).get("data", [])])

   env = dict(l.strip().split("=", 1) for l in open("/root/.hermes/.env") if "=" in l and not l.startswith("#"))
   req = urllib.request.Request("http://127.0.0.1:20128/v1/models", headers={"Authorization": f"Bearer {env.get('OMNIROUTE_API_KEY','')}"})
   with urllib.request.urlopen(req, timeout=15) as r:
       store("omniroute", "http://127.0.0.1:20128/v1", [m["id"] for m in json.loads(r.read()).get("data", [])])

   json.dump(cache, open(cache_path, "w"), indent=2)
   ```
   Report the resulting per-gateway counts (they drift as combos/upstreams change) — the picker picks them up on the next `/model` with no gateway restart. Clearing the file (`echo "{}" > ~/.hermes/provider_models_cache.json`) and running `/model --refresh` in Telegram is the user-driven equivalent.

4. Alternative — warm through Hermes' own discovery, which needs the **installs venv** plus `PYTHONPATH=/root/.hermes/hermes-agent` (bare `python3` lacks `ruamel.yaml`). If importing `hermes_cli` outside the gateway raises `ModuleNotFoundError: No module named 'ruamel'` or the launcher wrapper errors with `ImportError: No module named __main__`, stop fighting it and use the stdlib recipe in step 3:
   ```bash
   VENV=$(ls /root/.hermes/installs/*/environments/*/venv/bin/python | head -1)
   PYTHONPATH=/root/.hermes/hermes-agent $VENV << 'PY'
   from hermes_cli.model_switch_providers import list_authenticated_providers
   from hermes_cli.config import load_config, get_compatible_custom_providers
   from gateway.run import _load_gateway_config
   gcfg=_load_gateway_config()
   cp=get_compatible_custom_providers(gcfg)
   m=gcfg.get('model', {})
   rows=list_authenticated_providers(current_provider=m.get('provider',''), current_base_url=m.get('base_url',''), custom_providers=cp, max_models=50, non_blocking_catalogs=False, probe_custom_providers=True)
   print([(r['slug'], r['total_models']) for r in rows])
   PY
   ```
   This warms **all** `custom_providers` endpoints at once (the picker path `list_picker_providers(non_blocking=True, probe_current_custom_provider=True)` only warms the current one). Alternative single-provider warm: `provider_model_ids("custom:9router", force_refresh=True)` etc., then `_store_cache_entry` — same venv+PYTHONPATH requirement. Or simply delete stale keys and run `/model --refresh` in Telegram (`non_blocking=False` + `clear_provider_models_cache()` + live fetch).
5. Verify: `provider_models_cache.json` now shows a populated entry for each live provider (historically `custom:9router` ~87 including `kios-fast`/`kios-big`/`kios-mix`, and `custom:http://127.0.0.1:20128/v1#<fp>` / `custom:omniroute` with the OMNIroute combos). Check with the exact Telegram picker simulation:
   ```bash
   PYTHONPATH=/root/.hermes/hermes-agent $VENV << 'PY'
   from hermes_cli.model_switch_providers import list_picker_providers
   from hermes_cli.config import load_config, get_compatible_custom_providers
   from gateway.run import _load_gateway_config
   gcfg=_load_gateway_config(); cp=get_compatible_custom_providers(gcfg); m=gcfg.get('model', {})
   rows=list_picker_providers(current_provider=m.get('provider',''), current_base_url=m.get('base_url',''), custom_providers=cp, max_models=50, non_blocking_catalogs=True, probe_custom_providers=False, probe_current_custom_provider=True)
   print([(r['slug'], r['total_models']) for r in rows])
   PY
   ```
   Counts drift — read them from the run rather than expecting a fixed number, and note the row set follows `custom_providers` (currently `omniroute` only, since 9router-mibp was dropped from it) plus whatever non-custom providers are enabled. Gateway in-memory cache is busted by the disk write; no `hermes gateway restart` needed (blocked inside gateway).

Pitfall when checking the cache: `fp` is a string in current entries but older/other entries may carry a float `at`-style value — guard each field (`str(v.get('fp',''))[:8]`, `str(v.get('at',''))[:10]`) instead of slicing directly, or the whole inspection script dies on `'float' object is not subscriptable` and you learn nothing.

Telegram formatting pitfall: do not send markdown tables — Telegram renders them as broken text. For combo summaries, plain bullets are fine. For a **model/provider catalog dump** the user wants fenced code blocks, not bullets: one block per provider, header line `== PREFIX (n) ==`, ids numbered, at most two columns inside the block to halve the scroll. Prose bullets get answered with "pakein quote dong" / "kasih quote per provider" — the ask is literally per-provider code blocks, so build the message that way on the first try instead of escalating from bullets. Long catalogs also go out as `MEDIA:/path.txt`.
