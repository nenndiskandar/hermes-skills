#!/usr/bin/env python3
"""HTTP endpoint: POST a file here, it lands in a Telegram forum topic.

Config (chmod 600), path from TG_UPLOAD_CONFIG or /root/tg-upload/config.json:
    {"token": "<client secret>", "bot_token": "<bot api token>",
     "chat_id": "-100...", "default_thread": <id>, "port": 8990}

Usage:
    curl -H "X-Auth: $TOKEN" -F "file=@laporan.pdf" http://127.0.0.1:8990/upload
    curl -H "X-Auth: $TOKEN" --data-binary @data.csv \
         "http://127.0.0.1:8990/upload?filename=data.csv&thread=<id>&caption=Harian"

Only /health answers without the token.
"""

import json
import mimetypes
import os
import re
import sys
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

CONFIG_PATH = os.environ.get("TG_UPLOAD_CONFIG", "/root/tg-upload/config.json")
MAX_BYTES = 50 * 1024 * 1024
PHOTO_EXT = {".jpg", ".jpeg", ".png", ".webp"}


def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as fh:
        cfg = json.load(fh)
    cfg["bot_token"] = cfg.get("bot_token") or os.environ.get("TG_BOT_TOKEN", "")
    if not cfg["bot_token"]:
        raise SystemExit("no bot token: set bot_token in config or TG_BOT_TOKEN")
    return cfg


def multipart(fields, file_field, filename, content, content_type):
    boundary = "----tgup" + uuid.uuid4().hex
    parts = []
    for name, value in fields.items():
        if value is None:
            continue
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        )
    parts.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; '
        f'filename="{filename}"\r\nContent-Type: {content_type}\r\n\r\n'.encode()
        + content
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def send_telegram(cfg, thread, filename, content, caption):
    ext = os.path.splitext(filename)[1].lower()
    method = "sendPhoto" if ext in PHOTO_EXT else "sendDocument"
    field = "photo" if method == "sendPhoto" else "document"
    ctype = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    fields = {"chat_id": cfg["chat_id"], "caption": caption}
    if thread:
        fields["message_thread_id"] = str(thread)
    body, content_type = multipart(fields, field, filename, content, ctype)
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{cfg['bot_token']}/{method}",
        data=body,
        headers={"Content-Type": content_type},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            payload = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        return False, f"telegram HTTP {exc.code}: {exc.read().decode(errors='replace')[:400]}"
    except Exception as exc:  # noqa: BLE001
        return False, f"telegram call failed: {exc}"
    if not payload.get("ok"):
        return False, f"telegram error: {payload.get('description')}"
    msg = payload["result"]
    return True, {
        "message_id": msg.get("message_id"),
        "chat_id": str(msg.get("chat", {}).get("id")),
        "thread_id": msg.get("message_thread_id"),
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "tg-upload/1.0"

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _reply(self, code, payload):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authorised(self, query, cfg):
        supplied = self.headers.get("X-Auth") or query.get("token", [None])[0]
        return bool(supplied) and supplied == cfg["token"]

    def do_GET(self):
        cfg = load_config()
        url = urlparse(self.path)
        if url.path == "/health":
            return self._reply(200, {"ok": True, "chat_id": cfg["chat_id"]})
        if url.path == "/config":
            if not self._authorised(parse_qs(url.query), cfg):
                return self._reply(401, {"ok": False, "error": "unauthorised"})
            return self._reply(200, {
                "ok": True,
                "chat_id": cfg["chat_id"],
                "default_thread": cfg.get("default_thread"),
                "max_bytes": MAX_BYTES,
            })
        return self._reply(404, {"ok": False, "error": "unknown path"})

    def do_POST(self):
        cfg = load_config()
        url = urlparse(self.path)
        query = parse_qs(url.query)
        if url.path != "/upload":
            return self._reply(404, {"ok": False, "error": "unknown path"})
        if not self._authorised(query, cfg):
            return self._reply(401, {"ok": False, "error": "unauthorised"})

        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return self._reply(400, {"ok": False, "error": "empty body"})
        if length > MAX_BYTES:
            return self._reply(413, {"ok": False, "error": f"larger than {MAX_BYTES} bytes"})

        content = self.rfile.read(length)
        ctype = self.headers.get("Content-Type", "")
        filename = query.get("filename", [None])[0]
        caption = query.get("caption", [None])[0]

        if ctype.startswith("multipart/form-data") and not filename:
            filename, content, caption = self._parse_multipart(ctype, content, caption)
            if filename is None:
                return self._reply(400, {"ok": False, "error": "no file field in form"})

        filename = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(filename or "upload.bin"))
        thread = query.get("thread", [None])[0] or cfg.get("default_thread")
        try:
            thread = int(thread) if thread not in (None, "", "0") else None
        except ValueError:
            return self._reply(400, {"ok": False, "error": "thread must be an integer"})

        ok, result = send_telegram(cfg, thread, filename, content, caption)
        return self._reply(200 if ok else 502, {"ok": ok, "result": result})

    @staticmethod
    def _parse_multipart(ctype, body, caption):
        match = re.search(r'boundary="?([^";]+)"?', ctype)
        if not match:
            return None, body, caption
        boundary = match.group(1).encode()
        filename, content = None, body
        for part in body.split(b"--" + boundary):
            if b"filename=" not in part:
                if b'name="caption"' in part and caption is None:
                    chunk = part.split(b"\r\n\r\n", 1)
                    if len(chunk) == 2:
                        caption = chunk[1].rstrip(b"\r\n-").decode(errors="replace")
                continue
            head, _, data = part.partition(b"\r\n\r\n")
            name_match = re.search(rb'filename="([^"]*)"', head)
            if name_match:
                filename = name_match.group(1).decode(errors="replace")
                content = data.rstrip(b"\r\n")
                break
        return filename, content, caption


def main():
    cfg = load_config()
    ThreadingHTTPServer(("127.0.0.1", int(cfg.get("port", 8990))), Handler).serve_forever()


if __name__ == "__main__":
    main()
