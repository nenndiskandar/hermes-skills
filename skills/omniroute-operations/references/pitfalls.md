## Pitfalls

- Model-sweep pacing is a standing user rule: one request at a time, ~1s gap, never a burst. `--workers N` is allowed only behind a per-provider rate limiter, with the throttled provider (kios 12.5-13s) on its own lane. Build the sweep and stop there — do not run it or touch crontab until the user says go. Remedy for "bisa dipercepat?" is per-lane parallelism / retry queue / sampling, never removing the sleep. Recipe, two-lane design and measured 429 headroom per provider: `references/provider-model-sync.md`.
- Treat `custom_providers` and `model.providers` as distinct namespaces — OmniRoute under `model.providers` leaves `hermes config get custom_providers` empty and Hermes falls back to the stale tunnel URL.
- A `models: 9r/opencodes: {}` whitelist hides the 45 `auto/*` + `AUTO` entries `hermest` actually serves; expand the whitelist to surface combos.
- An invalid `9router_API_KEY` not present in `api_keys` yields 401 and misclassifies the endpoint as `ollama`.
- Read digit-leading env vars (e.g. `9router_API_KEY`) via `printenv 'NAME'` — bare `$NAME` or `${NAME:-...}` is a shell syntax error because identifiers cannot start with a digit.
- Split latency with `curl -w connect/starttransfer/total`: local connect ~0.2ms vs `/v1/models` starttransfer ~900ms isolates gateway work from network; an auth-failure reply in ~15ms proves reachability without measuring generation.
- The public `https://omni.DOMAIN-NENDI-WEB-ID/v1/models` without auth returns Cloudflare 1010, not a model list — do not probe it unauthenticated.
- `sqlite3` CLI is absent — always use `python3 -c "import sqlite3"` against `PATH-TO-OMNIROUTE-SQLITE` (WAL mode).
- `auto/best-*` and `auto/*:pro` names do not mean "strongest model" — the router scores quota/health/cost (measured: `auto/best-coding` and `auto/reasoning:pro` both resolved to `gemma-4-26b-a4b-it`). The gateway also exposes no benchmark/quality field, so "model paling pintar" must be answered from model class + `context_length`/`max_output_tokens` on the live sweep, never from router tiers. Details in `references/auto-combos.md`.
- **`Unknown built-in auto combo` for EVERY `auto/*` id is not a routing bug** — one malformed JSON row in `key_value` breaks all of them. The auto-combo virtual factory `JSON.parse`s every `customModels` row while building the candidate pool, so a single JS-object literal (unquoted keys, e.g. `[{id: X, name: Y}]` pasted into a provider's model editor) throws `SyntaxError: Expected property name or '}' in JSON at position 2` → materialization fails → the handler falls back to `Model 'auto/…' is not a valid combo or provider. Unknown built-in auto combo.` The SAME SyntaxError also surfaces as `<provider>: sync gagal -> {'error': "SyntaxError … position 2"}` in the provider-status cron log, which is the cheap tell. Diagnose (do not restart, do not touch the catalog):
  ```python
  import sqlite3, json
  con = sqlite3.connect('PATH-TO-OMNIROUTE-SQLITE')
  for ns, k, v in con.execute("SELECT namespace, key, value FROM key_value"):
      s = (v or '').strip()
      if s[:1] in '{[' and not s.startswith('[{') or (s.startswith('[') and ': ' in s[:40]):
          try: json.loads(s)
          except Exception as e: print(ns, k, e, s[:120])
  ```
  (In practice: `customModels` / `dahl` held `[{id: DeepSeek-V4-Flash-0731, name: …}]`.) Back the row up to `/root/.hermes/secure/`, `UPDATE key_value SET value=?` with the quoted-key JSON, `PRAGMA wal_checkpoint(TRUNCATE)`, then verify with a live `chat/completions` on `auto/deepseek` (no gateway restart needed — the row is re-read per request). Sibling rows show the expected shape: `[{..."source":"manual","apiFormat":"chat-completions","supportedEndpoints":["chat"]...}]`.
