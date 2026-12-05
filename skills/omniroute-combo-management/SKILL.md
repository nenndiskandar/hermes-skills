---
name: omniroute-combo-management
description: Edit OmniRoute combos via API and pause cron reorder jobs.
version: 0.2.0
author: USER, Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [omniroute, combo, cron, api]
    related_skills: []
---

# OmniRoute Combo Management Skill

Use when managing OmniRoute combos via API: reading combo/model lists, PUT/POST combo payloads, pausing cron reorder jobs, and removing dead provider connections.

## When to Use

- User wants to change which models belong to a combo (e.g. make `anti-error` use real local model IDs).
- A cron reorder job keeps overwriting manual combo edits → pause it first.
- A provider connection is dead (VM removed, key rotated) → disable or delete it.
- Need to list all combos and their model counts.

Don't use for: writing Telegram report scripts, or managing systemd services. (Probing IS in scope: see `references/cron-watchdog.md`.)

## Pitfalls (each cost real debugging time)

1. **`providerId: \"auto\"` inside a combo always fails with 503 `ALL_TARGETS_SKIPPED`.** `auto` is a virtual namespace, not a real connection, so the pre-dispatch filter drops every target before a single request is dispatched. A combo entry needs the model's REAL providerId — e.g. model `kiro/glm-5` with providerId `kiro`.
2. **The 503 is a routing-config bug, not a dead model.** Before declaring a family dead, re-probe the same model under a concrete providerId: `auto/glm` with providerId `auto` → 503, with providerId `kiro` → 200. Diagnostic shape: `{poolSize: N, attempted: 0, excluded: [], skippedTargets[].reason: \"availability\"}` = config problem; `attempted > 0` = actual upstream failure.
3. **Probe before PUT, never trust the catalog.** `/v1/models` lists models whose upstream is down (530 on hit). Send a real `POST /v1/chat/completions` with `max_tokens: 8` per candidate and keep only 200s.
4. **Keep one healthy model per family, not all of them.** Every combo entry is a failover target; family-level variety (glm/gemini/deepseek/qwen/claude/minimax/mimo/gemma/llama/kimi/gpt) gives coverage that 31 near-duplicate variants of one node do not.
5. **Never PUT a 0-model list.** If probing returns nothing, abort and leave the old combo intact — a 0-model PUT either 400s or, worse, leaves the combo unroutable.
6. **PUT only when the list actually changed** (compare against a JSON state file). Unconditional PUTs every 5 minutes make the combo flap and spam the report channel.
7. **User wants the report as a native rich-message table**, not a Markdown pipe table and not HTML `<b>` text: `from tg_rich import send_rich_report` (`/root/.hermes/scripts/tg_rich.py`) with `send_rich_report(heading, header, rows, footer=...)`. Every cell is wrapped in `<pre>` so it renders monospaced and horizontally scrollable.
8. **Silent watchdog runs are normal.** In `no-agent` cron mode, if the model list has not changed since the last run, the script exits 0 silently (no PUT, no Telegram message). The cron execution log will show `Status: silent (empty output)` — this is expected behavior, not a failure.

Reference implementation of the recurring-probe watchdog: `references/cron-watchdog.md`.

## Rules

1. **API key:** read `OMNIROUTE_API_KEY` from `PATH-TO-OMNIROUTE-ENV`. Base URL `http://127.0.0.1:20128`. Header: `Authorization: Bearer <KEY>` + `Content-Type: application/json`.
2. **List combos:** `GET /api/combos`. Response has `combos` array; each entry has `name`, `id`, `strategy`, `models` (array of `{model, id, kind, providerId, weight}`).
3. **PUT combo payload:** always include `name`, `strategy`, and `models`. Each model entry MUST have `id`, `kind`, `model`, `providerId`, `weight`. Missing `kind`/`providerId` → `COMBO_002`. Empty `models` array → 400.
4. **Dedupe models:** collapse duplicate `model` strings before PUT; keep one entry per model.
5. **Never PUT empty models:** if the computed model list is empty (catalog read failed, all nodes down), abort and leave the old combo untouched. A 0-model PUT always returns 400.
6. **Guard catalog:** check `GET /v1/models` is non-empty before rebuilding a combo from catalog. Empty catalog = abort, do not PUT.
7. **Pause cron before manual PUT:** if a cron job reorders the same combo, pause it with `hermes cron pause <job-id>` before manual edits, so it does not overwrite your work on the next tick.
8. **Resume cron after done:** `hermes cron resume <job-id>` when manual edits are finished and the combo is stable.
9. **Remove dead connections:** `PATCH /api/providers/<id>` with `{\"isActive\": false}` to disable, `DELETE /api/providers/<id>` to remove permanently. Verify with `GET /api/providers` afterward.
10. **SSH VM check:** VMs live at `ssh.instabox.sh:2222`, users `ibssh_REDACTED`. ConnectTimeout 8s, BatchMode yes, StrictHostKeyChecking no. `Permission denied (publickey)` = key dead, not VM down.

## Pitfalls

