---
name: instabox-ollama-operations
description: Use when managing Instabox VM Ollama models and tunnels.
version: 1.0.0
author: Hermes Agent + USER
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [instabox, ollama, ai, ssh, tunnel, devops]
---

# Instabox Ollama Operations

## When to Use

Any task managing the remote Instabox VM (`ssh instabox`, port 2222), Ollama container deployment, local model selection (tools-capable vs reasoning), memory eviction tuning (`OLLAMA_MAX_LOADED_MODELS=1`), OmniRoute integration via SSH tunnel, or porting a main-server Hermes cron watchdog to run on Instabox instead.

## Hermes cron jobs on Instabox (porting a watch dog from the main server)

Hermes already runs on Instabox under the `user` account with `HERMES_HOME=PATH-TO-HERMES` and its gateway ticker live — no new systemd unit is needed, a job created there just fires.

```bash
# always go through sudo -u user with HERMES_HOME set, otherwise you touch root's empty profile
ssh instabox "sudo -u user -H bash -lc 'export HERMES_HOME=PATH-TO-HERMES; hermes cron status; hermes cron list'"
```

- **Prefix every write with root-owned dir creation first**: `PATH-TO-HERMES/scripts` and `.../state` may not exist and `scp` lands as root — `sudo install -d -o user -g user -m 700 PATH-TO-HERMES/{scripts,state,secrets}` then `sudo install -o user -g user -m 755 /tmp/x.py PATH-TO-HERMES/scripts/x.py`, otherwise the job fails with permission denied on its state file.
- **`--deliver origin` is meaningless from an SSH shell** (no origin chat captured). Use `--deliver local` and let the script post its own Telegram message, so delivery does not depend on a chat binding.
- **Pick the bot that is a member of the TARGET group — verify with `getChatMember` before wiring delivery.** `@BOT` cannot post to the main PROJECT-NAME group (`Bad Request: chat not found`), but it IS admin of the separate PROJECT-NAME-2 group (`TG-GROUP-ID2`), so reports destined there use Instabox's own token from `PATH-TO-HERMES/.env` directly — no secrets file needed. Conversely the main bot's token works for PROJECT-NAME topics. Never echo a token in chat or shell history.
- **Verify a job actually fires** with `hermes cron status` (ticker heartbeat fresh + gateway PID) and one manual `python3 PATH-TO-HERMES/scripts/<script>.py; echo exit=$?` before declaring it installed; a created job with a stale ticker silently never runs.
- Any script ported from the main server needs its three paths swapped: env file `PATH-TO-OMNIROUTE-ENV` → `/data/home/.omniroute/server.env` (that is the `EnvironmentFile` of `omniroute.service` on this host, same `OMNIROUTE_API_KEY` role), state file → `PATH-TO-HERMES/state/`, token file → the secrets file above.

## Infrastructure & Connectivity

- **SSH Connection**: Configured in `~/.ssh/config` under Host `instabox` (Port 2222, User `ibssh_REDACTED`, strict host key checking disabled, keepalive enabled). Command template: `ssh instabox "<cmd>"`. SSH direct is faster than the tunnel for shell operations.
- **Permanent Tunnel**: Systemd service `instabox-ollama-tunnel.service` (`-N -L 11434:localhost:11434 instabox`, `Restart=always`). Public IP (`IP-PUBLIC-INSTABOX:11434`) is blocked by firewall; **always use localhost:11434** via the tunnel.
- **API Ingress Management**: Use the cf-manager service on port 3010 to configure tunnel endpoints via a JSON ingress array:

  ```bash
  # Update ingress config for a tunnel
  curl -X PUT -H "Authorization: Bearer {BEARER_TOKEN}" \
    -H "Content-Type: application/json" \
    -d '{"ingress": [{"service": "http://localhost:11434","hostname":"instabox.DOMAIN-NENDI-WEB-ID"}]}' \
    http://localhost:3010/api/tunnels/accounts/{ACCOUNT_ID}/tunnels/{TUNNEL_ID}/config

  # GET current ingress
  curl -H "Authorization: Bearer {BEARER_TOKEN}" \
    http://localhost:3010/api/tunnels/accounts/{ACCOUNT_ID}/tunnels/{TUNNEL_ID}/config | jq
  ```

**Pitfall**: The cf-manager API expects the config under an `ingress` array, not as top-level service fields. Passing `service`/`hostname` directly under the root JSON results in a `VALIDATION_ERROR: ingress must be an array`. Always wrap your hostname/service mapping inside `{"ingress": [...]}`.

## Host inventory discipline (main server vs Instabox)

Two Debian hosts serve overlapping things (both run `omniroute` and `bansos`), so any "what runs where" answer must be measured on **both**, never reconstructed from notes:

```bash
# this host
systemctl list-units --type=service --state=running --no-pager | grep -viE 'systemd|dbus|getty'
ps -eo pid,user,%cpu,%mem,args --sort=-%mem | head -20
# Instabox
ssh instabox "systemctl list-units --type=service --state=running --no-pager; ps -eo pid,user,%cpu,%mem,args --sort=-%mem | head -20"
```

- Answer each side separately and label it — mixing the two into one table is what the user calls out as `ngaco`.
- `--type=service --all` output is mostly `not-found` template noise; filter to `--state=running` and it becomes a readable inventory.
- Cached memory/compaction notes about this pair go stale (a service written off as "removed" can still be running as a `PATH-TO-HERMES` process under the `user` account). `ps` on the live box is the only authority.
- Same service name on both hosts is normal here (omniroute :20128, bansos :17070) — it is duplication, not a routing of one to the other; state it as duplicate rather than inventing a fallback architecture.

