# Delivering generated files to Telegram (multipart upload)

Send a generated file (PPTX, APK, archive, ...) as a Telegram document with a styled caption, using the local bot-api server. Use this instead of asking the user to fetch files from the server.

## Procedure

1. Build the multipart body in Python (urllib, no extra deps) — `tg_rich.py` exposes `TG_TOKEN` and `_post()` for JSON calls, but file uploads need raw multipart:

```python
import sys, json, uuid, urllib.request
sys.path.insert(0, '/root/.hermes/scripts')
import tg_rich

path = '/root/<file>.pptx'
boundary = uuid.uuid4().hex
data = open(path, 'rb').read()
body = (f'--{boundary}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\nTG-GROUP-ID\r\n'
        f'--{boundary}\r\nContent-Disposition: form-data; name="caption"\r\n\r\n<caption text>\r\n'
        f'--{boundary}\r\nContent-Disposition: form-data; name="document"; filename="<display>.pptx"\r\n'
        f'Content-Type: application/vnd.openxmlformats-officedocument.presentationml.presentation\r\n\r\n'
       ).encode() + data + f'\r\n--{boundary}--\r\n'.encode()
req = urllib.request.Request(f'http://127.0.0.1:8081/bot{tg_rich.TG_TOKEN}/sendDocument',
    data=body, headers={'Content-Type': f'multipart/form-data; boundary={boundary}'})
print(json.loads(urllib.request.urlopen(req, timeout=180).read())['result']['message_id'])
```

2. Verify the send returned a `message_id`.
3. Confirm delivery in chat before telling the user it arrived.

## Pitfalls

- Omit `message_thread_id` when sending from a script unless the target topic is known-good — a wrong/stale topic id returns 400 'message thread not found' and the whole upload fails. The bot's home topic id in `.env` may differ from the topic the user is reading.
- Upload timeout: give `urlopen` a generous timeout (120-180s) for multi-MB files; a default short timeout aborts mid-upload with `500 request aborted`.
- Caption format follows the file-info style (emoji label | value lines) — see SKILL.md style B.
- `curl -F "document=@..."` resolves paths on the machine running curl; prefer the Python multipart form (above) so the host path is unambiguous.
- MIME types: `.pptx` → `application/vnd.openxmlformats-officedocument.presentationml.presentation`; APK → `application/vnd.android.package-archive`; otherwise `application/octet-stream` is fine.

## Bulk send every file in /root/FILES/

When the user says "kirim semua file", they mean every file in the staging folder `/root/FILES/`, sent as documents into the topic their message came from.

1. Write a script under `/root/.hermes/scripts/` that reads the token from `/root/.hermes/.env` at runtime and loops `sorted(Path('/root/FILES').iterdir())`, sending each with the multipart recipe above plus `message_thread_id` from the gateway origin JSON (NOT the `.env` home topic, which usually differs).
2. Print `[i/N] <name> (<MB>) OK id=<message_id>` per file and a final `DONE ok/N`.
3. Run it with `background=true` and poll `process_manage(action='log')` — a 20+ file, 300+ MB batch takes minutes. Give the user short progress updates rather than silence; they complain fast about latency.
4. Parse `DONE <ok>/<N>` and report the failures explicitly; a partial success is not "done".

## Receiving files from the user into /root/FILES/

Inbound Telegram files arrive at `/root/.hermes/cache/documents/native-inputs/<hash>/doc_<hash>_<original name>` (images: `img_<hash>_...`). Stage them with a single batched pass:

```bash
cp -n /root/.hermes/cache/documents/native-inputs/*/* /root/FILES/   # -n: never clobber
cd /root/FILES && for f in doc_*; do mv "$f" "${f#doc_*}"; done       # strip hash prefix
```

- If the user re-sends a file already staged, say it is already there — do not duplicate it. Compare `md5sum` before claiming an "update" landed; identical builds happen.
- Naming rules the user wants applied to staged files, in order: strip the `doc_<hash>_`/`img_<hash>_` prefix → replace spaces with `_` → drop leading numbers before a word (`1.Ydt…` → `Ydt…`) → drop symbol punctuation (`+`, `[]`, `()`, `-_ _-` runs) into `_`, but keep dots inside version strings (`V8.1.1`, `3.6.6.0`) → rename generic `base.apk`/`app-debug.apk` to the app's real title. Do the whole set in one shell pass, then show `ls -1 | sort`.
- Identify an APK's real title without aapt: `zipfile.ZipFile(apk).read('resources.arsc').decode('utf-16-le', errors='ignore')` and grep printable strings for the package id / app label (e.g. `com.zagamototool.app` → ZAGAMotoTool, `com.iflashtech.hondaflashtool` → Honda Flashtool).
- `ls` requests: answer with one short list (or `| file | size |` table if asked). Multiple identical `ls lagi` asks mean the earlier answer was too slow or buried — resend the list plainly and stop there.
- Explicit deletion by extension ("hapus .bin .xdf .docx .pptx") is a direct order: `rm -f *.bin *.xdf *.docx *.pptx`, then report count + `du -sh`. Do not ask for confirmation.

## Large inbound files the adapter refused

If the adapter answered `Document '<name>' is too large ... Maximum: 20 MB` or logged `Document too large: <bytes>`, the file never reached Hermes. Two recovery routes, in order:

1. Fix the cause permanently (see SKILL.md "Local Bot API >20MB"): `hermes config set platforms.telegram.base_url http://127.0.0.1:8081`, `local_mode true`, `local_bot_api_root PATH-TO-TG-BOTAPI`, then reload the gateway. The 20 MB number is the adapter's own cap when no `base_url` is configured — not the server's limit.
2. Pull it out of the existing message with the userbot session instead of asking for a re-send:

```python
from telethon import TelegramClient
client = TelegramClient(SESSION_PATH, API_ID, API_HASH)  # PATH-TO-USERBOT/config.py, session in PATH-TO-USERBOT/session/
msg = await client.get_messages(chat_id, ids=<message_id>)
await client.download_media(msg, file='/root/FILES/')
```

Find the `file_id`/`message_id` in `PATH-TO-TG-BOTAPI/tqueue.binlog` (`strings … | grep '"document"'`) when the adapter dropped the update. A trailing `sqlite3.OperationalError: database is locked` on `client.disconnect()` is harmless — the file has already been written.

- `getFile` on the local server returns `Bad Request: file is too big` for anything over 20 MB when the container is NOT in true `--local` mode (the aiogram entrypoint ignores `docker inspect .Config.Cmd`). Check `docker exec tg-botapi ps aux | grep telegram-bot-api` for `--local`; if absent the env var `TELEGRAM_LOCAL=1` is missing.