- Do not PUT a combo with model entries missing `kind`/`providerId`/weight — OmniRoute rejects with `COMBO_002` even if the same payload was previously accepted as a GET response.
- **After a successful PUT, always re-GET to verify.** A PUT can return 200 yet silently drop entries if the payload was built from a stale GET (combo version drift). Re-fetch `/api/combos`, diff the model list, and re-PUT if entries vanished. This happened twice while adding `apinex/free/*` to `anti-error`: first PUT reported 200/120 models, but the stored combo stayed at 110 with zero apinex entries; only the second PUT (built from a fresh GET) stuck.
- Do not rebuild a combo from an empty `/v1/models` catalog — produces 0 models → 400 → cron failure loop.
- Do not edit a combo while its cron reorder job is active — the cron will overwrite manual changes within its next interval (5m/60m depending on job).
- `Permission denied` on SSH to a VM does not mean the VM is offline; it means the injected public key is missing/rotated on that VM. Check uptime separately or treat as key issue.
- **Never use `auto/*` model names with `providerId: \"auto\"` in a combo payload.** `auto` is a virtual namespace, not a real provider connection. The combo POST returns 201 and GET shows the models, but every dispatch returns 503 `ALL_TARGETS_SKIPPED` — the pre-dispatch filter drops all entries because there is no real connection behind `providerId: \"auto\"`. Always use real model IDs (e.g. `kiro/glm-5`) with the matching real `providerId` (e.g. `kiro`). Cross-check via `GET /api/providers` → `provider` field.
- Models listed under `owned_by: \"combo\"` in `/v1/models` (e.g. `auto/glm`, `auto/gemini`) are virtual router aliases. They work as direct model names in `/v1/chat/completions` but cannot be used as entries inside a combo payload — use real node model IDs instead.
- To verify a model entry before bulk PUT: create a single-model test combo with that `model`+`providerId` pair and POST to `/v1/chat/completions`. 503 ALL_TARGETS_SKIPPED = wrong providerId. 200 = safe to include. Delete the test combo after.
- **Do not spam Telegram with identical status reports every 5 minutes.** A watchdog cron job must diff the newly probed working model list against a persistent local JSON state file (`~/.hermes/state/<name>.json`). If the list has not changed, the script must exit 0 quietly without sending any Telegram message. Only send a Telegram report when the active model list actually changes (models added/removed).

## Combo maintenance recipes

**Filter combo by context length (e.g. drop models < 1M):**
1. `GET /v1/models` → build `{id: context_length}` map.
2. `GET /api/combos` → split models into kept/removed using the map; look up bare name too when the combo id is prefixed (`apinex/free/x` → also try `free/x`).
3. PUT only the kept array (same `name`+`strategy`), then re-GET to verify count.

**Reorder combo (by benchmark score or by family):**
1. Fetch combo, reorder the `models` array (sort by score, or partition by family substring — e.g. move all `gemini`/`agy` entries to the end), then reassign sequential ids (`anti-error-model-N`) before PUT. Do not reuse old ids.
2. PUT `{name, strategy, models}`, then re-GET and print first/last entries to confirm the order stuck.
3. Benchmark source for scoring: livebench.ai overall leaderboard — map combo model names to leaderboard entries, default unknown models to a low score.

**Test a combo end-to-end:**
1. `POST /v1/chat/completions` with `model: "<combo-name>"` — the response's `model` field shows which underlying model answered.
2. Failover chain evidence: `SELECT timestamp, requested_model, model, provider, status, substr(error_summary,1,120) FROM call_logs ORDER BY timestamp DESC LIMIT 20` in storage.sqlite — shows the 429/503 attempts before the 200 that succeeded.

**Combo maxRetries:** default is `maxRetries: 2`, `retryDelay: 1000ms` (schema `shared/validation/schemas/combo.ts` → `comboRuntimeConfigSchema`, range 0–10). The combo data JSON does not carry it unless explicitly set; priority strategy still failovers through every model in the chain regardless.

**Delete a provider entirely (node + connection):** the API route may not cover it; direct sqlite on `PATH-TO-OMNIROUTE-SQLITE` works:
```sql
DELETE FROM provider_connections WHERE id='<connection-id>';
DELETE FROM provider_nodes WHERE id='<node-provider-id>';
DELETE FROM seen_models WHERE provider LIKE '%<name>%';
DELETE FROM call_logs WHERE provider LIKE '%<name>%';
```
Then `systemctl restart omniroute`. Verify with SELECTs returning empty. Note: `provider_connections.provider` must be the NODE id (`openai-compatible-chat-<name>`), not the connection id (`openai-compatible-connection-<name>`) — a mismatch makes the connection unroutable; fix with an UPDATE + restart.

## Report style (user preference)

- When the user asks for a combo/model list, output the FULL table inline in chat (No | Model ID), not a summary like "112 models, all active" — a summary answer to a list request was called out as useless.
- Long lists are fine as Markdown pipe tables; the Telegram client renders them.

## Cron job IDs
These three jobs were deleted; the `anti-error` combo is now static (no reorder job):
- ~~Combo Anti Error Check~~ `ef6b386dc49c` — deleted
- ~~Combo health omniroute~~ `751cca53a820` — deleted
- ~~Provider status~~ `d6065ddc2205` — deleted

If a new reorder job is created for `anti-error`, pause it before any manual combo edit.

## References
- `scripts/vm-status-check.py` — the anti-error watchdog script located at `/root/.hermes/scripts/vm-status-check.py`
