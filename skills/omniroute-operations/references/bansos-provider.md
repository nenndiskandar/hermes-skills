---
title: Bansos Provider & bansos-router Integration
---

## Bansos Provider Overview

**bansos** is a free-tier LLM provider aggregator exposed via the **bansos-router** project (GitHub: `USER/bansos-router`). It provides 30+ free models across multiple upstream sources.

### Current Configuration on This Host

- **OmniRoute provider key**: `bansos-big` (set in `PATH-TO-OMNIROUTE-ENV` as `OMNIROUTE_MODEL_PROVIDER=bansos-big`)
- **Primary model used**: `bansos/deepseek-v4.1-flash-free` — DeepSeek V4.1 Flash Free (200K context, 32K output)
- **OmniRoute port**: 20128
- **API key**: `test123` (from `OMNIROUTE_API_KEY` in server.env)

### bansos-router Repository Status

- **Repo**: https://github.com/USER/bansos-router
- **Last update**: Nov 6, 2026 — "bump dependencies" commit `415d1f67266b7a3802293577b1ad1052c4227724`
- **Models catalog**: Available at `https://raw.githubusercontent.com/USER/bansos-router/models.json` (updated every 6 hours via GitHub Actions)
- **Documentation**: https://ihsan-ramadhan.github.io/bansos-router/

### Available Bansos Models (from models.json)

| Model ID | Provider | Context | Max Output | Notes |
|----------|----------|---------|------------|-------|
| `bansos/deepseek-v4.1-flash-free` | bansos | 200K | 32K | **Primary model**, reasoning + tool calling |
| `bansos/glm-5.3-flash-free` | bansos | 200K | 32K | GLM-5.3 Flash, vision + reasoning |
| `bansos/big-pickle` | bansos | 200K | 32K | Big Pickle model |
| `bansos/liquid/lfm-3-1.7b:free` | bansos | 262K | 10K | LiquidAI LFM3-1.7B |
| `bansos/apodex/apodex-1.1-mini:free` | bansos | 262K | 10K | Apodex 1.1 Mini |
| `bansos/cohere/north-mini-code:free` | bansos | 256K | 64K | North Mini Code |
| `bansos/particle-ai/particle-1:free` | bansos | 1M | 10K | Particle-1 |

All bansos models support tool calling and reasoning. Context lengths range 200K–1M tokens.

### Checking for bansos-router Updates

```bash
# Check latest commit on main branch
curl -s https://api.github.com/repos/USER/bansos-router/commits/main | jq -r '.commit.author.date, .commit.message'

# Fetch latest models catalog
curl -s https://raw.githubusercontent.com/USER/bansos-router/models.json | jq '.data[] | select(.owned_by=="bansos") | {id: .id, name: .name, context: .context_length, output: .max_output_tokens}'
```

### Adding/Updating Bansos Models in OmniRoute

Bansos models are auto-synced when the `bansos-big` provider connection/node is configured in OmniRoute SQLite. To verify:

```bash
# Check provider nodes
sqlite3 PATH-TO-OMNIROUTE-SQLITE "SELECT id, name, prefix FROM provider_nodes WHERE prefix='bansos';"

# Check models visible to gateway
curl -s -H "Authorization: Bearer test123" http://127.0.0.1:20128/v1/models | jq '.data[] | select(.owned_by=="bansos") | .id'
```

### Pitfall: Bansos Model IDs in Combos

When adding bansos models to combos (e.g., `anti-error`), use the **full model ID** as shown in `/v1/models`:
- `bansos/deepseek-v4.1-flash-free` ✅
- `bansos/glm-5.3-flash-free` ✅
- NOT `deepseek-v4.1-flash-free` (missing prefix)

The `providerId` in combo JSON should match the node ID from `provider_nodes` (typically `bansos-node-1` or similar).

### Monitoring Bansos Model Health

Include bansos models in combo health sweeps:
```bash
# Test primary bansos model
curl -s -X POST http://127.0.0.1:20128/v1/chat/completions \
  -H "Authorization: Bearer test123" \
  -H "Content-Type: application/json" \
  -d '{"model":"bansos/deepseek-v4.1-flash-free","messages":[{"role":"user","content":"test"}],"max_tokens":10}'
```

Expected: `200 OK` with completion. `429` = upstream rate limit (normal for free tier), `timeout` = upstream latency.

---

*Last verified: Nov 13, 2026 — bansos-router commit 415d1f6 (Nov 6, 2026), OmniRoute v3.8.53*