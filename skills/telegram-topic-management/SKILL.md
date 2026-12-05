---
name: telegram-topic-management
description: Use when managing Telegram forum topics and icons.
version: 1.3.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [telegram, forum-topics, icons, bot-api, admin]
    category: messaging
    related_skills: [messaging-platform-setup]
---

# Telegram Topic Management

## When to Use
- Creating, renaming, or re-iconing forum topics in a Telegram group (typically one topic per project).
- A request like "atur/ubah icon topik" or "buat topik untuk project X yang belum ada".
- Auditing which topics a group actually has versus which recorded thread IDs are dead.
- After creating or renaming any topic, update its entry in `references/topic-icons.md` (topic inventory table) so the next session starts with current thread IDs and labels.

## Procedure
1. Verify bot admin status and `manage_topics` permission in the group (`getChatAdministrators`, look for `can_manage_topics: true`). Do not take "I already made you admin" as proof — read the permission itself.
2. Resolve the LIVE topic IDs for the target chat. Hermes session state records thread IDs but keeps dead ones too, so treat it as candidates, not truth:
   `SELECT DISTINCT thread_id FROM sessions WHERE chat_id = '<chat_id>'` on `/root/.hermes/state.db`, then join `messages` → `sessions` on `session_id` and read the recent `content` per `thread_id` to work out what each topic is actually about.
3. Retrieve available topic icon custom emojis via `getForumTopicIconStickers` (results with `set_name: "Topics"` carry the usable `custom_emoji_id`).
4. Update forum topic name and icon via `editForumTopic` with `chat_id`, `message_thread_id`, `name`, and `icon_custom_emoji_id` — one call renames and re-icons together.
5. Create a missing topic with `createForumTopic` (`chat_id`, `name`, `icon_custom_emoji_id`) — pick and include the icon in the SAME call; the response returns the new `message_thread_id` — keep it for later edits. Creating bare and re-iconing afterwards leaves the topic briefly unnamed-icon and wastes a second API round-trip.
6. Apply one request per topic and print every response; a quiet loop hides which topics failed.

## Local Bot API Server (file besar 2GB)

Main host menjalankan `telegram-bot-api` di docker container `tg-botapi` (port `127.0.0.1:8081`, restart always, data `PATH-TO-TG-BOTAPI`). Env `TELEGRAM_API_ID`/`TELEGRAM_API_HASH` dari `PATH-TO-USERBOT-ENV`. Public endpoint: `https://botapi.DOMAIN-MY-AI-MY-ID` (CNAME + ingress di tunnel main-host, cf-manager).

- Kirim file besar (limit 2GB, bukan 50MB): `POST https://botapi.DOMAIN-MY-AI-MY-ID/bot<TOKEN>/sendDocument` multipart — WAJIB header `User-Agent` non-default (python-urllib kena Cloudflare 1010 block).
- Script siap pakai di VM android: `PATH-TO-TG-SEND/send.py` (env: `~/tg-send/.env` berisi `BOT_TOKEN`, `API_BASE=https://botapi.DOMAIN-MY-AI-MY-ID`). Pemakaian: `python3 send.py <file> <chat_id> <thread_id> <caption>`.
- Thread `1` (General) invalid via Bot API — gunakan thread nyata (mis. 6321) atau tanpa message_thread_id.
- Upload 60MB via public URL timeout ~2 menit (Cloudflare edge); upload kecil (<10MB) lancar. Untuk file besar dari VM android, pertimbangkan upload via `localhost:8081` di main host setelah file di-scp, atau via Cloudflare Tunnel dengan `--edge-ip-version` tuning.

## Deleting "topic renamed" service notifications

Bot API CAN delete forum-topic service messages (MessageActionTopicEdit) directly with `deleteMessage` if the bot is admin with `can_delete_messages` — even though the message isn't the bot's own. The 400 `message to delete not found` just means wrong id.

To find the ids: use a userbot (Telethon) with `iter_messages` filtering `MessageService` + `'TopicEdit' in type(msg.action).__name__`, then delete via the BOT API (not Telethon — as a non-admin member, Telethon delete only hides locally, the server message stays).

Before assuming an invite link is broken when join fails, check `getChatMember` for the userbot: a `kicked` status returns misleading `InviteHashExpiredError` instead of a ban message. Fix: `unbanChatMember` via bot first, then fresh invite link, then join.

`createChatInviteLink` from the bot works; `ImportChatInviteRequest` may hit `FloodWaitError` after several failed attempts — wait it out rather than retrying immediately.

## Userbot session clash

One Telegram account = one active session at a time. If the same account is already running as a userbot on another host (e.g. `userbot.service` on the main host), cloning its session to a second VM causes Telegram to reset the connection (`Connection reset by peer`) on every MTProto call. Fix: use a separate account for the second host, or stop the userbot on the first host before logging in on the second.

## StringSession export from a locked sqlite session file

Copy the `.session` file to /tmp, open the copy, read `dc_id`, `server_address`, `port`, `auth_key` from the `sessions` table, rebuild a `StringSession` with `set_dc()` + `AuthKey(data=key)` and call `save()` — no `connect()` needed. (Clone still fails if the same account is active elsewhere; see session clash above.)

## Posting a payload into a topic

When the user asks you to send a list, link set, or report into a topic, talk to the Bot API directly (`POST https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/sendMessage`, JSON body with `chat_id`, `message_thread_id`, `text`, optional `parse_mode`).