- `no-think/<provider>/<model>` is NOT a provider. OmniRoute synthesizes those ids in `open-sse/utils/noThinkingAlias.ts` ("same model, thinking forced off") for Claude-family models, because clients like Claude Code always attach a thinking block. When a `no-think/*` id 404s, its target model is gone — there is no `no-think` node or connection to fix in `/api/provider-nodes`.
- `GET /api/providers` returns `{connections:[...], total}`, not a bare array, and each row's `provider` field is a provider-**node** id (`openai-compatible-chat-<uuid>`). Names differ per layer — a connection can be `name: "main"` while its node is `KiosAPI`. Resolve `candidatePool` / `owned_by` ids against `GET /api/provider-nodes` (`{nodes:[...]}`), otherwise every custom upstream reports as `openai-compatible-chat-…`.
- Never `pkill -f <script>.py` inside a shell command that itself names that script: the pattern matches the shell's own command line and the SIGTERM kills the call before the rest of the command runs. Kill by PID (`pgrep -f 'python3 <script>'`), or stop the tracked background session.
- Deleting a combo from DB without pruning the same key from `custom_providers.models` leaves a picker option that errors on selection.
- Always back up combo `data` JSON to `/tmp` before `DELETE` — restores need exact `id`+`name`+`data`.
- Identify the gateway (OmniRoute `:20128` vs 9router-mibp `:20127`) from ports, processes, and `model.base_url` BEFORE editing — fixing the wrong gateway's config leaves the symptom untouched.
- Back up `/root/.hermes/config.yaml` and verify the line count after every edit — prefer `sed -i` line replacements over full-file rewrites, which can silently truncate the file and break all later reads.
- A mismatched `config.json` key (e.g. `sk-8ba...` on `:20128` versus the valid 9router `sk-02a...` on `:20127`) surfaces as LLM `401 Invalid API key` in clipper highlight fallback — keep `base_url` and `ai_providers.highlight_finder.api_key` pointed at the same valid 9router endpoint and probe with an OpenAI client `models.list` + `chat.completions` check before long YouTube downloads.
- A stale `lm-studio` entry in `local_endpoint_probes.json` misclassifies the 9router endpoint — delete the endpoint's probe entries (and abandoned-port keys in `provider_models_cache.json`) after switching gateways so the picker re-probes.
- Wire Auto-Clipper v3 `ai_providers` to 9router-mibp `http://localhost:20127/v1` with `model: opencos` — `config.example.json` and `config/config_manager.py:_get_default_ai_providers()` must both use `20127`, not `20128`; `20127` now also requires a bearer key (`Default Key`) — a keyless call returns `401 Missing API key` and silently disables `AIOrchestrator.chat_json`, so wire `api_key` to that same key and keep `base_url` on `20127`; the `model` value must be an id the live `GET /v1/models` actually serves, not a stale `opencos`.
- OmniRoute `203/EXEC` restart loop (`Failed to locate executable .../bin/omniroute`) means npm bin symlinks plus top-level `package.json` went missing from `.../lib/node_modules/omniroute/` while the staging copy `.../lib/node_modules/.omniroute-R9hw8POh/` survives — restore with `cp -a <staging>/package.json <staging>/README.md <staging>/LICENSE <staging>/THIRD_PARTY_NOTICES.md .../omniroute/` plus `ln -sfn ../lib/node_modules/omniroute/bin/omniroute.mjs .../bin/omniroute`, verify via `node .../bin/omniroute.mjs --version`, then `daemon-reload; reset-failed; start`.
- Combo-alias context overrides (`model_context_overrides` source `manual`) do NOT change `GET /v1/models` output for the alias itself (still reports ctx 0) — verify via DB row count plus a live `chat/completions` probe, never via the models listing.
- A `503 exceeded queue budget maxWaitMs` is provider queue saturation, not a code bug — back off, shrink parallelism/search budgets, and re-dispatch the failed unit later instead of retrying in a tight loop.
- KiosAPI returns `429 You have reached the request limit: maximum 5 requests in 1 minutes` on burst probes — do not benchmark it with ThreadPoolExecutor 6; use `contextWindow` grouping or sequential probes with ≥2.5s delay, and resolve its apiKey via the 9router `Default Key` proxy not the masked `providerConnections` value.
- npm global update of OmniRoute fails with `ENOTEMPTY: directory not empty, rename '.../lib/node_modules/omniroute' -> '.../lib/node_modules/.omniroute-XXXXXXXX'` when a leftover staging dir from a previous install blocks the rename — `rm -rf` the stale `.omniroute-*` sibling first, then reinstall. The `npm install` command may then hang past its timeout even though the package is fully swapped; verify with `omniroute --version` before assuming failure.
- OmniRoute maintenance: `storage.sqlite-wal` can grow to MBs — checkpoint with `sqlite3 PATH-TO-OMNIROUTE-SQLITE "PRAGMA wal_checkpoint(TRUNCATE);"` (`sqlite3` may need `apt-get install sqlite3`; otherwise use Python `con.execute("PRAGMA wal_checkpoint(TRUNCATE)")`). Memory limit is hardcoded at 512 MB — `OMNIROUTE_MEMORY_LIMIT_MB` is not a valid env var and changes nothing in `omniroute doctor`. Port 20128 is shared with 9router-mibp supervisor; do not switch OmniRoute to 20129 when user says to keep the port — verify with `ss -tlnp | grep 20128` and leave OmniRoute on 20128.
- OmniRoute database bloat (`storage.sqlite` reaching 50MB+): >70% of size is operational history and its B-tree indexes (`conversation_turn_nodes`, `job_runs`, `proxy_logs`, `quota_snapshots`, `call_logs`). The model catalog itself is only ~2-3% of size. Measure before answering — `dbstat` works on this file and gives a per-object breakdown, plus report the `-wal`/`-shm` siblings separately (WAL alone can be several MB until checkpointed):
  ```python
  con = sqlite3.connect('PATH-TO-OMNIROUTE-SQLITE')
  rows = con.execute("SELECT name, sum(pgsize) FROM dbstat GROUP BY name").fetchall()
  ```
  Group names into INDEX / chat history / logs+usage / catalog, and print row counts for the top tables so the cause is named, not guessed. Reclaim space by purging old history rows (>7-14d), running `VACUUM` (requires temporary lock), and truncating WAL with `PRAGMA wal_checkpoint(TRUNCATE)`.
