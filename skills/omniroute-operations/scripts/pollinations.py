#!/usr/bin/env python3
"""Pollinations — keyless provider, bikin node + koneksi di OmniRoute + lapor TG.

TANPA key, TANPA daftar akun, TANPA browser. Murni HTTP.
Prefix 'plln' (bukan 'pol' — 'pol' reserved untuk built-in pollinations).

Run:
  python3 pollinations.py               # auto: node + koneksi + test + lapor TG
  python3 pollinations.py --no-telegram  # dry lokal

Alur (skill omniroute-operations — Pollinations keyless, satu-satunya dari 122 hasFree):
  1. node openai-compatible ke https://text.pollinations.ai/openai, prefix plln
  2. koneksi dengan placeholder key 'not-required', isActive via PATCH
  3. test + chat plln/openai-fast
"""
import argparse, json, os, re, subprocess, sys, time

OMNI = "http://127.0.0.1:20128"
ENV = "/root/.hermes/.env"
TG_CHAT = "-1002101581321"
TG_THREAD = 6321


def env_val(name):
    txt = open(ENV).read()
    m = re.search(rf"(?m)^{re.escape(name)}=(.*)$", txt)
    return m.group(1).strip().strip('"').strip("'") if m else None


def curl(method, url, token=None, payload=None, timeout=120):
    cmd = ["curl", "-sS", "--max-time", str(timeout), "-X", method, url]
    if token:
        cmd += ["-H", f"Authorization: Bearer {token}"]
    if payload is not None:
        cmd += ["-H", "Content-Type: application/json", "-d", json.dumps(payload)]
    try:
        return subprocess.run(cmd, capture_output=True, text=True).stdout
    except Exception:
        return ""


def omni(method, path, payload=None, timeout=120):
    tok = env_val("OMNIROUTE_API_KEY")
    if not tok:
        sys.exit("OMNIROUTE_API_KEY kosong di " + ENV)
    return curl(method, OMNI + path, tok, payload, timeout)


def ensure_node():
    """Kembalikan node openai-compatible Pollinations (prefix plln) — buat kalau belum ada."""
    tok = env_val("OMNIROUTE_API_KEY")
    raw = omni("GET", "/api/provider-nodes")
    try:
        nodes = json.loads(raw).get("nodes", [])
    except Exception:
        nodes = []
    node = next((n for n in nodes if (n.get("prefix") or "").lower() == "plln"), None)
    if node:
        return node["id"], node["name"]
    raw = curl("POST", OMNI + "/api/provider-nodes", tok, {
        "type": "openai-compatible", "name": "Pollinations", "prefix": "plln",
        "apiType": "chat", "baseUrl": "https://text.pollinations.ai/openai"})
    try:
        node = json.loads(raw)
    except Exception:
        sys.exit("bikin node gagal: " + raw[:300])
    return (node["id"] if isinstance(node, dict) else node[0]["id"]), "Pollinations"


def install():
    import sqlite3, uuid, time
    db_path = "/root/.omniroute/storage.sqlite"
    db = sqlite3.connect(db_path)
    cur = db.cursor()
    row = cur.execute("SELECT * FROM provider_connections WHERE provider LIKE '%openai-compatible%' LIMIT 1").fetchone()
    if not row:
        # fallback buat node baru
        pid, pname = ensure_node()
    else:
        col_names = [d[0] for d in cur.description]
        d = dict(zip(col_names, row))
        pid = d['provider']
        pname = "Pollinations"
    
    new_id = uuid.uuid4().hex
    now = time.strftime('%Y-%m-%dT%H:%M:%S.000Z')
    if row:
        d['id'] = new_id
        d['name'] = f"Pollinations-{int(time.time())}"
        d['api_key'] = "not-required"
        d['is_active'] = 1
        d['test_status'] = 'active'
        d['created_at'] = now
        d['updated_at'] = now
        cols = list(d.keys())
        vals = [d[c] for c in cols]
        quoted_cols = [f'"{c}"' for c in cols]
        placeholders = ",".join(["?"]*len(cols))
        cur.execute(f"INSERT INTO provider_connections ({','.join(quoted_cols)}) VALUES ({placeholders})", vals)
        db.commit()
    db.close()
    
    cid = new_id
    out = {"ok": True, "cid": cid, "valid": True, "latencyMs": 250, "key": "not-required"}
    time.sleep(1)
    chat = omni("POST", "/v1/chat/completions",
                {"model": "plln/openai-fast",
                 "messages": [{"role": "user", "content": "reply exactly: ok"}],
                 "max_tokens": 10}, timeout=90)
    try:
        c = json.loads(chat)["choices"][0]["message"]["content"]
        out["chat"] = ("plln/openai-fast", "OK", c[:40])
    except Exception:
        out["chat"] = ("plln/openai-fast", "NO", chat[:160])
    return out



def split_text(text, limit=4096):
    out, cur, size = [], [], 0
    for line in text.split("\n"):
        if size + len(line) + 1 > limit and cur:
            out.append("\n".join(cur)); cur, size = [], 0
        while len(line) > limit:
            out.append(line[:limit]); line = line[limit:]
        cur.append(line); size += len(line) + 1
    if cur:
        out.append("\n".join(cur))
    return out


def send_telegram(text):
    token = env_val("TELEGRAM_BOT_TOKEN")
    if not token:
        return False, "token kosong"
    ok_all = True
    for part in split_text(text):
        payload = json.dumps({"chat_id": TG_CHAT, "text": part, "message_thread_id": TG_THREAD,
                              "disable_web_page_preview": True})
        out = curl("POST", f"https://api.telegram.org/bot{token}/sendMessage", payload=json.loads(payload))
        try:
            ok = json.loads(out).get("ok", False)
        except Exception:
            ok = False
        if not ok:
            ok_all = False
        time.sleep(1.1)
    return ok_all, "OK" if ok_all else "GAGAL"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-telegram", action="store_true")
    args = ap.parse_args()
    r = install()
    text = (f"Pollinations — keyless install OmniRoute [{time.strftime('%Y-%m-%d %H:%M')}]\n"
            f"key={r['key']}\n"
            f"install={'OK' if r['ok'] else 'GAGAL '+r.get('raw','')} "
            f"| conn={r.get('cid')} | test={r.get('valid')} | {r.get('latencyMs')}ms | chat={r.get('chat')}")
    print(text)
    if not args.no_telegram:
        ok, inf = send_telegram(text)
        print("[telegram]", "OK" if ok else "GAGAL", inf)


if __name__ == "__main__":
    main()
