---
name: hermes-telegram-bot-management
description: "Use when managing Telegram bots, topics, local Bot API."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
---

# Telegram Bot & Forum Management

When interacting with Telegram groups requiring admin permissions and forum topic creation:

1. Extract the active bot token securely from `~/.hermes/.env` (`TELEGRAM_BOT_TOKEN`).
2. Verify the bot has `can_manage_topics: True` admin permission via `getChatAdministrators` before attempting forum operations — if missing, request admin privileges from the group admin.
3. Use direct Telegram Bot API requests (e.g., via `urllib.request` or python-telegram-bot) with JSON payloads containing `chat_id`, `name`, and optional `emoji` parameters (`createForumTopic`).
4. When editing an existing topic's icon, use the close/reopen cycle: `closeForumTopic` → `createForumTopic` with new `emoji`. Direct edit of a topic's icon is not supported by the Telegram API.
5. Handle API errors directly — 400 Bad Request may indicate missing topic, insufficient permissions, or that the chat is not in forum mode.

## Pitfalls

- **Missing `can_manage_topics` permission**: The bot will fail on `closeForumTopic`/`createForumTopic` even if it's a group admin. Verify via `getChatAdministrators` first.
- **No forum mode**: `createForumTopic` returns 400 if the supergroup is not in forum mode (use `/setforumtopic` to enable, or the group must have been created as a forum group).
- **Emoji must match**: Telegram requires an emoji when creating a new forum topic; omitting it creates a text-only topic without icon.
- **Thread ID vs message ID**: `closeForumTopic` expects the `message_id` of the topic's first message, not the thread ID itself.

## Local Bot API (self-hosted `telegram-bot-api`)

Health-check the local Bot API before diagnosing any "bot is slow / file failed" report — in `local_mode` Hermes talks only to `http://127.0.0.1:8081/bot` with no fallback to `api.telegram.org`.

```bash
docker ps --format '{{.Names}} {{.Status}} {{.Ports}}' | grep botapi
docker inspect <container> --format 'RestartCount={{.RestartCount}} OOM={{.State.OOMKilled}} ExitCode={{.State.ExitCode}}'
T=$(sed -n 's/^TELEGRAM_BOT_TOKEN=\(.*\)$/\1/p' /root/.hermes/.env)
curl -s "http://127.0.0.1:8081/bot${T}/getMe"            # expect {"ok":true,...}
curl -s "http://127.0.0.1:8081/bot${T}/getWebhookInfo"   # expect url:"", pending_update_count:0
```

## Pitfalls — Local Bot API

