#!/usr/bin/env python3
"""Combo health sweep: tes semua combo auto/* OmniRoute, lapor ms / timeout / gagal.

POST /api/models/test {providerId, modelId} = probe internal OmniRoute; satu call per
combo, hasil ms / timeout / gagal. Report dikirim sendiri ke Telegram topik Laporan
(HTML <pre>); cron stdout diam kecuali kegagalan kirim (cetak 'GAGAL ...').

State delta (turun/pulih vs run sebelumnya) disimpan di
/root/.hermes/state/combo-health-prev.json.

  python3 combo-health.py     # probe 4 worker paralel, kirim TG, exit
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = "http://127.0.0.1:20128"
ENV = "/root/.hermes/.env"
TG_CHAT = "-1002101581321"
TG_THREAD = "6321"
WORKERS = 4
TIMEOUT = 30  # detik per probe; lewat ini = TIMEOUT

STATE = "/root/.hermes/state/combo-health-prev.json"


def env_key(name):
    for line in open(ENV):
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip()
    return ""


KEY = env_key("OMNIROUTE_API_KEY")
TG_TOKEN = env_key("TELEGRAM_BOT_TOKEN")


def call(path, body=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        BASE + path, data=data, method="POST" if data else "GET",
        headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def probe(mid):
    pid, _, rest = mid.partition("/")
    t0 = time.time()
    try:
        body = call("/api/models/test", {"providerId": pid, "modelId": rest}, timeout=TIMEOUT)
        ms = body.get("latencyMs") or int((time.time() - t0) * 1000)
        if body.get("status") == "ok":
            return mid, ms, "ok", ""
        err = str(body.get("error", ""))[:120].replace("\n", " ")
    except Exception as e:
        ms = int((time.time() - t0) * 1000)
        err = str(e)[:120].replace("\n", " ")
    low = err.lower()
    if "timeout" in low or "timed out" in low or ms >= TIMEOUT * 1000:
        return mid, ms, "timeout", err
    return mid, ms, "gagal", err


def main():
    ids = sorted(m["id"] for m in call("/v1/models", timeout=30).get("data", [])
                 if m["id"].startswith("auto/"))
    if not ids:
        print("GAGAL: /v1/models tidak mengembalikan combo auto/*")
        return
    results = []
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(probe, i): i for i in ids}
        for f in as_completed(futs):
            results.append(f.result())
    results.sort(key=lambda r: (r[2] != "ok", r[1]))

    ok = [r for r in results if r[2] == "ok"]
    bad = [r for r in results if r[2] != "ok"]

    # delta vs run sebelumnya
    prev = {}
    if os.path.exists(STATE):
        try:
            prev = json.load(open(STATE))
        except Exception:
            prev = {}
    now = {r[0]: r[2] for r in results}
    recovered = sorted(k for k in now if prev.get(k) not in (None, "ok") and now[k] == "ok")
    degraded = sorted(k for k in now if prev.get(k) == "ok" and now[k] != "ok")
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(now, open(STATE, "w"))

    now_wib = time.strftime("%d %b %H:%M WIB", time.gmtime(time.time() + 7 * 3600))
    lines = [f"COMBO HEALTH OMNIROUTE — {now_wib}",
             f"OK {len(ok)}/{len(results)}"
             + (f" | TIMEOUT {sum(1 for r in bad if r[2]=='timeout')}" if bad else "")
             + (f" | GAGAL {sum(1 for r in bad if r[2]=='gagal')}" if bad else "")]
    for mid, ms, verdict, err in results:
        if verdict == "ok":
            lines.append(f"✅ {mid:<28} {ms:>6} ms")
        else:
            tag = "⏱ TIMEOUT" if verdict == "timeout" else "❌ GAGAL"
            extra = f" — {err[:60]}" if err else ""
            lines.append(f"⚠️ {mid:<28} {tag} ({ms} ms){extra}")
    if degraded:
        lines.append("Turun: " + ", ".join(degraded))
    if recovered:
        lines.append("Pulih: " + ", ".join(recovered))

    # Telegram 4096 cap: potong per baris, tiap bagian jadi pesan sendiri
    parts, cur = [], ""
    for ln in lines:
        cand = (cur + "\n" + ln) if cur else ln
        if len(cand) > 3900:
            parts.append(cur)
            cur = ln
        else:
            cur = cand
    parts.append(cur)
    fail = None
    for p in parts:
        payload = json.dumps({
            "chat_id": TG_CHAT, "message_thread_id": int(TG_THREAD),
            "text": "<pre>" + p + "</pre>", "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }).encode()
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
            data=payload, method="POST",
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                resp = json.loads(r.read())
            if not resp.get("ok"):
                fail = str(resp)[:200]
        except Exception as e:
            fail = str(e)[:200]
    if fail:
        print(f"GAGAL kirim Telegram: {fail}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"GAGAL: {e}")
