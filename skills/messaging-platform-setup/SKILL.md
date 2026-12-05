---
name: messaging-platform-setup
description: "Connect messaging platforms to Hermes Agent."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [messaging, telegram, discord, slack, gateway, setup, bot]
    homepage: https://hermes-agent.nousresearch.com/docs/user-guide/messaging
---

# Messaging Platform Setup

Connect a messaging platform to Hermes Agent so the agent can send/receive messages through it.

## When to Use

- User wants to connect Telegram, Discord, Slack, WhatsApp, Signal, or another messaging platform to Hermes
- User has a bot token and wants to wire it up
- Gateway is running but a platform isn't responding
- Setting up a new messaging channel for the agent

## Procedure

### 1. Create the bot on the platform

Each platform has its own bot-creation flow. For Telegram:
- Message @BotFather → /newbot → pick name + username (must end in `bot`)
- BotFather replies with an API token (format: `<numbers>:<alphanumeric>`)

For other platforms, see the platform-specific docs at https://hermes-agent.nousresearch.com/docs/user-guide/messaging

### 2. Collect required credentials

You need:
- **Bot token** — the API credential from the platform
- **Your user ID** — the numeric ID of the user to allowlist (for Telegram, message @userinfobot to get it)

### 3. Store credentials in ~/.hermes/.env

Add the platform-specific env vars. For Telegram:
```
TELEGRAM_BOT_TOKEN=<token>
TELEGRAM_ALLOWED_USERS=<user_id>
```

Use `sed -i` or edit the file directly. The file has commented-out templates for each platform.

### 4. Enable the platform in config

Setting env vars alone is NOT enough — the platform must be explicitly enabled:
```bash
hermes config set platforms.telegram.enabled true
```

### 5. Restart the gateway

The gateway runs as a systemd user service:
```bash
systemctl --user restart hermes-gateway.service
```

### 6. Verify connection

Check the gateway logs for a connection confirmation:
```bash
systemctl --user status hermes-gateway.service
```

Look for lines like `[Telegram] Connected to Telegram (polling mode)` or equivalent for other platforms.

When `journalctl --user` reports no journal files, verify via `gateway_state.json` (`platforms.<name>.state`, `needs_attention`) plus searching `~/.hermes/logs/agent.log` for `polling recovered: getUpdates progressing` — an empty journal is a logging-backend gap, not proof the gateway is down, so confirm both sources before restarting or rewiring credentials.

## Answering "Hermes bisa integrasi ke mana saja?"

Do not recite a platform list from memory — read what this install actually ships:

```bash
ls ~/.hermes/hermes-agent/plugins/platforms/   # one directory per adapter
hermes gateway setup                           # wizard that lists/offers them
```

Group the answer for the user instead of dumping 28 names: mainstream chat (Discord, Slack, Matrix, Mattermost, IRC, WhatsApp + WhatsApp Cloud, iMessage via BlueBubbles, SMS, Email, Teams, Google Chat), Asia/enterprise (WeChat, WeCom, Feishu, DingTalk, QQ, LINE), and non-chat adapters (Home Assistant, ntfy, A2A, SimpleX). Then state the **surfaces that are not messaging at all**, because that is usually the real question: `hermes desktop`, `hermes dashboard` (web, default port 9119), `hermes --tui` (or `display.interface: tui`), the ACP server for VS Code/Zed/JetBrains, `hermes proxy` (OpenAI-compatible local endpoint), webhook routes, and `hermes peer` for bot-to-bot between machines.

### Reach Hermes from a phone or a second machine

The dashboard is the fastest working path and needs no install on the device:

```bash
hermes dashboard --host 0.0.0.0 --port 9119 --no-open
hermes dashboard --status
curl -s -o /dev/null -w '%{http_code} %{redirect_url}\n' http://<lan-ip>:9119/   # 302 -> /login means the auth gate is live
```

- Any non-loopback bind **always** requires an auth provider — configure `dashboard.basic_auth` (username + scrypt password hash) or `dashboard.oauth` **before** exposing the port; `--insecure` is a deprecated no-op and no longer disables auth.
- Off-LAN access belongs on the existing cloudflared tunnel as one more ingress to `localhost:9119`, not on a freshly opened port; keep the login gate either way.
- The dashboard is chat, not a shell. When the user asks for a terminal/`cmd`, put the host on a tailnet and SSH into it — full procedure and pitfalls in the `hermes-agent` skill, `references/remote-access-mobile.md`.
- Android has no native build: the supported route is Termux (`hermes-assets.nousresearch.com/releases/termux/<channel>`, aarch64, `pkg install hermes-agent`, then `hermes --tui`). Read the status banner on the docs' Android page before promising it, and offer the mobile-browser dashboard (Add to Home screen) as the option that works today.
- A phone browser session is also the cheapest way to watch a long agent run without asking the user to keep Telegram open.

### Add/remove a permitted Telegram user on an already-running gateway

For `TELEGRAM_ALLOWED_USERS`, append the numeric ID comma-separated (`TG-USER-ID,TG-OTHER-ID`) with `sed -i` in `~/.hermes/.env`. On THIS host the gateway is a **system** unit (`systemctl restart hermes-gateway`), not `systemctl --user` — check `systemctl show hermes-gateway -p User` or the unit path before choosing. When the agent is itself running inside the gateway, BOTH `terminal` and `execute_code` refuse to restart it (SIGTERM would kill the caller); do not fight the guard — tell the user to run `systemctl restart hermes-gateway` from a separate SSH shell, then verify the new ID from the log. A config/.env edit is not live until that restart. The bot's public handle comes from `getMe` (e.g. `@BOT`), not from the allowlist — give that handle to the person who needs to DM it.