## Ollama Container Configuration (Preventing OOM)

An 8GB RAM host running 7B models will OOM if multiple models load simultaneously (Ollama default allows multiple loaded models).
- **Mandatory Env Vars**: Create/recreate the Ollama container with eviction limits:
  ```bash
  docker run -d --name ollama --restart unless-stopped \
    -p 11434:11434 \
    -v /data/home/ollama:/root/.ollama \
    -e OLLAMA_HOST=0.0.0.0:11434 \
    -e OLLAMA_MAX_LOADED_MODELS=1 \
    -e OLLAMA_KEEP_ALIVE=5m \
    -e OLLAMA_NUM_PARALLEL=1 \
    ollama/ollama:latest
  ```
- **Eviction Verification**: Test models sequentially and check `free -m` between calls. RAM must drop as each new model loads (auto-evict).

## Deleting a model

- **`ollama` is not on PATH for non-interactive SSH** (`ssh instabox "ollama list"` → `command not found`) because the runtime lives in the container. Drive it through the container (`docker exec <container> ollama list|rm <model>`, container name from `docker ps`), not the host shell.
- **Never report a model as deleted from `rm -rf` alone** — `rm -rf` exits 0 on a path that does not exist, so a wrong path prints your success message while freeing nothing. Models live under the container's mounted volume (`-v /data/home/ollama:/root/.ollama`, i.e. `blobs/sha256-*` + `manifests/`), not at `.../models/<name>`.
- Measure the mount that actually holds the data and compare before/after: `du -sh /data/home/ollama` and `df -h /data` — `df -h /` reports the root filesystem and will not move no matter how much model data you delete.
- Prefer the runtime's own delete so manifests and blobs are both cleaned: verify afterwards with `docker exec <container> ollama list` (model absent) **and** the `du` drop, then report the measured delta, not the intent.

## Combo health cron on Instabox

Instabox has its own OmniRoute (:20128, own combos and `auto/*` set — 47 ids vs the main server's), so its health sweep runs locally rather than over the SSH tunnel:

- Script: `PATH-TO-HERMES/scripts/combo-health.py` (owner `user`), state + report in `PATH-TO-HERMES/state/` (`combo-health-prev.json`, `combo-health-last.txt`).
- Job `ea9fca92b53a`, `every 60m`, `no_agent`, `deliver: local` — the script posts to Telegram itself; stdout stays empty unless delivery fails.
- Report goes to group **PROJECT-NAME-2** `chat_id TG-GROUP-ID2`, `message_thread_id 1015`, using Instabox's OWN bot token read from `PATH-TO-HERMES/.env` (`@BOT`, admin there). The main bot is NOT a member of that group, so its token cannot post there — do not reuse `/root/.hermes/.env`'s token for Instabox delivery.
- Report format (user-confirmed): monospace `<pre>` table **grouped per family** — MODELS, CODING, REASONING, VISION, TIERS & TASKS, CUSTOM COMBOS — each block a `MODEL | LAT | POOL` table sorted ok-first by latency, then a `BERMASALAH` list with verdict+error, then Turun/Pulih deltas and a one-line Tercepat top-5. Keep the same shape when editing; the main-server twin (`/root/.hermes/scripts/combo-health.py`) uses the identical format but posts to PROJECT-NAME thread 6321 and reads `/root/.hermes/.env`.
- OmniRoute key comes from `/data/home/.omniroute/server.env` (`OMNIROUTE_API_KEY`), read as `user` or via `sudo`.
- Create/manage jobs as the owning account: `ssh instabox "sudo -u user -H bash -lc 'export HERMES_HOME=PATH-TO-HERMES; hermes cron list'"` — as root you see a different, empty profile.
- Probe shape per combo: `POST /api/models/test` with `{"providerId": pid, "modelId": rest}`; for names without `/`, both fields are the combo name itself.

## Model Selection & Naming Convention

- **No Colon in Names**: Ollama tags with `:latest` (e.g., `deepseek-r1:7b:latest`), but OmniRoute/user prefers clean names without special symbols in the catalog. Rename locally using `ollama cp` + `ollama rm`, or use OmniRoute custom aliases (`POST /api/settings/model-aliases` body `{"from":"deepseek-r1-7b","to":"deepseek-r1-7b:latest"}`).
- **Tool-Calling vs Reasoning**: 
  - For agentic tool-use (Hermes chat): choose models that reliably emit structured `tool_calls` (e.g., `qwen2.5-coder`, `qwen2.5`).
  - For reasoning / logic / coding standalone: `deepseek-r1-7b` (DeepSeek-R1 reasoning model, 128K context, thinking tokens enabled). Note that reasoning models have higher latency (~50-60s for simple queries due to chain-of-thought).
- **Hiding Non-Tool Models**: If a model doesn't support tools and causes HTTP 400 errors when requested with tools, hide it from OmniRoute routing via query param: `PATCH /api/provider-models?provider=<NID>&modelId=<model>` body `{"isHidden":true}`. Clean up stale `hiddenModalities` in sqlite table `key_value` (`modelCompatOverrides` namespace) if unhiding fails.
- **Hiding Non-Tool Models**: If a model doesn't support tools and causes HTTP 400 errors when requested with tools, hide it from OmniRoute routing via query param: `PATCH /api/provider-models?provider=<NID>&modelId=<model>` body `{"isHidden":true}`. Clean up stale `hiddenModalities` in sqlite table `key_value` (`modelCompatOverrides` namespace) if unhiding fails.
