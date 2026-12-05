---
name: omniroute-key-acquisition
description: "Use when automating OmniRoute API key acquisition."
version: 1.1.0
author: Hermes Agent + USER
platforms: [linux]
metadata:
  hermes:
    tags: [omniroute, gateway, keys]
---

# OmniRoute Key Acquisition

## When to Use

Use when automating API key acquisition and installation into OmniRoute for providers like Cohere, Mistral, Dahl, and Pollinations.

## Key Operational Rules

2. **Instabox / Self-hosted Ollama (openai-compatible-chat)**:
   - Ollama serves OpenAI-compatible endpoints at `<base_url>/v1/chat/completions` and `<base_url>/v1/models`.
   - Requires inserting into TWO tables: `provider_connections` AND `provider_nodes`.
   - Connection row: use the URL as `api_key` field (no bearer token needed). Example insert:
     ```sql
     NOW=$(date -u +%Y-%m-%dT%H:%M:%SZ)
     UUID=$(python3 -c "import uuid; print(str(uuid.uuid4()))")
     sqlite3 PATH-TO-OMNIROUTE-SQLITE \
       "INSERT INTO provider_connections (id, provider, auth_type, name, is_active, api_key, test_status, created_at, updated_at, display_name) \
        VALUES ('\''$UUID'\'', '\''openai-compatible-chat'\'', '\''bearer'\'', '\''Instabox-Ollama'\'', 1, '\''http://<IP>:<port>/v1'\'', '\''untested'\'', '\''$NOW'\'', '\''$NOW'\'', '\''Instabox Ollama'\'');"
     ```
   - Node row: requires a separate id (use Python UUID or `lower(hex(randomblob(4)))||...`). Insert with:
     ```sql
     sqlite3 PATH-TO-OMNIROUTE-SQLITE \
       "INSERT INTO provider_nodes (id, type, name, prefix, api_type, base_url, chat_path, models_path, created_at, updated_at) \
        VALUES (lower(hex(randomblob(4)))||'-'||lower(hex(randomblob(2)))||'-'||lower(hex(randomblob(2)))||'-'||lower(hex(randomblob(2)))||'-'||lower(hex(randomblob(6))), \
        '\''openai-compatible-chat'\'', '\''Instabox-Ollama'\'', '\''instabox'\'', '\''chat'\'', '\''http://<IP>:<port>/v1'\'', '\''/chat/completions'\'', '\''/models'\'', datetime('\''now'\''), datetime('\''now'\''));"
     ```
   - Then test with the API key from the `OMOP` connection: `curl -X POST http://127.0.0.1:20128/v1/chat/completions -H "Authorization: Bearer $(sqlite3 PATH-TO-OMNIROUTE-SQLITE "SELECT api_key FROM provider_connections WHERE name='OMOP' LIMIT 1;")" -d '{"model":"instabox/phi3:mini","messages":[{"role":"user","content":"hi"}],"max_tokens":10}'`
   - **Instabox specifics**: SSH on port 2222. Public IP resolved via `curl -s4 ifconfig.me` from the Instabox shell. Ollama Docker container mounts `/data/home/ollama:/root/.ollama` (model storage on the 20GB /data partition to avoid filling the 16GB root). Ollama runs on port 11434 inside the container, bound to `0.0.0.0` (publicly accessible — firewall or cloudflared tunnel recommended).

3. **Pollinations (keyless) is the exception**: it does NOT use SQLite insertion.
   - **Always test the connection after insertion**: POST `/api/providers/<id>/test` and one real `POST /v1/chat/completions` with the `prefix/model` id — the test endpoint returns `valid:true` even when real completions are refused upstream.
2. **Cron Cadence**:
   - Schedule automated sweeps as Hermes cron jobs at `0 * * * *` (hourly), delivering to Telegram topic `telegram:TG-GROUP-ID:6321`.
3. **Telegram Reporting**:
   - Always include the raw acquired key, connection ID, test status, and latency in the Telegram block-formatted report.
   - **Format**: raw block-per-provider output (not parsed tables). Each provider's block must contain: `key=`, `install=OK | conn=... | test=... | ...ms | chat=(...)`.
   - **Block format per provider** (no monospace table, no markdown table — just raw text blocks separated by blank lines).
4. **Wrapper Script** (`/root/.hermes/scripts/cron-auto-acquire.py`):
   - Must read `provider-keys.json` and extract the **latest key** per provider (entries are `cohere`, `cohere_<ts>`, `mistral`, `mistral_<ts>`, etc. — sort by key name, take the last).
   - Run each provider script with `--key <key> --no-telegram`, then print raw stdout. Do NOT parse or reformat the output.