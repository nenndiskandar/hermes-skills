# Platform-Specific Setup Notes

## Telegram

- Bot creation: @BotFather → /newbot
- Token format: `<numbers>:<alphanumeric>`
- User ID: message @userinfobot
- Privacy mode: disable via BotFather → /mybots → Bot Settings → Group Privacy → Turn off. Then remove and re-add bot to any group.
- Env vars: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ALLOWED_USERS`
- Enable: `hermes config set platforms.telegram.enabled true`
- Docs: https://hermes-agent.nousresearch.com/docs/user-guide/messaging/telegram

### Sending to a chat outside the known target list

To deliver to a chat the user names but that is absent from the enumerated targets, resolve its numeric chat ID from the bot API `getUpdates` output (match on the chat title/username), then pass it to `hermes send` as `telegram:<chat_id>`; attach files by putting `MEDIA:<path>` in the message text. Read the bot token from the gateway env file without echoing it, keep the resolved chat ID for recurring destinations, and reuse the gateway's own bot token for such direct API reads — no separate bot needed.

### Recovering media the gateway failed to download

When logs show `Failed to cache photo ... InvalidToken: Not Found` but the token validates fine (`getMe` 200 on both the local bot-api server and api.telegram.org), the media itself is usually already on disk: the local Bot API server stores every inbound file under `local_bot_api_root` (`platforms.telegram.local_bot_api_root` in config), e.g. `<root>/<bot_id>/photos/file_N.jpg`. Grab the newest file there (`ls -t`), copy it out, and `vision_analyze` it — do not make the user resend; a resend can fail the same way while the original sits on disk. Token tail-checking and `ss -tlnp | grep 8081` confirm the docker-proxied local server is the one in play.

### Replicating a bot's rich message format (info tables, buttons)

When the user shows a bot-generated message (emoji-label info table, inline buttons) and asks to mirror the style, iterate in this order:

1. Mirror it as plain text first (emoji + label + separator + value) — cheap, and confirms content.
2. If "belum mirip", get a screenshot before guessing further. A bot "table" is usually a rendered image (gradient background, bordered 2-column grid, bold labels, pill buttons), which plain text can never match.
3. For a text approximation with aligned columns, send via the Bot API `sendMessage` with an `entities` array — label cells as `code` + `bold`. Do NOT use `parse_mode: HTML` for this: `<table>` is rejected outright, and mixing code/bold/link tags in HTML trips parser errors.
4. For a pixel-true replica, render an HTML table to PNG (browser tool: write HTML with gradient body, `border-collapse` table, thin `rgba(255,255,255,.35)` borders, bold emoji labels) and send it via multipart `sendPhoto`.

Entity-array pitfalls: offsets/lengths are UTF-16 code units, not Python character indices — compute with `len(s.encode('utf-16-le'))//2`, and remember emojis like ☀️ count 2 (variation selector). A wrong offset fails with "ends in a middle of a UTF-16 symbol". In forum groups, `message_thread_id` must match an existing topic or you get "message thread not found" — omit it to post to the general chat. Read the token from the gateway env file without echoing it.

### Media-only inbound arrives as caption text

A file/document/video sent to the gateway reaches the agent as its caption (or filename metadata) only — the media bytes are not attached to the turn unless the download succeeds. Do not treat such a caption as a request to process the file, and do not hunt the filesystem for it; acknowledge what arrived and ask what the user wants done, or have them resend the actual file.

## Discord

- Bot creation: Discord Developer Portal → New Application → Bot
- Token format: long alphanumeric string
- User ID: enable Developer Mode in Discord settings, right-click user → Copy ID
- Env vars: `DISCORD_BOT_TOKEN`, `DISCORD_ALLOWED_USERS`
- Enable: `hermes config set platforms.discord.enabled true`
- Docs: https://hermes-agent.nousresearch.com/docs/user-guide/messaging/discord

## Slack

- Bot creation: Slack API → Create New App → Bot Token
- Uses Socket Mode (no public URL needed)
- Env vars: `SLACK_BOT_TOKEN`, `SLACK_APP_TOKEN`, `SLACK_ALLOWED_USERS`
- Enable: `hermes config set platforms.slack.enabled true`
- Docs: https://hermes-agent.nousresearch.com/docs/user-guide/messaging/slack

## WhatsApp

- Uses built-in Baileys bridge (no external bot API needed)
- QR code pairing on first run
- Env vars: `WHATSAPP_ALLOWED_USERS`
- Enable: `hermes config set platforms.whatsapp.enabled true`
- Docs: https://hermes-agent.nousresearch.com/docs/user-guide/messaging/whatsapp

## Signal

- Uses signal-cli daemon
- Requires signal-cli installed and registered
- Env vars: `SIGNAL_ALLOWED_USERS`
- Enable: `hermes config set platforms.signal.enabled true`
- Docs: https://hermes-agent.nousresearch.com/docs/user-guide/messaging/signal
