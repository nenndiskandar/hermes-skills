---
name: osint-lookup-bots
description: Use when auditing or fixing OSINT breach-lookup bots.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [osint, telegram, breach-data, leakosint]
    related_skills: [telegram-userbot-relay]
---

# OSINT Lookup Bots (Data-Breach Search over Telegram)

Bots that take a query (NIK / phone / email / name / username) and return leaked-record hits. Two transports exist; pick deliberately, then verify end-to-end.

## When to Use

- Auditing, repairing, or extending an existing breach-lookup bot (LeakOSINT-style API bot, Telegram relay, or both on one host).
- A lookup bot answers `/start` but stays silent for searches, or its replies stopped after a deploy.
- Deciding whether to keep an API bot, a third-party relay, or both — and how to verify each one really works.

## Architecture decision (do this first)

1. **Direct HTTP API bot** — preferred. Bot calls the search service itself, owns its quota, no third party in the path. Use when an API token exists and the account still has free/paid requests.
2. **MTProto relay bot** — a Telethon userbot DMs a *third-party* search bot, clicks its `Unduh`/`Download` button, and forwards the returned file. Only when no API token is available. It breaks silently whenever the upstream bot changes its button layout or wording — see `telegram-userbot-relay` for the mechanics.

Both can legitimately co-exist on one host (one bot token / one user session each). **Never stop or disable a running bot service as "cleanup" or because it looks redundant — propose it and wait for an explicit yes.** The user keeps fallbacks on purpose, and a stopped service means a dead bot.

## Audit procedure for an existing bot (fastest useful order)

1. Map what is installed: `systemctl list-units --type=service --state=running | grep -i osint`, then `ls -la <dir>` on each hit and read `.env` **masked** (`sed -E 's/(=.{6}).*$/\1***/' .env`).
2. Prove the Bot API credential and identity: `curl -s "https://api.telegram.org/bot$TOK/getMe"` — confirms token validity, bot username, and that no webhook competes with polling (`getWebhookInfo`).
3. Check the local user ledger, not just logs: `sqlite3 data/users.db 'select user_id,username,requests,balance from users order by requests desc'`. It shows who actually used the bot and how much quota was spent.
4. Check the upstream quota before promising anything: a one-shot API probe with the minimum valid `limit` (see `references/leakosint-api.md`). Report `free_requests_left` / `price` back to the user.
5. End-to-end verify, don't infer. For an API bot: run the parser offline against a real response body. For a relay: actually send a query to the target bot, click the button, and confirm the document arrives (procedure in `telegram-userbot-relay`).
6. Read the journal only after the above — `journalctl -u <svc> -n 30` — and separate *stale* errors from live ones by timestamp.

## Pitfalls

- **Parser error branches must return the same shape as the success branch.** A `parse_report()` returning a bare list on "not found" / "bad token" but a `(pages, full_text)` tuple on success makes `pages, full_txt = parse_report(...)` raise `ValueError` on exactly the two most common paths, and the handler swallows it — the bot then looks dead for every no-hit query while `/start` still works. Test all three branches (success, no-results, error) offline before restarting the service.
- **A Telegram bot that raises inside a handler replies nothing at all** — no error, no fallback. Any unexplained silence on one command should be reproduced by calling the handler's parser directly, not by watching the journal.
- **A failing send looks exactly like a hanging search.** The handler deletes its `🔍 Searching …` status message *before* `send_document`, so a bad kwarg leaves a clean chat and no reply at all. Grep the journal for the handler's own traceback (`journalctl -u <svc> --since -40min -o cat | grep -v "Server closed"`) instead of reading the polling boilerplate, then replay the handler offline with `send_document` stubbed to capture its kwargs.
- **Green compile + passing mock does not validate a call signature.** `py_compile` and a stub that accepts `**kwargs` both pass while an unknown kwarg sits in the call. Probe `inspect.signature` of the real client method for every optional parameter before restarting the service, and never report a fix as verified until that probe ran.
- **Never assert a relay works because a log line is absent.** Third-party bot flows need a live round-trip; historical journal errors (`ChatAdminRequiredError`, disconnect noise) are usually leftover from an earlier iteration.
- **Quota-shaped services punish probing.** Minimum valid `limit`, one request at a time, and respect the cooldown message instead of retrying immediately — a burst of invalid requests locks the token for tens of seconds.
- **Report an audit as findings + one decision**, not a tour: what runs, what is broken and fixed, what it costs, and the single question that needs the user's answer.

## Deliverable format: HTML, not TXT

Breach reports are long and tabular; a `.txt` attachment is unreadable on a phone. Ship a self-contained `.html` file instead (generator lives beside the bot as `report_html.py`, `build_html(query, data_json)`). What makes it actually usable:

- `<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">` — without `maximum-scale=1,user-scalable=no` pinch-zoom on a data table is guaranteed.
- `html,body{width:100%;max-width:100%;overflow-x:hidden}` plus `word-break:break-all` on value cells: long emails/NIK/URLs/addresses cause horizontal scroll, not the container.
- Label/value rows: `display:flex` with `flex:0 0 34%` label and `flex:1 1 auto;min-width:0` value. Omitting `min-width:0` on the flex child makes it refuse to shrink and overflow.
- Group per database in `<details open>`, one `<div class="rec">` per record, a client-side filter input that hides non-matching records and closes empty groups. **Default state is fully expanded — every group `open`, no tapping to reveal data.** Reports get read on a phone to find one hit fast; collapsible-but-closed sections turn that into a tap-per-database chore. Filtering may collapse empty groups, and clearing the filter must reopen all of them: `if(q){d.open=hit>0;}else{d.open=true;}`.
- Escape with `html.escape(..., quote=True)`; API values are attacker-controlled strings.
- Rename the file for the recipient and keep the extension, then delete the temp file. The kwarg is library-specific: pyTelegramBotAPI 4.x has **no** `file_name` — `visible_file_name=f"osint_{query[:24]}.html"`; python-telegram-bot uses `file_name=`. Passing `file_name` to pyTelegramBotAPI raises `TeleBot.send_document() got an unexpected keyword argument 'file_name'` inside the handler.
- Confirm every non-obvious kwarg against the installed library before restarting: `python3 -c "import inspect,telebot; print(inspect.signature(telebot.TeleBot.send_document))"
- Verify in a real browser at a phone viewport, numerically: `document.documentElement.scrollWidth === innerWidth` and no child with `scrollWidth > clientWidth`. A screenshot alone won't show a 3px overflow.

## Support files

- `references/leakosint-api.md` — LeakOSINT HTTP contract: payload, response keys, limit/cooldown rules, offline parse test.
- `templates/osint-report-mobile.html` — ready-made dark, no-zoom, fully-expanded report skeleton (sticky header, filter box, tap-to-copy). Copy it as the bot's `report_html.py` base instead of re-deriving the CSS.