- **No greeting, no lead-in, no sign-off.** The message body IS the payload: header + data only ("skip salam"). The user reads these as machine output, so a "Here you go bro" line is noise.
- Build every URL as a bare clickable link — the request is usually "biar auto click".
- **A single `HTTP 400` on sendMessage is not a diagnosis.** Re-send once with the payload unchanged before debugging encoding, `message_thread_id`, or `parse_mode`: it lands on the retry, so the retry is the answer, not a rewrite.
- `message_thread_id: 1` (General) is a valid send target even though its name/icon are immutable.
- If you sent a test/scout message to probe the API, `deleteMessage` it afterwards — the user should not find a stray `test` in the topic.
- Report back only the message id plus a one-line note on caveats (e.g. public/temporary nature of the data sent); do not repaste the body in chat.

## File drop-off into a topic

When a file arrives in a topic and the user says to keep it on the server, do not leave it where the delivery pipeline happens to put it (e.g. the Bot API server's data dir `PATH-TO-TG-BOTAPI/`) — that is a staging area, not storage. Find it by freshness first, then archive it by topic:

1. Locate the file: `find / -maxdepth 6 -type f -mmin -600 -size +10k` (filter out `/proc`, caches, `.db`, logs) — the sender's upload lands within minutes, so `find -mmin` beats guessing paths.
2. Archive into a per-topic directory: `mkdir -p /root/files/telegram/<thread_id> && cp -p <file> /root/files/telegram/<thread_id>/` — one dir per topic keeps retrieval trivial later ("file di topik X" → `/root/files/telegram/X/`).
3. Report path + size + a checksum prefix (`md5sum | cut -c1-12`) so the user can verify the copy later.

## File ingest endpoint (HTTP → topic)

When the ask is "kasih URL buat ngirim file ke topik X", do not promise a URL and hand-roll per-request curls: run a small local endpoint that owns the Bot API call.

- `templates/tg-upload-server.py` — stdlib-only `ThreadingHTTPServer` on `127.0.0.1:8990`. `POST /upload` accepts either `-F file=@…` multipart or a raw `--data-binary` body with `?filename=`, plus `?caption=`, `?thread=`. `.jpg/.jpeg/.png/.webp` go out as `sendPhoto`, everything else as `sendDocument`; 50 MB cap; `X-Auth` token compared against `config.json` (never the bot token as the client secret). `GET /health` is open, `GET /config` needs the token.
- `templates/kirim.sh` — client wrapper: `./kirim.sh <file> [caption] [thread]`, reads the token from the service's env file, prints the JSON reply and exits non-zero on failure so cron can alert.
- Ship it as a systemd unit (`Type=simple`, `Restart=always`, `WantedBy=multi-user.target`) next to the config (`bot_token`, `chat_id`, `default_thread`, `port`, chmod 600). Verify with `GET /health`, then send one real file and report the returned `message_id` — a 200 from `/health` says nothing about the Bot API call.

Pitfalls specific to this path:

- **No API lists forum topics.** The thread id has to come from the gateway (`channel_directory.json` keys are `<chat_id>:<thread>`; `state.db` sessions/messages carry the rest) or from a topic message link. Never invent a default.
- A wrong id answers `{"ok":false,"description":"Bad Request: message thread not found"}` — that is a dead id, not a permission problem. `message_thread_id=1` can hit this too, so probe with a live topic id before wiring the default.
- The endpoint is loopback-only by default. Public access needs a cf-manager ingress rule; say so instead of advertising a URL that only resolves on the server.

## Pitfalls & Rules
- **General topic restriction:** The General topic (`message_thread_id: 1`) cannot have its icon modified or its name changed (`GENERAL_MODIFY_ICON_FORBIDDEN`). Skip it instead of retrying.
- **Invalid thread IDs:** Closed or non-existent thread IDs return `TOPIC_ID_INVALID` — filter target threads to active forum topics only; the same ID keeps failing, so drop it and say so.
- **`has_topics_enabled: false` in `getMe` is NOT a blocker.** That field describes the bot's own DM topics. The real gate is `can_manage_topics` on the admin record; topic create and icon edits work fine while `getMe` reports false.
- **Icon argument accepts only Telegram's Topics custom-emoji IDs**, never a stock emoji character — always look the ID up from `getForumTopicIconStickers`.
- **Bot token comes from `/root/.hermes/.env`, not from the user**: `source /root/.hermes/.env` first, then use `${TELEGRAM_BOT_TOKEN}` in curl — it is already defined there, so never ask the user to supply or paste it. Do not copy it into skill files, reports or committed scripts, and redact it in printed output.
- If the user pastes a bot token anyway, use it rather than arguing: write it into the service's `config.json` (mode 600), confirm identity with `getMe` and posting rights with `getChat` (`can_send_messages`, `is_forum`) before wiring anything, and tell them once that the token now lives in chat history so they can `/revoke` it via BotFather if they care. Never echo the token back in a reply.

## Verification
- A per-call API response is the evidence a topic changed: `{"ok": true, "result": true}` for edit, the returned `message_thread_id` for create. `getChat` only proves the chat exists.
- Report per topic what changed and name the IDs that were rejected with the reason (General topic vs invalid ID) instead of claiming everything is done.
- Emoji→ID catalog plus the current PROJECT-NAME topic inventory live in `references/topic-icons.md`; re-verify stale IDs against the state.db query before trusting that table.