- OmniRoute Model Exposure vs Upstream Sync: `syncedAvailableModels` in `key_value` stores raw models discovered from active provider connections (e.g. OMOP 27 models, Kios 17 models, iTera 29 models). However, `/v1/models` does NOT automatically expose custom OpenAI-compatible upstreams as individual model IDs unless they are registered in `customModels` or routed through Combos (`omop-fast`, `ox-fast`, `kios-fast`). Built-in providers (Gemini, Antigravity, AGY, APINEX) are directly exposed.
- Purging stale provider catalogs in OmniRoute: removing a retired provider (e.g. OpenRouter) requires deleting from both `model_capabilities` (`DELETE FROM model_capabilities WHERE provider = ?`) and `model_context_overrides` (`DELETE FROM model_context_overrides WHERE provider = ?`), plus clearing any compatibility entries in `key_value`. Follow with `PRAGMA wal_checkpoint(TRUNCATE)`.
- **`500 llama-server process has terminated: signal: killed` on an Ollama-backed node = RAM exhaustion from stacked loaded models, not a bad model.** Ollama defaults to keeping several models resident (`OLLAMA_MAX_LOADED_MODELS` unset), so switching models in a test loop piles them up (measured: two 3B + one 7B ≈ 7.3 GB on an 8 GB host) and the next load gets OOM-killed — the failure follows whichever model loads LAST, which is why it looks random. Fix at the container, not per request: "
  ```bash
  docker run -d --name ollama --restart unless-stopped -p 11434:11434 \
    -v /data/home/ollama:/root/.ollama \
    -e OLLAMA_HOST=0.0.0.0:11434 -e OLLAMA_MAX_LOADED_MODELS=1 \
    -e OLLAMA_KEEP_ALIVE=5m -e OLLAMA_NUM_PARALLEL=1 ollama/ollama:latest
  ```
  `MAX_LOADED_MODELS=1` makes each new model evict the previous one (RAM falls back between requests instead of climbing); the bind-mounted volume keeps every pulled model. Recreate with `docker rm -f` + `docker run` only after reading `docker inspect ollama --format '{{json .HostConfig.Binds}}'` — the model volume is the one field you must not lose. Prove the fix by firing all models back-to-back in ONE loop and printing `free -m` after each: loaded RAM must drop between them.
