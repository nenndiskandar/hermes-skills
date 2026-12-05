#!/usr/bin/env python3
"""Auto-dapat key 2026-10-22 (Cohere, Mistral, Dahl, Pollinations) s/d masuk OmniRoute + lapor Telegram.

Hybrid: bagian yang murni HTTP (tempmail, instalasi key ke OmniRoute, laporan Telegram) dieksekusi
langsung; bagian akuisisi yang butuh browser (form Cohere/Mistral, fingerprint+ALLOCATE Dahl,
copy key) dieksekusi via browser_harness CDP kalau ada daemon aktif — kalau nggak, dicetak
langkah CDP-nya untuk dijalankan agen lewat browser_exec, lalu hasilnya disambung.

Run:
  python3 auto-acquire-providers.py all              # semua provider
  python3 auto-acquire-providers.py cohere mistral   # pilih
  python3 auto-acquire-providers.py dahl --no-browser # cetak langkah browser saja
  python3 auto-acquire-providers.py all --skip-dahl-via-browser --key-dahl dahl_xxx  # kunci Dahl diberi manual

Per-provider key disimpan ke /root/.hermes/secure/provider-keys.json (0600), lalu laporan
dikirim ke Telegram topik Laporan (group -1002101581321, thread 6321).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

OMNI = "http://127.0.0.1:20128"
ENV = "/root/.hermes/.env"
SECURE = "/root/.hermes/secure"
TG_CHAT = "-1002101581321"
TG_THREAD = 6321

# ----------------------------------------------------------------------------
# util dasar
# ----------------------------------------------------------------------------

def env_val(name):
    """Baca <name>=... dari /root/.hermes/.env — return value atau None."""
    txt = open(ENV).read()
    m = re.search(rf"(?m)^{re.escape(name)}=(.*)$", txt)
    if not m:
        return None
    return m.group(1).strip().strip('"').strip("'")


def curl(method, url, token=None, payload=None, timeout=120):
    cmd = ["curl", "-sS", "--max-time", str(timeout), "-X", method, url]
    if token:
        cmd += ["-H", f"Authorization: Bearer {token}"]
    if payload is not None:
        cmd += ["-H", "Content-Type: application/json", "-d", json.dumps(payload)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.stdout


def omni(method, path, payload=None, timeout=120):
    tok = env_val("OMNIROUTE_API_KEY")
    if not tok:
        sys.exit("OMNIROUTE_API_KEY tidak ada di " + ENV)
    return curl(method, OMNI + path, tok, payload, timeout)


def store_key(provider, key, cid):
    os.makedirs(SECURE, exist_ok=True)
    p = os.path.join(SECURE, "provider-keys.json")
    db = json.load(open(p)) if os.path.exists(p) else {}
    db[provider] = {"key": key, "connectionId": cid}
    with open(p, "w") as f:
        json.dump(db, f, indent=1)
    os.chmod(p, 0o600)
    return p


# ----------------------------------------------------------------------------
# 1) OmniRoute — pasang key (pure HTTP)
# ----------------------------------------------------------------------------

def install_key_omniroute(provider, name, key, priority=5, keep=True, model=None):
    """POST /api/providers (upsert) -> PATCH isActive -> test -> (chat). Idempoten."""
    raw = omni("POST", "/api/providers", {
        "provider": provider, "name": name, "authType": "apikey",
        "apiKey": key, "priority": priority, "isActive": True,
    })
    try:
        cid = json.loads(raw)["connection"]["id"]
    except Exception:
        return {"ok": False, "cid": None, "raw": raw[:300]}
    time.sleep(1)
    omni("PATCH", f"/api/providers/{cid}", {"isActive": True})
    test = omni("POST", f"/api/providers/{cid}/test", {})
    try:
        tj = json.loads(test)
        valid, lat = tj.get("valid", tj.get("ok")), tj.get("latencyMs")
    except Exception:
        valid, lat = None, None
    out = {"ok": True, "cid": cid, "valid": valid, "latencyMs": lat}
    if keep:
        out["keyfile"] = store_key(provider, key, cid)
    # uji satu chat (kalau ada model kandidat)
    cand = model
    if cand is None:
        try:
            ids = json.loads(omni("GET", "/v1/models"))["data"]
            cand = next((m["id"] for m in ids if m["id"].startswith(provider + "/")), None)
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


def install_pollinations():
    """Pollinations keyless: node + koneksi placeholder, tanpa key sama sekali."""
    tok = env_val("OMNIROUTE_API_KEY")
    # node
    nodes = omni("GET", "/api/provider-nodes")
    try:
        existing = json.loads(nodes).get("nodes", [])
    except Exception:
        existing = []
    node = next((n for n in existing if (n.get("prefix") or "").lower() == "plln"), None)
    if not node:
        raw = curl("POST", OMNI + "/api/provider-nodes", tok, {
            "type": "openai-compatible", "name": "Pollinations", "prefix": "plln",
            "apiType": "chat", "baseUrl": "https://text.pollinations.ai/openai"})
        try:
            node = json.loads(raw)
        except Exception:
            return {"ok": False, "raw": raw[:300]}
    return install_key_omniroute(node["id"] if isinstance(node, dict) and "id" in node else
                                 node[0]["id"], "Pollinations", "not-required")


# ----------------------------------------------------------------------------
# 2) Akuisisi — bagian HTTP yang jalan sendiri + langkah browser
# ----------------------------------------------------------------------------

def register_tempmail():
    """Buat inbox sekali pakai via api.tempmail.lol. Return (address, token)."""
    r = curl("POST", "https://api.tempmail.lol/v2/inbox/create", timeout=30)
    d = json.loads(r)
    return d["address"], d["token"]


def read_tempmail(token, first_only=True):
    """Baca email inbox (BACA SEKALI — GET kedua mengembalikan []). Return list email."""
    r = curl("GET", f"https://api.tempmail.lol/v2/inbox?token={token}", timeout=30)
    return json.loads(r).get("emails", [])


def dahl_browser_steps():
    """Langkah browser Dahl (di agent via browser_exec) — karena butuh clipboard hook.
    Return dict berisi snippet js()/cdp yang DIBUTUHKAN agen."""
    return {
        "url": "https://inference.dahl.global/account",
        "notes": ("1) buka URL; 2) Create account -> isi username saja; "
                  "3) key dimasking -> hook navigator.clipboard.writeText lalu klik Copy; "
                  "4) login dengan fingerprint (32-char) yang muncul; "
                  "5) dashboard -> ALLOCATE -> isi 100000000 via cdp Input.insertText -> klik tombol 'Allocate' terakhir; "
                  "6) hasil bisa langsung chat (sebelumnya insufficient_quota)."),
        "hook_clipboard": "(()=>{const o=navigator.clipboard.writeText;navigator.clipboard.writeText=(t)=>{window.__key=t;return o(t);};return 'hooked'})()",
        "fill_allocate": "cdp('Input.insertText', text='100000000')",
    }


# ----------------------------------------------------------------------------
# 3) Laporan ke Telegram topik Laporan
# ----------------------------------------------------------------------------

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
    ok_all, infos = True, []
    for part in split_text(text):
        payload = json.dumps({"chat_id": TG_CHAT, "text": part,
                              "message_thread_id": TG_THREAD,
                              "disable_web_page_preview": True})
        out = curl("POST", f"https://api.telegram.org/bot{token}/sendMessage", payload=json.loads(payload), timeout=30)
        try:
            ok = json.loads(out).get("ok", False)
        except Exception:
            ok = False
        if not ok:
            ok_all = False; infos.append(out[:150])
        time.sleep(1.2)
    return ok_all, " ; ".join(infos)[:160] if not ok_all else "OK"


# ----------------------------------------------------------------------------
# 4) Orkestrasi per provider
# ----------------------------------------------------------------------------

def run(provider, args, report):
    if provider == "cohere":
        # Browser diperlukan untuk form + email confirm + trial key (lihat SKILL.md section 3)
        report.append("cohere: akuisisi = browser (form + SendGrid token + onboarding + trial key), "
                      "lalu install_key_omniroute('cohere','Cohere',key). Detail langkah di skill.")
        if args.key_cohere:
            r = install_key_omniroute("cohere", "Cohere", args.key_cohere)
            report.append(f"cohere: install {'OK' if r['ok'] else 'GAGAL ' + r.get('raw','')} "
                          f"(test={r.get('valid')}, {r.get('latencyMs')}ms, chat={r.get('chat')})")
        return

    if provider == "mistral":
        report.append("mistral: akuisisi = browser (form + kode 6 digit via cdp insertText + new key), "
                      "lalu install_key_omniroute('mistral','Mistral',key). Detail di SKILL.md section 4.")
        if args.key_mistral:
            r = install_key_omniroute("mistral", "Mistral", args.key_mistral)
            report.append(f"mistral: install {'OK' if r['ok'] else 'GAGAL ' + r.get('raw','')} "
                          f"(test={r.get('valid')}, {r.get('latencyMs')}ms, chat={r.get('chat')})")
        return

    if provider == "dahl":
        report.append("dahl: akuisisi = browser, TANPA email (username + fingerprint).")
        if args.key_dahl:
            r = install_key_omniroute("dahl", "Dahl", args.key_dahl)
            report.append(f"dahl: install {'OK' if r['ok'] else 'GAGAL ' + r.get('raw','')} "
                          f"(test={r.get('valid')}, {r.get('latencyMs')}ms, chat={r.get('chat')})")
        else:
            report.append("dahl: langkah browser ->")
            for k, v in dahl_browser_steps().items():
                report.append(f"  {k}: {v}")
        return

    if provider == "pollinations":
        r = install_pollinations()
        report.append(f"pollinations: install {'OK' if r['ok'] else 'GAGAL ' + r.get('raw','')} "
                      f"(test={r.get('valid')}, chat={r.get('chat')})")
        return


PROVIDERS = ["cohere", "mistral", "dahl", "pollinations"]


def main():
    ap = argparse.ArgumentParser(description="Automasi dapat key + masuk OmniRoute + lapor Telegram")
    ap.add_argument("providers", nargs="+", help="cohere mistral dahl pollinations | all")
    ap.add_argument("--key-cohere", help="beri key cohere langsung")
    ap.add_argument("--key-mistral", help="beri key mistral langsung")
    ap.add_argument("--key-dahl", help="beri key dahl langsung")
    ap.add_argument("--no-telegram", action="store_true", help="jangan kirim ke TG")
    args = ap.parse_args()

    wanted = PROVIDERS if "all" in args.providers else args.providers
    report = [f"Auto-acquire + install OmniRoute — {time.strftime('%Y-%m-%d %H:%M')}",
              "=" * 44]
    for p in wanted:
        run(p, args, report)

    text = "\n".join(report)
    print(text)
    if not args.no_telegram:
        ok, info = send_telegram(text)
        print("\n[telegram]", "OK" if ok else "GAGAL", info)


if __name__ == "__main__":
    main()
