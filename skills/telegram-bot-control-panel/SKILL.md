---
name: telegram-bot-control-panel
description: Build Telegram Bot API control panels for local services.
version: 1.0.0
author: Hermes Agent + USER
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [telegram, bot-api, control-panel, inline-keyboard, systemd]
    related_skills: [telegram-userbot-relay, telegram-userbot-multimodule]
---

# Telegram Bot API control panel for a local service

Interactive bot (not a userbot) that exposes a local gateway/service over DM:
health, status tables, test call, restart, reorder. Bot API long polling with
stdlib `urllib` — no aiogram/telegram library needed.

## When to use

- "Buat bot kontrol OmniRoute / service X" with buttons and status tables.
- Migrating a Telethon userbot to a Bot-API bot (`@somethingbot` + token) while
  keeping a git repo and systemd unit.
- User shows a screenshot and asks the bot replies to look like it.

## Procedure

1. Get the bot token from the user; verify `GET /getMe` before writing code.
   Store it in `PROJECT/.env` as `BOT_TOKEN=...` + `OWNER_ID=<telegram uid>`. Never
   commit `.env`, `*.session`, `__pycache__` — narrow `.gitignore`.
2. Long-poll loop: `getMe` → `deleteWebhook {"drop_pending_updates": true}` →
   `getUpdates?timeout=30&offset=<last_update_id+1>` → dispatch → `answerCallbackQuery`
   for EVERY `callback_query` (otherwise the button appears stuck).
3. Owner gate: `chat.type == "private"` AND `from.id == OWNER_ID`. Drop everything
   else silently. Commands via `text.split()[0].lower().split('@')[0]`, args from the rest.
4. Implement each command as a thin wrapper over the service's own REST API /
   systemd (`/api/health`, `systemctl is-active|restart`, `hermes cron list`) —
   do not reimplement business logic inside the bot.
5. Give EVERY command both a formatted response and an inline keyboard; reuse the
   same keyboard in `editMessageText` so button presses update the existing message
   instead of spamming new ones. A `close` callback deletes the message.
6. Private GitHub repo + systemd unit (`/usr/bin/python3` — the agent's python3 may
   lack deps). Commit source + README only. `systemctl enable --now` and read the
   startup line from the journal before reporting success.
7. Verify by importing the module and calling each handler offline (assert output +
   button count), then restart and ask the user to DM one command. A clean journal
   does not prove formatting works.
8. Send the user a sample of the exact rendered output (or a live test message to
   their DM) and ask which part differs — when the user says "beda"/"rapih banget"
   about a reference screenshot, do NOT iterate on guesses; get the precise format
   (their own snippet, or a named element) before patching again.

## Standing user preferences (Indonesian, apply by default)

- Indonesian labels, concise, no filler. Status table uses EXACTLY this two-column
  `kotak()` shape — title as `<b>` OUTSIDE `<pre>`, box inside:

```python
def kotak(baris):
    kiri = max(len(a) for a, _ in baris)
    kanan = max(len(b) for _, b in baris)
    g = "─" * (kiri + kanan + 5)
    out = [f"╭{g}╮"]
    for a, b in baris:
        out.append(f"│ {a:<{kiri}} │ {b:<{kanan}} │")
    out.append(f"╰{g}╯")
    return "\n".join(out)

text = "<b>🏠 Status System</b>\n<pre>\n" + kotak(baris) + "\n</pre>"
```

- Default `/status` rows: `CPU / RAM`, `Disk bebas`, `Download`, `Upload`,
  `Uptime`, `Total download`, `Total upload` (in that order).
- Colored buttons are expected: `primary` (blue/navigation), `success` (green/
  refresh), `danger` (red/restart/close). The `/status` keyboard is deliberately
  minimal — Refresh (primary), Tutup (danger) + Menu (primary) only; the user
  removed Prev/Next paging and the Web Monitor link button, do not re-add them
  unprompted.

## Pitfalls

- **Send `Content-Type: application/json` on every Bot API POST.** Without it
  Telegram answers `400 Bad Request: message text is empty` even when the JSON body
  contains a valid `text` — the header is how it parses the body.
- **HTTP 409 Conflict on `getUpdates` means another process polled the same token.**
  Find it with `ps aux | grep bot.py`, map PID to unit via `systemctl status <pid>`,
  then stop+disable the owning service. The service you first suspect may already be
  `inactive` while a sibling project's `bot.py` still holds the token.
- **Never fall back to plain-text `parse_mode` in send/edit.** Both paths must
  send `parse_mode: "HTML"` unconditionally and log the raw Telegram error on
  failure — a silent plain-text fallback strips `<b>`/`<pre>`/tables and the user
  sees an unformatted reply with no error anywhere; fix the entity instead of
  downgrading the format.
- **Telegram HTML has no `<table>` tag** (`400 can't parse entities: Unsupported start
  tag "table"`). `<pre>` + box-drawing is the only way to get an aligned table; put
  bold titles outside `<pre>` because markup inside `<pre>` is not rendered.
- **Inline button `style` accepts only `primary`, `success`, `danger`** — `base`
  returns `400 Invalid button style specified`. URL buttons use `url`, not
  `callback_data`; convert a `__url__` marker before sending.
- **Never try to reuse a Telethon `.session` for a Bot-API bot.** Different auth
  model: an MTProto session cannot authenticate a bot token. Copying the session
  only applies when building another userbot.
- **Ask for the user's format spec instead of reverse-engineering screenshots.**
  When the user has a reference image of a desired reply layout, request their own
  code/snippet of it ("katanya formatnya seperti ini") — one snippet replaces
  several guess-patch rounds.
- **Measure CPU/RAM from `/proc`, not `top -bn1`.** A single `top` snapshot yields
  bogus 100%/0%; use a 0.4s delta of `/proc/stat` for CPU and `MemTotal -
  MemAvailable` from `/proc/meminfo` for RAM. Network rate from a 1s delta of
  `/proc/net/dev`, totals from the same counters; uptime from `/proc/uptime`.
- **Do not overwrite an existing bot.py from a stale in-context copy** — reload the
  full file first; partial pagination reads cause the write guard to refuse and a
  stale copy would silently drop earlier fixes.

## References

- `references/bot-api-formatting.md` — button/keyboard recipes, callback dispatch,
  metric collection snippets, and the systemd/repo checklist.
