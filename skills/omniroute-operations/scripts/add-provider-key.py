#!/usr/bin/env python3
"""Tambah koneksi provider ke OmniRoute dari sebuah API key.

Key dibaca dari stdin atau file — tidak pernah dicetak ke output.

Pakai:
  python3 add-provider-key.py --provider groq --name Groq --key-file /root/.hermes/secure/groq.key
  echo "<key>" | python3 add-provider-key.py --provider openrouter --name OpenRouter

Setelah koneksi dibuat, script akan:
  1. PATCH isActive=true
  2. POST /api/providers/<id>/test
  3. Coba satu request chat lewat /v1/chat/completions (kalau --model diberikan atau bisa ditebak)
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

BASE = "http://127.0.0.1:20128"
ENV = "/root/.hermes/.env"


def api_key():
    txt = open(ENV).read()
    m = re.search(r"^OMNIROUTE_API_KEY=(.*)$", txt, re.M)
    if not m:
        sys.exit("OMNIROUTE_API_KEY tidak ada di " + ENV)
    return m.group(1).strip().strip('"').strip("'")


def curl(method, path, token, payload=None, timeout=120):
    cmd = ["curl", "-sS", "--max-time", str(timeout), "-X", method, BASE + path,
           "-H", f"Authorization: Bearer {token}"]
    if payload is not None:
        cmd += ["-H", "Content-Type: application/json", "-d", json.dumps(payload)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", required=True, help="provider id, mis. groq / openrouter / mistral")
    ap.add_argument("--name", help="nama koneksi (default: provider id)")
    ap.add_argument("--key-file", help="file berisi API key")
    ap.add_argument("--priority", type=int, default=5)
    ap.add_argument("--model", help="model untuk uji chat, mis. groq/llama-3.3-70b-versatile")
    ap.add_argument("--keep-key", action="store_true", help="simpan key ke /root/.hermes/secure/provider-keys.json")
    args = ap.parse_args()

    if args.key_file:
        key = open(args.key_file).read().strip()
    else:
        key = sys.stdin.read().strip()
    if not key:
        sys.exit("API key kosong")

    tok = api_key()
    name = args.name or args.provider

    raw = curl("POST", "/api/providers", tok, {
        "provider": args.provider,
        "name": name,
        "authType": "apikey",
        "apiKey": key,
        "priority": args.priority,
        "isActive": True,
    })
    try:
        cid = json.loads(raw)["connection"]["id"]
    except Exception:
        print("GAGAL membuat koneksi:")
        print(raw[:600])
        sys.exit(1)
    print("connection id:", cid)

    time.sleep(1)
    curl("PATCH", f"/api/providers/{cid}", tok, {"isActive": True})

    test = curl("POST", f"/api/providers/{cid}/test", tok, {})
    try:
        tj = json.loads(test)
        ok = tj.get("valid", tj.get("ok"))
        print("test:", ok, "| latency:", tj.get("latencyMs"), "ms", "| err:", str(tj.get("error"))[:120])
    except Exception:
        print("test raw:", test[:300])

    model = args.model
    if model is None:
        models = curl("GET", "/v1/models", tok)
        try:
            ids = [m["id"] for m in json.loads(models)["data"] if m["id"].startswith(args.provider + "/")]
            model = ids[0] if ids else None
            print("model kandidat:", (ids[:5] or "tidak ada"))
        except Exception:
            pass
    if model:
        chat = curl("POST", "/v1/chat/completions", tok, {
            "model": model,
            "messages": [{"role": "user", "content": "reply with: ok"}],
            "max_tokens": 10,
        }, timeout=90)
        try:
            c = json.loads(chat)["choices"][0]["message"]["content"]
            print(f"chat {model}: OK -> {c[:60]!r}")
        except Exception:
            print(f"chat {model}: gagal ->", chat[:250])

    if args.keep_key:
        p = "/root/.hermes/secure/provider-keys.json"
        db = json.load(open(p)) if os.path.exists(p) else {}
        db[args.provider] = {"key": key, "connectionId": cid}
        with open(p, "w") as f:
            json.dump(db, f, indent=1)
        os.chmod(p, 0o600)
        print("key disimpan:", p)


if __name__ == "__main__":
    main()
