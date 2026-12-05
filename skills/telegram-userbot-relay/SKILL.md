---
name: telegram-userbot-relay
description: Use when building Telethon userbot relays to bridge bots.
---

# Telegram Userbot Relay (MTProto Automation)

Automate interactions with other Telegram bots via Telethon MTProto userbot sessions, acting as a bridge, forwarder, or query relay.

## Workflow

1. **Prerequisites & Credentials:**
   - User account phone number.
   - `API_ID` and `API_HASH` obtained from `https://my.telegram.org`.
   - Dedicated project folder with `.env`, `.gitignore`, and separate `session/` folder.
2. **Decoupled 2-Step Login for Agent Environments:**
   Interactive REPLs/terminals with input prompts block or fail in non-interactive agent execution. Split authentication into two non-interactive Python scripts:
   - **Step A (`request_otp.py`):**
     Connect with `TelegramClient`, call `client.send_code_request(phone)`, capture and print `phone_code_hash`.
   - **Step B (`confirm_otp.py`):**
     Accept the OTP string from the user, call `client.sign_in(phone=phone, code=code, phone_code_hash=phone_code_hash)`. Catch `SessionPasswordNeededError` if 2FA cloud password is enabled.
   - Clean up temporary auth scripts after `LOGIN_SUCCESS` to avoid leaving credentials in plaintext.

3. **Querying Third-Party Bots via Telethon:**
   - Bots cannot talk to other bots via official Bot API; only user accounts (MTProto) can message another bot.
   - **Prefer send + `get_messages(min_id=…)` polling over `client.conversation()` for bot relays.** Write the user message, record `last_id` from `get_messages(target, limit=1)` *before* writing, then poll for `min_id=last_id` until no new message arrives for a few seconds (idle window ~4s, hard cap ~50s, first-reply wait ~15s). Conversation is designed for human chat: when `get_response(timeout=…)` fires its own timeout it resolves its future and later updates raise `asyncio.exceptions.InvalidStateError: invalid state` inside Telethon's dispatcher, flooding the journal with "Task exception was never retrieved" on every single query while the user sees a half-finished flow.
     ```python
     before = await client.get_messages(entity, limit=1)
     last_id = before[0].id if before else 0
     await client.send_message(entity, query)
     replies = await _collect_replies(client, entity, last_id)  # polls, dedups by id
     ```
   - Always handle `asyncio.TimeoutError` / empty reply lists and delete ephemeral status messages.
   - Distinguish failure reasons in the user-facing reply (target silent / no results / no download button / file not delivered). One generic "not found" hides which stage broke.

4. **Handling Inline Buttons & Clean File Delivery:**
   - Iterate backward through message history to find the message containing inline buttons with action keywords (`unduh`, `download`, `file`).
   - Call `await button.click()` to trigger the callback query.
   - **Post-Click Media Drain (Conversation vs Polling):** Calling `conv.get_response()` after `button.click()` can raise `InvalidStateError('invalid state')` in Telethon if simultaneous updates fire. The reliable pattern is either capturing the latest message ID before clicking (`last_id`) and polling `client.get_messages(target_bot, limit=3)` for new media items (`nm.id > last_id and nm.media`), or using a guarded conversation drain. Forward only the file/document directly to the user to maintain a clean "file-only" UX without preview spam.

## Control-panel userbot from an existing session

When asked for an interactive userbot that controls a local service (e.g. OmniRoute :20128),
reuse the existing authorized Telethon session instead of re-registering the account:

1. Copy the `.session` file and the source project's `.env` (API_ID/API_HASH/PHONE) into the
   new project dir. Verify the copy with a short-lived `TelegramClient(session, API_ID,
   API_HASH)` → `connect()` → `is_user_authorized()` → `get_me()` before writing any code;
   that prints the real account and proves the session is live.
2. Only ONE process may own a Telethon session at a time. If the old service is inactive,
   reuse the session for the new bot; if it must stay active, copy the session file to the
   new path (two distinct files) rather than pointing two services at one file.
3. Register a single DM-only, owner-only command handler (`OWNER_ID` from .env,
   `if not event.is_private or event.sender_id != OWNER_ID: return`) and dispatch by
   `text.split()[0]`. Wrap the work in `async with client.action(chat_id, 'typing')`.
4. Implement control commands as thin wrappers over the service's own REST API / systemd,
   not new business logic: health, status lists, test call, restart. Keep secrets out of
   replies — read the gateway key from its server.env at runtime, never from chat.