- **`InvalidToken: Not Found` on an inbound document means the Bot API server cannot reach Telegram — container down OR the host blocks container egress — not a bad token.** The gateway adapter logs `Failed to cache document: Not Found` → `telegram.error.InvalidToken` because `getFile` 404s. Fix the server/egress first, then have the user resend the file — the failed `file_id` does not come back. **Second cause, after switching the adapter to the local server:** `local_mode: true` without `platforms.telegram.local_bot_api_root` set — the local server returns a server-side absolute path that PTB then tries to fetch over HTTP and 404s. Set `local_bot_api_root` to the host mount (`PATH-TO-TG-BOTAPI`) so downloads are read straight off disk.
- **The adapter's 20 MB document cap is its own config, not the server's.** `_max_doc_bytes` defaults to 20 MB unless `platforms.telegram.base_url` is set. With the local server configured (`base_url: http://127.0.0.1:8081`, `local_mode: true`, `local_bot_api_root: PATH-TO-TG-BOTAPI`) the cap is 2 GB. The refusal text `Document '<name>' is too large … Maximum: 20 MB` is emitted before any upload — raise the config and reload, don't chase the server.
- **`docker run` without a restart policy leaves the container dead after a crash/reboot.** Set `docker update --restart unless-stopped <container>` so it self-heals; verify with `docker inspect --format '{{.HostConfig.RestartPolicy.Name}}'`.
- **Stray containers on the same bot token make polling fight itself.** Check `docker ps -a | grep botapi`, `docker rm` the duplicates (a second one on port 8083 will fail/exit), and keep exactly one bound to `127.0.0.1:8081`.
- **Gateway connect retries then "degraded mode" usually trace back to the dead Bot API.** `Reconnect telegram error: connect timed out after 30s, retry 300s` repeating means the local endpoint is gone; fix the container first, then look elsewhere.
- **Inline video playback needs MP4/H.264.** Telegram will not play a webm/AV1 file inline — convert first: `ffmpeg -y -i in.webm -c:v libx264 -preset fast -crf 20 -c:a aac -b:a 128k -movflags +faststart out.mp4`, then send `MEDIA:/abs/path/out.mp4`. Files <20 MB also deploy faster over the local API path.
- **Check host `net.ipv4.ip_forward` before blaming the Bot API container.** With `ip_forward=0` NO Docker container can egress: the server answers 401 Unauthorized for every token (its DC login silently fails), the gateway logs `Method Not Allowed (405)` / timeout reconnect loops, and `docker exec <c> nc -z -w 5 8.8.8.8 53` fails while the same test succeeds on the host. Fix: `sysctl -w net.ipv4.ip_forward=1` AND persist it in `/etc/sysctl.conf` (the distro default comments it out; a reboot otherwise re-breaks everything).
- **Never call `/logOut` on the local Bot API server and never delete the token's data dir (`<data-dir>/<bot_id>:***`) to "reset" it.** logOut ends the bot's cloud session and the stored dir holds the only valid MTProto auth key; losing both leaves the token dead everywhere — cloud `getMe` returns 404 and a fresh MTProto import fails `AccessTokenInvalid` — with no self-service recovery except a BotFather token revoke. Diagnose with read-only calls (`getMe`, `getWebhookInfo`) only.
- **Cloud-vs-local `getMe` splits the fault domain:** cloud `api.telegram.org` ok + local 401 = the local server lacks a valid DC auth for that token (egress or session problem); cloud 404 = the token itself is logged out or revoked. Check cloud first, then local.
- **Debug the server with a throwaway host-network instance, never the live one:** `docker run --rm --network host -e TELEGRAM_API_ID=… -e TELEGRAM_API_HASH=… -e TELEGRAM_HTTP_PORT=8084 -e TELEGRAM_VERBOSITY=5 -v /tmp/tgdbg:/var/lib/telegram-bot-api aiogram/telegram-bot-api:latest`. The aiogram entrypoint IGNORES extra CLI args after the image (it execs a fixed command string) — ports/verbosity/local mode must go through `TELEGRAM_HTTP_PORT` / `TELEGRAM_VERBOSITY` / `TELEGRAM_LOCAL` env vars. `Wrong bot token` logged within microseconds of a request means no valid DC auth for that token, not a malformed token.

## Duplicate gateway unit makes it look dead

- `hermes gateway status` warns when both a system unit (`/etc/systemd/system/hermes-gateway.service`) and the user unit (`~/.config/systemd/user/hermes-gateway.service`) exist. The system one crash-loops with `status=75/TEMPFAIL` and `The host gateway already serves profile 'default' — nothing to start` while the user unit runs fine.
- `hermes gateway restart|uninstall --system` and `systemctl stop hermes-gateway` are **blocked from inside the gateway process** (SIGTERM would kill the caller). Remove the duplicate unit instead: `rm /etc/systemd/system/hermes-gateway.service && systemctl daemon-reload && systemctl mask hermes-gateway.service`, then confirm `systemctl is-active hermes-gateway` = failed and `systemctl --user is-active` = active.

## Diagnosing "slow replies" honestly

- Separate transport from thinking: `curl -s -o /dev/null -w '%{time_total}' http://127.0.0.1:8081/` (sub-ms) vs `https://api.telegram.org/` (hundreds of ms) proves local is not the bottleneck.
- Real latency lives in `response ready: ... time=Xs api_calls=N` lines in `~/.hermes/logs/gateway.log`. High `time` with high `api_calls` is model work, not the Bot API.
- Do not blame topic count: idle forum topics consume nothing — only concurrently-running sessions compete for CPU/model quota. Recommend a lighter model for noisy topics, not deleting or resetting topics. Resetting a topic only clears context and never speeds anything up.
- Rank the actual culprits before recommending a fix, don't guess from impression: aggregate `~/.hermes/logs/gateway.log` per `session=agent:main:telegram:group:<chat>:<topic_id>` with `awk '{n[$1]++; sum[$1]+=$2; max[$1]=...; calls[$1]+=$3}'` over `time=`/`api_calls=` fields, then sort by total calls. The top topics are the ones worth a lighter model.
- Per-topic model switching is scoped, not global: the `/model` command applies a `session_key`-scoped override (persisted per session, reset with `/model reset`), so a lighter model can be set on the heavy topic alone without touching the rest. Never promise a per-topic model change through config.yaml — the override lives on the session, not the file.