- **A model that answers but whose code is wrong is not "working" — read the generated code.** Bench a local model with one concrete programming prompt (e.g. "palindrome ignoring spaces/punctuation/case") and check the logic, not the presence of a code block: two 3B models hardcoded a 9-character punctuation list (so `"A man, a plan, a canal: Panama"` returned False, i.e. a wrong answer shipped with confidence), while `qwen2.5-coder:7b` used `re.sub(r'[^a-zA-Z0-9]', '', s)`. When the user asks "which model is good for coding", run the same prompt against each candidate and compare the actual function bodies before recommending.
- **"Context length 32768" from `ollama show` is the architecture ceiling, not the runtime window.** Default is 4096 (read `CONTEXT` in `ollama ps`); quoting the ceiling as the working context overstates capacity by 8x. Say both numbers and note that raising `num_ctx` on a CPU-only box costs KV-cache RAM and tokens/sec.
- **Combo fallback masks a dead head — verify the head model directly.** A combo answers `200` while its first model is OOM-killed, because `priority`/`fallback` silently advances to the next candidate; the reply's `model` field shows the survivor (`qwen25-3b:latest` when the combo head was `mistral-7b`). When testing "does model X work", call `instabox/X` directly, never through the combo. Ordering rule for such combos: put the 7B-class model LAST, since it cannot coexist with the smaller ones already resident.


## SinarCloud Duplicate Entry After Provider Delete

**Root cause**: When deleting SinarCloud provider via `name='SinarCloud'`, there may be TWO entries in `provider_connections`: one with `name='SinarCloud'` (no UUID, entry created as `sinar-cloud-1`) and another with a full UUID (e.g., `UUID-EXAMPLE`). Deleting only by name leaves the UUID row active, so models still appear in `/v1/models` and combos — causing the "malah error omniroute bro" situation where the provider appears deleted but models are still active.

**Fix — ALWAYS delete both entries**:

```bash
# 1. Delete provider connection by name
sqlite3 PATH-TO-OMNIROUTE-SQLITE "DELETE FROM provider_connections WHERE name='SinarCloud';"

# 2. Delete provider nodes with prefix or name matching
sqlite3 PATH-TO-OMNIROUTE-SQLITE "DELETE FROM provider_nodes WHERE prefix='sinar' OR name LIKE '%Sinar%';"

# 3. Verify: no SinarCloud models should remain
curl -s --max-time 5 http://127.0.0.1:20128/v1/models | python3 -c "import sys,json; d=json.load(sys.stdin); sinar=[m for m in d.get('data',[]) if 'sinar' in m.get('id','').lower()]; print(f'SinarCloud models remaining: {len(sinar)}')"
```

**Verification after delete**: `curl -s --max-time 5 http://127.0.0.1:20128/v1/models` should show 0 SinarCloud models. If models remain, check for duplicate UUID entries in `provider_connections` and `provider_nodes` and delete those too.

**This was the root cause of: "malah error omniroute bro" — provider appeared deleted but UUID sibling kept models alive.**
