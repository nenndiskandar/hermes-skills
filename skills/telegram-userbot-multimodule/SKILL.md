---
name: telegram-userbot-multimodule
description: Use when a Telethon userbot hosts several features.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [telegram, telethon, userbot, architecture]
    related_skills: [telegram-userbot-relay, osint-lookup-bots]
---

# Telethon Userbot with Pluggable Feature Modules

Pattern for a single Telethon user session that serves several features (OSINT lookup, AI chat, downloader, …) instead of one hardcoded flow.

## When to Use

- A userbot started as a single-purpose relay but "will not be OSINT only".
- Adding a second command to a userbot whose code is one big `handle_all_messages`.
- A userbot answers every DM with "format pesan tidak sesuai" so new commands are impossible to add.

## Layout

```
tg-relay/
  config.py            # load_dotenv(BASE_DIR/'.env') + all paths absolute
  db.py                # shared SQLite ledger (users/quota), path from config
  handlers/__init__.py
  handlers/registry.py # COMMANDS list of {cmd, usage, desc} + registry.add() + help_text()
  handlers/common.py   # allow(client,event) guard, sender_info()
  handlers/system.py   # /start, /help, fallback_reply
  handlers/<feature>.py# register(client, events) — own commands + do_<x>() core
  main.py              # fallback registered FIRST, then HANDLER_MODULES loop
```

Each feature module exposes `register(client, events)` and registers its own `@client.on(...)` handlers. `main.py` stays a loader: `for name in HANDLER_MODULES: importlib.import_module(name).register(client, events)`.

## Rules that make it work

- **Telethon runs EVERY matching handler, in registration order — there is no `event.stop_propagation`.** Version 1.36 exposes no such method, and dispatch iterates the builder list calling each callback; only `raise events.StopPropagation` from inside a handler ends the chain, and that only skips handlers registered *after* it. So a catch-all registered first still runs before any feature handler. Design for that: the catch-all must decide for itself whether to stay silent.
- **The fallback gates on the registry; feature handlers never suppress it.** `cmd = text.split()[0].lower().split('@')[0]`; if `cmd in registry.known_commands(): return`. Setting a flag from inside a feature handler does not work: the fallback already ran. Symptom of a missing/wrong gate: the user sees the real reply *and* "❓ Perintah /help tidak dikenal" for the same message.
- **Registry keys are bare commands; usage strings live in their own field.** Store `{'cmd': '/search', 'usage': '/search <nik/hp/email>', 'desc': …}`. If the key carries arguments, `'/search 0812'.split()[0]` never equals it, the fallback treats a real command as unknown, and you get the double-reply above plus a `/help` entry that disagrees with routing. Register the system commands too — `/start` / `/help` exist as handlers but are invisible to the gate until `registry.add()` is called for them.
- **One `allow()` guard, shared.** private-only, not `event.out`, not self (`event.sender_id == me.id`), not another bot, and `/cmd@otherbot` addressed to a different username must be dropped. Duplicating these checks per handler is how relays start echoing their own messages.
- **Keep `load_dotenv` in one place (`config.py`), with absolute paths.** A systemd `WorkingDirectory` change or a cron invocation otherwise silently breaks the session file (`session/relay_session`) and the DB.
- **Feature cores as plain functions** (`do_search(client, event, query)`) so the text router and a future command alias both call them, and so they can be tested with a fake client/event without a live session.
- **`registry.add()` per command** so `/help` never drifts from the handler table.

## Renaming or moving the project directory

Stop and disable the old unit first, then `mv` the directory, write a fresh unit file (new `WorkingDirectory`/`ExecStart`), `rm` the old unit, `systemctl daemon-reload`, `enable --now` the new one. No code edits are needed: `config.py` derives every path from `Path(__file__)`, so the session file and DB travel with the directory — this is exactly why absolute-from-file paths are a rule above. Verify with `py_compile` from the new path, then `systemctl status` plus the startup line; if the userbot's own account appears as a user row in the DB, don't be surprised — it messages itself during setup.

## Verify before trusting

1. `python3 -m py_compile main.py config.py db.py handlers/*.py`.
2. Import the handler modules and check `registry.COMMANDS` is populated.
3. Match each pattern against sample texts (`/start`, `/start@bot`, `/help`, `/search`, `/search x`, `/foo`, plain text) with `re.match` before restarting.
4. Unit-test the fallback decision as a pure function: feed the same sample texts through `known_commands()` and assert known commands return *silent*, unknown commands return an error. A gate bug is invisible in the journal — it only shows up as a double reply in the user's DM.
5. Offline route test: stub the feature core, fake event object, assert each input lands in the expected branch and `/cmd@otherbot` is ignored.
6. Then `systemctl restart` and read the startup line `🤖 Userbot aktif: … | modul: …` — it proves every module imported and registered. The journal will never show a routing bug; ask the user to send `/help` and `/search` once.
