---
name: USER-server-bot-ops
version: 1.1.0
author: USER
license: internal
metadata:
  hermes:
    tags: [telegram, systemd, bots]
    related_skills: [hermes-telegram-bot-management]
description: Use when finding or retokening Telegram bots on this server
---

## When to Use
- User asks to check/change/restart a Telegram bot or userbot on USER-server and no skill covers that specific app.
- User asks to change a bot's token or identity.
- User reports a bot is down and you must find which service runs it.

# Telegram bot services on USER-server

## Locate which service runs a bot
Ask: user gives a bot username (e.g. @name_bot), no obvious service. In order:
1. Running processes first — `ps aux | grep -E 'bot\.py|telethon' | grep -v grep` — script paths identify the project dir directly.
2. All units including stopped ones — `systemctl list-unit-files | grep -iE 'bot|osint|leak'` — a bot can be **disabled yet installed**; `list-units` alone misses it. Confirm with `systemctl is-active <name>`.
3. Docker — `docker ps -a --format '{{.Names}}\t{{.Status}}'` (tg-botapi lives here, not as a systemd unit).
4. Only then grep inside the specific project dir found above. NEVER recursive-grep over /root — it holds huge dirs (backups, APKs) and times out even at 60s.
5. The same BOT_TOKEN can live in several project `.env` files (shallow glob `/root/*/.env` for `BOT_TOKEN=` — do not recursive-grep). A disabled unit with the same token proves nothing: identify the LIVE runner by calling `getMe` with each candidate token and matching the username, then check which service's process is polling. Delete disabled duplicate projects only after the user confirms.

## Bot vs userbot (identity change)
- **Bot-API bots** (pyTelegramBotAPI etc.) take `BOT_TOKEN` from the project `.env`. `mproto.service` → /root/mproto/bot.py is one of these (@iskanmanage_bot): BOT_TOKEN from /root/mproto/.env, polls the local bot-api on :8081.
- **Telethon userbots** (`userbot.service` → PATH-TO-USERBOT) log in with API_ID + API_HASH + a `.session` file — there is NO bot token; changing identity means new API creds plus an interactive login (verification code to the phone).

## Change a bot token
1. User creates the new token in @BotFather first.
2. Verify the token's identity BEFORE patching: python one-liner `getMe`, print only `result.username` + `result.id`. A pasted token may belong to a different bot than the user says — if the username mismatches, stop and confirm which identity they want before writing anything.
3. Patch `BOT_TOKEN` in the project `.env`. Never echo the token into chat or command output — read it only via dotenv in a script.
4. Restart the service; if the user wants it persistent, `systemctl enable` it — a working bot that is disabled dies on reboot unnoticed.
5. Confirm the new identity in `journalctl -u <svc> -n 5` (the startup line prints the bot username).

Current bot→service map lives in `references/bot-service-map.md`; re-verify against ps/systemctl before trusting it. `leakosint-api-bot` was deleted from the server — do not reference it as live.

## Restyle bot output to rich messages
When the user wants richer bot output ("biar kereen", tables, buttons) — full recipe and tag/button rules live in the `telegram-rich-formatting` skill:
1. Patch the shared `send()`/`edit()` helpers to post `sendRichMessage` / `editMessageText+rich_message` to the local bot-api on **:8081**, with a plain-HTML fallback. Keep the same function signatures so every command's caller is untouched.
2. Route ALL bot traffic through :8081 — polling included. A bot that polls `api.telegram.org` directly hits intermittent TLS EOF errors, and if the rich-send fallback also goes through the cloud API, both paths die together on the same network flake.
3. Convert each command's output to rich HTML: `<h3>` heading (replaces old ASCII `╔══╗` boxes), `<table bordered striped compact>` with every cell in `<pre>` for data, `<footer>` for summary lines.
4. Callback buttons: put them in **top-level `reply_markup.inline_keyboard`** alongside `rich_message.html`. Verified (2026-11-29, @iskanmanage_bot DM) that this renders the compact table AND working callback buttons in ONE message. Do NOT put buttons in `rich_message.blocks` when a table is present — the client then shows only buttons and drops the table. `style` on reply_markup buttons does not change their look; `tg-button type="url"` inside the HTML gives rounded colored pills but is link-only (no callbacks).
5. **One message is enough:** `sendRichMessage` with `rich_message.html` (heading + table) + top-level `reply_markup.inline_keyboard` (callbacks). Do NOT split into two messages and do NOT add a `blocks` array — that combination was tried repeatedly and always dropped the table on this user's client.
6. Button layout per user preference: max **2 columns per row** (side-by-side pairs); single-column rows fine for back/close/menu. Only navigation actions belong in buttons — keep data in the table. Users have corrected menus that mixed data fields into the button area ("tombol bawah itu hanya untuk back dan menu saja dan close, untuk data pakai table Compact").
7. Make the fallback preserve line structure: stripping HTML with a bare regex concatenates table cells into one unreadable blob — the exact "kacau" output the user will screenshot back at you. Convert block-level tags (`</p>`, `</tr>`, `</h3>`, `<br>`) to newlines before stripping, or rebuild a simple text version per command.
8. NO EMOJI in bot output — not in headings, button labels, table cells, status marks, or footers. The user removed every emoji from mproto after the first restyle pass; keep labels plain (STATUS, VM, ON/OFF). Sweep with a regex like `[\U0001F000-\U0001F9FF\u2600-\u27BF\uFE0F]` before shipping.
9. Before restarting, import the module and call each `cmd_*()` to catch errors; restart; verify the startup line and a live send.
10. When the user says the bot "hasn't changed" or output looks stale, compare BUTTON LABELS in their screenshot against the current code before debugging anything else — a mismatch means a different file/process is serving the bot (duplicate project, second poller, old copy), not a cache or a code bug.
11. Isolate render problems by sending the SAME content through a different bot first: the Hermes bot (@BOT) proves whether the client renders rich at all. If tables show via one bot but not another in the same DM, the problem is bot-specific (client session/trust state), not the code — don't rewrite the sending code chasing it.

## Verifying what the user actually sees
- Ask for a screenshot and run it through vision_analyze — the user's render is the ground truth; API `ok:true` only proves the send was accepted, not that it displayed as intended.
- Rich messages read as `MessageMediaUnsupported` through a Telethon userbot session — you cannot inspect their content that way. Verify by re-sending via the sending code or reading the code, not by fetching the message.
- A userbot session (e.g. PATH-TO-USERBOT's) can still fetch plain messages/links by id from any chat the account can see (`get_messages(chat, ids=...)`) — useful for resolving `t.me/c/...` links the user pastes.

## Pitfalls
- **Never test or "reset" a token with `/logOut`.** It ends the bot's session server-side and the token then fails everywhere (cloud `getMe` 404, MTProto `AccessTokenInvalid`); recovery needs a BotFather revoke. Verify a token with a read-only `getMe` only.
- **Never delete a local Bot API's `<data-dir>/<bot_id>:***` dir.** It is the only valid MTProto auth key; re-login with the same token can fail permanently.
- **Time-box diagnosis and check in.** A fix that needs polling or waiting (container re-login, DNS/DC reachability, cooldowns) must be announced up front with the expected duration; silent long loops read as stuck. For a local Bot API that will not authenticate, the egress/`ip_forward` checks live in the `hermes-telegram-bot-management` skill.
- **A bot replying with stale-looking output may be a second runner.** When output matches an OLD version of the code after a restart, check for another process polling the same token before blaming caches — `getUpdates` consumed by two pollers splits updates unpredictably.