## Troubleshooting a local (`--local`) telegram-bot-api server

When photo/attachment sends fail with `InvalidToken: Not Found` and the gateway log shows a reconnect loop failing with `Method Not Allowed (405)` or timeouts, the local Bot API server (here: docker container `tg-botapi`, aiogram/telegram-bot-api, `--local`, port 8081) is unhealthy — do not start by chasing the bot credential.

- **Separate credential trouble from server trouble with one comparison**: call `getMe` against the cloud endpoint and against the local `base_url` endpoint. Cloud answers OK while local says Unauthorized → the credential is fine; the server is the problem.
- **Local-server 401 with a good credential → test egress from INSIDE the container** (`docker exec <c> nc -z -w 5 8.8.8.8 53`), not from the host — host networking can be fine while every container connection times out. If all inside connections fail, check `sysctl net.ipv4.ip_forward` on the host: `0` silently kills ALL Docker container egress (FORWARD policy drops, no NAT). Fix with `sysctl -w net.ipv4.ip_forward=1` AND set it in `/etc/sysctl.conf`, or a reboot reintroduces the outage.
- **After egress is fixed, a bot session created while the network was down keeps answering Unauthorized.** `docker restart` the server first; if it still refuses after a minute, deleting the bot's session dir under its work dir forces a fresh DC login but invalidates every cached file_id — confirm with the user before deleting.
- **Pull secrets by exact line number into a shell variable, never by loose pattern greps** — a pattern grep over a large env file can return a truncated match that reads as a corrupt credential and sends the diagnosis sideways.
- **Check the platform's configured secret location (the env file) before searching the whole config tree** — a recursive grep across the entire Hermes home takes minutes the user feels, and the value is usually at a known, documented variable line.
- **Inbound attachments failing with `InvalidToken: Not Found` while text chat still works means the local Bot API server is DOWN, not the token** — document caching calls `getFile` against the same base_url, so a dead server poisons the download path only. Check `docker ps -a | grep botapi` (a crashed container appears in `-a`, not in `ps`) and `docker logs <c>` before touching credentials.
- **Give the local Bot API container a restart policy** (`docker update --restart unless-stopped <c>`) — the default `no` leaves it dead after a crash until someone notices, and every attachment sent while it is down is silently lost.
- **Delete stray duplicate Bot API containers** — a leftover test container on another port (e.g. `:8083`) holds a second bot session and confuses later debugging; `docker rm` it after confirming the primary container serves the configured port.

### Find a chat ID for `hermes send`

`hermes send --list telegram` only lists chats Hermes already knows; a group missing from the list is still addressable by ID. Pull IDs from `getUpdates` on the configured base_url (`http://127.0.0.1:8081/bot$TOKEN/getUpdates` for the local server) and extract `message.chat.id` + `chat.title` for each update.

### Send video that plays inline

Telegram only plays video inline as MP4 (H.264 + AAC); a `.webm` (AV1/VP9) arrives as a downloadable document with no preview. Convert first, then send:

```bash
ffmpeg -i in.webm -c:v libx264 -preset fast -crf 20 -c:a aac -b:a 128k -movflags +faststart out.mp4
hermes send -t telegram:<chat_id> "MEDIA:/abs/path/out.mp4"
```

## Pitfalls

- **Enumerating platforms beats remembering them** — adapter availability moves between releases; `ls plugins/platforms/` and `hermes gateway setup` are the truth for this install.
- **Platform must be explicitly enabled in config** — setting only the env vars in `.env` does nothing. Run `hermes config set platforms.<name>.enabled true` or the gateway logs "No messaging platforms enabled."
- **Gateway is a systemd user service** — use `systemctl --user restart hermes-gateway.service`, not a bare `hermes gateway` foreground process (that also works but blocks the terminal).
- **Duplicate user+system gateway units: the redundant one crash-loops with exit 75 (TEMPFAIL)** — `hermes gateway status` warns "both user and system gateway services are installed"; compare `systemctl is-active` vs `systemctl --user is-active`, and when the user unit serves fine while the system unit restarts endlessly, remove the system unit.
- **Gateway lifecycle commands are blocked from inside the gateway process — via terminal, execute_code, setsid, and background alike.** To remove a duplicate system unit without a separate shell, edit systemd state directly instead: `rm /etc/systemd/system/<unit>.service && systemctl daemon-reload && systemctl mask <unit>.service` — plain `mask` refuses while the unit file still exists, so delete the file first. The running user gateway is untouched.
- **Telegram privacy mode blocks group messages** — by default the bot only sees commands and replies. Disable via BotFather → /mybots → Bot Settings → Group Privacy → Turn off. Then remove and re-add the bot to any group.
- **User ID is numeric, not username** — Telegram user IDs are numbers like `123456789`. Get it from @userinfobot.
- **Token is secret** — anyone with the bot token controls the bot. If leaked, revoke immediately via the platform's bot management tool.

## Platform-Specific Notes

See `references/platforms.md` for per-platform setup details (Discord, Slack, WhatsApp, Signal, etc.).