5. Commit to a new private git repo with a narrow `.gitignore` (`*.session`, `.env`,
   `__pycache__`) so only source + README are tracked, and install as a systemd unit using
   the Python interpreter that actually has telethon installed (check `/usr/bin/python3 -c
   'import telethon'` — the agent's python3 may not have it).
6. If the user later asks to migrate the same control panel to a Bot-API bot
   (`@namebot` + token), do NOT reuse the MTProto session — that is a different auth
   model. Build a new Bot-API long-poll bot instead; the whole recipe lives in the
   `telegram-bot-control-panel` skill. Keep the only-one-process-per-token rule:
   a sibling project's `bot.py` holding the same token produces `409 Conflict`.

## Pitfalls

- **A Telethon session file cannot authenticate a Bot API token.** "Migrate the bot"
  means new credentials (bot token from BotFather) and a new long-poll loop, not
  carrying over `relay_session.session`. The reverse is also true: a bot token cannot
  drive Telethon MTProto methods.

- **Probing a live userbot session from a second process is usually fine with Telethon** — the library handles the SQLite lock itself; a `sqlite3.OperationalError: database is locked` on a standalone probe means the *service* is mid-transaction, so retry once or use a short-lived copy of the session rather than stopping the service. Never stop a running relay just to run a diagnostic.
- **A relay is verified only by a live round-trip.** Send a real query to the target bot, click the button, and confirm the document arrives before reporting success — absence of errors in the journal proves nothing about a third-party bot's current flow.
- **Never stop or disable a running relay and its sibling API bot as "cleanup"** even when one looks redundant. Propose consolidation with a reason and wait for an explicit yes; the user keeps fallbacks deliberately.
- **Do not run Telethon interactive `client.start()` in unattended/agent shell calls:** Telethon will block waiting on stdin for phone/code. Always use the explicit `send_code_request` and `sign_in` step separation.
- **Isolate userbot sessions in subdirectories:** Avoid placing `.session` files directly in user home root (`/root`) or project root. Route them to a `session/` subdirectory and add `session/`, `*.session`, and `*.session-journal` to `.gitignore`.
- **Telethon SQLite DB locks on concurrent access:** Running a standalone probe/test script while the systemd userbot service is active can hit `sqlite3.OperationalError: database is locked`. Treat it as transient contention: retry the probe, or open a copy of the `.session` file, instead of stopping the service that serves users.
- **Telethon `conv.get_response()` after callback button click:** Clicking inline callback buttons (`button.click()`) inside an active `conversation()` block can corrupt conversation state or raise `InvalidStateError` when the bot responds asynchronously. Use message polling via `get_messages()` with `min_id` or recent ID comparison to await media documents reliably. Simplest fix: do not open a conversation at all for bot relays.
- **A catch-all `NewMessage` handler silently re-routes every plain DM.** If the relay also auto-searches on non-command text (`AUTO_SEARCH_ON_TEXT`-style toggle), the default must be OFF and the switch must be written explicitly into `.env`. A default-on toggle means greetings and stray messages become searches in a third-party bot, which burns its quota and confuses the user. Router design lives in `telegram-userbot-multimodule`.
- **FloodWait & PeerFlood prevention:** Automated querying of third-party bots from a personal account will trigger `FloodWait` if executed in bursts. Enforce cooldown intervals or rate limits between relay queries.
- **Ignore incoming messages from bots and self:** Always guard message handlers with `if getattr(sender, 'bot', False) or event.sender_id == me.id: return` to prevent echo loops, recursive auto-replies, and spamming bot services.
- **Enforce private chat (DM) scope for userbot event handlers:** By default, `events.NewMessage(incoming=True)` listens across ALL dialogs the account participates in, including channels and groups where the user lacks post permissions. Attempting to reply in those dialogs triggers `ChatAdminRequiredError` or spam violations. Always filter with `if not event.is_private: return` at the very beginning of the handler unless group participation is explicitly intended and permitted.
- **Handling large files (>20 MB) sent by users via Telegram:** Official Bot API enforces a hard 20 MB download limit (`Bad Request: file is too big` / `The document is too large`). When users need to process files larger than 20 MB in bot workflows, route them through the userbot MTProto session (which supports downloads up to 2 GB via `client.download_media(msg)`). If pulling from a user's direct messages or a shared group, ensure the userbot account has access to the entity or dialog before attempting `get_messages`.
- **Handle multi-message and inline button flows:** Third-party bots reply with several staggered messages and only produce the file after an inline button click (e.g. "Unduh" / "Download"). Collect replies with the `get_messages(min_id=…)` polling loop from step 3 (not `conv.get_response(timeout=3-4)` — that variant is what triggers the `InvalidStateError` noise), then iterate `resp.buttons` and `button.click()` before delivering the file.
- **Filter delivery to user specifications:** When bridging file downloads, suppress preview text noise and forward only media attachments (`resp.media`) to keep user delivery clean.
