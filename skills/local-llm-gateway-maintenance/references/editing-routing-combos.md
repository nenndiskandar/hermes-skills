# Editing OmniRoute routing combos

Use when asked to reorder, extend, or otherwise change a combo (e.g. put a provider last in
`anti-error`). Combos are ordered fallback lists; with `strategy: "priority"` the array order **is**
the routing order, so "move X to the end" is a pure array reorder.

## 1. Back up before editing

Write the combo JSON as returned by the API to the scratch dir before the first `PUT`:
`/root/.hermes/cache/scratch/combo_<name>_backup.json`. Report that path — it is the revert handle.

## 2. Read and write through the API, never SQLite

`combos` table columns: `id`, `name`, `data` (JSON: `name`, `strategy`, `models[]`, `sortOrder`, `id`,
`updatedAt`, `version`), `sort_order`, `system_message`, `tool_filter_regex`,
`context_cache_protection`.

- `GET  /api/combos` — list; `GET /api/combos/<id>` — one combo.
- `PUT  /api/combos/<id>` with the **whole** combo object as the body — the only write path that works.
  `PATCH` is not supported; a partial body is not merged.
- Authenticate with a `manage`-scoped key decrypted in memory (see
  `references/inspecting-models-and-connections.md` §1). Never write the token to disk or echo it.

Model entries look like `{"id":"anti-error-model-7","kind":"model","model":"PROVIDER-glm-5.3-flash",
"providerId":"openai-compatible-chat-…","weight":0}`. Identify the Google family by
`providerId` starting `agy`/`gemini` **or** `model` starting `agy/`/`gemini/` — checking only one of
the two misclassifies entries.

## 3. The cache-revert pitfall (verify persistence)

The daemon holds combos in memory and flushes that state back to the `combos` row. A `PUT` to a
*different* combo can therefore overwrite an earlier edit that has not been reloaded yet, and the row
(and `GET`) silently show the old order minutes later. Rules:

- After the `PUT`, re-`GET` the same combo and confirm the new order in the response.
- Re-`GET` again ~25 s later, and after any other combo write, before reporting success.
- If the order reverted, re-apply the same `PUT` and re-verify; do not switch to editing SQLite, and do
  not report the edit as done on the strength of the `200` alone.

## 5. Automated health sweep (cron-driven `anti-error`)

A cron script that keeps `anti-error` genuinely error-free must **rebuild** the model list, not
reorder the existing one. Reordering only permutes entries already present, so a healthy node that was
never in the combo stays out forever and the combo silently shrinks to whichever node happened to be
listed. Build from the catalog instead:

1. Read node state from `provider_connections` (`is_active`, `test_status`, `error_code`,
   `rate_limited_until`) as a cheap first filter.
2. Refresh the catalog with `GET /v1/models`; every item carries `context_length`, so context >1M can
   be tagged as a bonus tier — never as a quality signal (big-context models are usually the slowest).
3. **Prove liveness with a real request, not the DB.** `POST /v1/chat/completions` with
   `{"model": "<prefix>/<model>", "messages": [{"role": "user", "content": "hi"}],
   "max_tokens": 8}`. `test_status='active'` coexists happily with `error_code` 530/403 — the DB
   lies, the request does not. `/api/models/test` is not a usable probe: it 404s unless `providerId`
   is the node UUID from `/api/provider-nodes`, and it 404s on this install even then.
4. A node counts as ON only when its probe returned `choices`. Evict every other node's models from
   the combo **entirely** — a dead model that is merely demoted still absorbs the first request and
   its timeout, which is the error the combo exists to prevent. Cap models per node (~4) so the list
   does not explode.
5. Order nodes by probe latency (fastest first), then by health tier from `call_logs`; inside a node
   prefer the smallest context.
6. **Run the probes in a thread pool.** Serial probing of ~18 nodes at a 25 s timeout takes minutes
   and the user reads that as a hang; ~9 workers brings the same sweep to ~10 s.
7. Report ON nodes first in every table, and collapse the evicted set into one summary row instead of
   per-model noise. `PUT` the rebuilt list, then re-`GET` to confirm (§3).

## 4. Scope and standing rules

Change only the combo the user named. If a sibling combo has the same problem, say so and let the user
decide — applying it everywhere and then reverting is the failure mode (user corrected this once:
"Khusus anti-error saja" after a blanket Google-to-tail reorder of `ui`/`android` had to be undone).

Standing combo rule for `anti-error` (user-set, 2026-11-29): the Google family (AGY/Gemini) must stay
at the TAIL of the model list, because AGY cooldowns otherwise block every request at priority 1.
Current tail: `agy/claude-sonnet-4-6`, `agy/gemini-3.8-flash-tiered`; current head:
`freepi/glm-5.3-flash`, `freepi/deepseek-v4-flash`.

Report: strategy, total model count, the new first entries, the new last entries, and the backup path.
One short block, no diff dump.
