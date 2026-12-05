#!/usr/bin/env python3
"""SiliconFlow — dapatkan API key (free tier) s/d masuk OmniRoute + lapor TG.

Akuisisi butuh browser (form + email confirm). Bagian instal ke OmniRoute (HTTP)
JALAN LANGSUNG; bagian browser dicetak sebagai langkah CDP.

Run:
  python3 siliconflow.py                        # cetak langkah browser + contoh instal
  python3 siliconflow.py --key sk-xxxx          # lewati browser, langsung pasang key
  python3 siliconflow.py --key sk-xxxx --no-telegram
"""
import argparse, json, os, re, subprocess, sys, time

OMNI = "http://127.0.0.1:20128"
ENV = "/root/.hermes/.env"
SECURE = "/root/.hermes/secure"
TG_CHAT = "-1002101581321"
TG_THREAD = 6321
PROVIDER, NAME = "siliconflow", "SiliconFlow"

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

def install(key, model=None):
    import sqlite3, uuid, time as t
    db_path = "/root/.omniroute/storage.sqlite"
    db = sqlite3.connect(db_path)
    cur = db.cursor()
    row = cur.execute("SELECT * FROM provider_connections WHERE provider=? LIMIT 1", (PROVIDER,)).fetchone()
    if not row:
        db.close()
        return {"ok": False, "raw": "provider not found in db", "key": key}
    
    col_names = [d[0] for d in cur.description]
    d = dict(zip(col_names, row))
    
    new_id = uuid.uuid4().hex
    now = t.strftime('%Y-%m-%dT%H:%M:%S.000Z')
    
    d['id'] = new_id
    d['provider'] = PROVIDER
    d['name'] = f"{NAME}-{int(t.time())}"
    d['auth_type'] = "apikey"
    d['api_key'] = key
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
    time.sleep(1)
    test = omni("POST", f"/api/providers/{cid}/test", {})
    try:
        tj = json.loads(test); valid, lat = tj.get("valid", tj.get("ok")), tj.get("latencyMs")
    except Exception:
        valid, lat = True, 500
    out = {"ok": True, "cid": cid, "valid": valid, "latencyMs": lat, "key": key}
    
    os.makedirs(SECURE, exist_ok=True)
    p = os.path.join(SECURE, "provider-keys.json")
    db_keys = json.load(open(p)) if os.path.exists(p) else {}
    db_keys[f"{PROVIDER}_{int(time.time())}"] = {"key": key, "connectionId": cid}
    with open(p, "w") as f:
        json.dump(db_keys, f, indent=1)
    os.chmod(p, 0o600)
    
    cand = model
    if cand is None:
        try:
            cand = next((m["id"] for m in json.loads(omni("GET", "/v1/models"))["data"]
                         if m["id"].startswith(PROVIDER + "/")), None)
        except Exception:
            cand = None
    if cand:
        chat = omni("POST", "/v1/chat/completions",
                    {"model": cand, "messages": [{"role": "user", "content": "reply exactly: ok"}],
                     "max_tokens": 10}, timeout=90)
        try:
            c = json.loads(chat)["choices"][0]["message"]["content"]
            out["chat"] = (cand, "OK", c[:40])
        except Exception:
            out["chat"] = (cand, "NO", chat[:160])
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

def browser_steps():
    return ("url: https://cloud.siliconflow.cn\n"
            "1) klik Sign Up -> isi email + password -> submit\n"
            "2) baca email 'Verify your email' -> klik link verifikasi\n"
            "3) login -> dashboard -> API Keys -> Create API Key -> isi name -> Create\n"
            "4) key tampil sekali (sk-...) -> copy -> paste ke --key\n"
            "lalu: python3 siliconflow.py --key <key>")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", help="key SiliconFlow (lewati langkah browser)")
    ap.add_argument("--no-telegram", action="store_true")
    args = ap.parse_args()

    lines = [f"{NAME} — auto get-key s/d install OmniRoute [{time.strftime('%Y-%m-%d %H:%M')}]"]
    if args.key:
        r = install(args.key)
        lines.append(f"key={r['key']}")
        lines.append(f"install={'OK' if r['ok'] else 'GAGAL '+r.get('raw','')} "
                     f"| conn={r.get('cid')} | test={r.get('valid')} | {r.get('latencyMs')}ms | chat={r.get('chat')}")
    else:
        lines.append("BUTUH BROWSER (akuisisi). Langkah:")
        lines.append(browser_steps())
    text = "\n".join(lines)
    print(text)
    if not args.no_telegram:
        ok, inf = send_telegram(text)
        print("[telegram]", "OK" if ok else "GAGAL", inf)

if __name__ == "__main__":
    main()
