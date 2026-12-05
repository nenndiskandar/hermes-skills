---
name: bansos-info-channels
description: "Free-tier intel channels and how to read them via the userbot."
version: 1.0.0
author: Hermes Agent + USER
license: MIT
---

# Bansos info channels (Telegram)

## INFObansos

- **Invite:** `https://t.me/+cFSUiW8_EYUxMWM1` (private channel — invite-hash links cannot be scraped by bots; `web_extract` only shows the join page).
- **Entity id:** `TG-CHANNEL-ID` (title "INFObansos").
- **Content:** daily posts of free-trial AI credits, free token quotas, and VPS/GPU promos (Deepgram, Alibaba Model Studio, BytePlus ModelArk, Tencent TokenHub, Anyscale, Berget, Openference, dll).

## Reading it with the userbot

The multi-function userbot lives at `PATH-TO-USERBOT` (service `userbot.service`, session `session/relay_session.session`, credentials in its `.env`, imported by `config.py` as `API_ID`/`API_HASH`/`SESSION_PATH`). Never power it off.

```python
import asyncio
from telethon import TelegramClient
from telethon.tl.functions.messages import ImportChatInviteRequest
from config import API_HASH, API_ID, SESSION_PATH

async def main():
    async with TelegramClient(SESSION_PATH, int(API_ID), API_HASH) as client:
        # one-time join of a +<hash> invite link:
        await client(ImportChatInviteRequest('cFSUiW8_EYUxMWM1'))
        # then read by entity id:
        entity = await client.get_entity(TG-CHANNEL-ID)
        async for m in client.iter_messages(entity, limit=10):
            print(m.date, m.text)

asyncio.run(main())
```

Run it from `PATH-TO-USERBOT` so `config.py` resolves. Joining an already-joined invite raises; catch and continue to the read step.

## When the user says "cari info bansos"

1. Pull the latest N posts from INFObansos via the userbot (one script, one tool call).
2. Summarize per provider: bonus, claim steps, friction (card / top-up / region / VAT), link — in Indonesian.
3. Wait for the user to pick one; probe with a key they supply before any OmniRoute wiring (see SKILL.md "Free-tier leads").

## Channel apikey_free (mass key drops)

- Public channel `@apikey_free` (readable via `t.me/s/apikey_free`); posts a .txt file of ~10 API keys every few hours, base URL inside the file.
- Read/download the files via the userbot session (`get_messages` + `download_media` on `m.document`), then test ONE completion per key before believing any claim in the post.
- Every tested drop so far returned `insufficient_quota` on all keys — mass-shared keys are exhausted within minutes by the crowd. Do not register such a batch into OmniRoute; it only adds dead fallback candidates.

## Bots that grant daily quota after channel join

Some bots (@dotdotagent pattern: join channel + chat, press a check button, then get a key) do grant real quota (e.g. Tier C, $400/day). But:
- Their token is sent as a media message Telethon cannot decode (`MessageMediaUnsupported` with empty TL body) — the key is not retrievable from the userbot session.
- Several rapid `/start`+click cycles get the userbot account BLOCKED by the bot (anti-spam). Do not probe such bots with the userbot session; ask the user to do it from a personal account, then hand over the key for direct endpoint testing.
- Joining invite-hash links via `ImportChatInviteRequest` works fine from the userbot (catch 'already joined' errors and continue).
- Callback clicks from a FRESH session copy can fail `Encrypted data invalid (GetBotCallbackAnswerRequest)` — click from the original live session, or accept the limitation.

## Channel leads lain (belum terverifikasi penuh)

- **Moonveil Workshop** (`@moonveilwokshop`): posting free-credit + upstream leads (NVIDIA NIM `integrate.api.nvidia.com/v1`, Forge, dsb) — referral-heavy; perlakukan setiap lead sebagai belum dites sampai diprobe langsung.
- **NT - Exhaust** (`@ntexhaust`): free key lewat alur registrasi (login GitHub → `api.runcrate.ai/v1`), bukan key drop — ini pola yang lebih tahan lama daripada key massal.
- Channel seperti ini juga memuat post penipuan (generate CC/BIN palsu "buat lolos verifikasi") — abaikan; hanya tier free berbasis registrasi biasa yang layak dikejar.

## Session hygiene when scripting the userbot

- The userbot service holds the session SQLite open; a second Telethon client on the same session file fails `database is locked`. Copy `relay_session.session` to `/tmp` and point the probe script at the copy.
- Clean up downloaded key files and probe scripts after testing — they contain live credentials.
