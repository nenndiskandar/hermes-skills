#!/usr/bin/env python3
"""Resumable live probe of every model exposed by OmniRoute (:20128).

Why a script: a full catalog is 150-360 ids, each probe can burn 20-45s on a dead
upstream, so the sweep outlives an execute_code cell. Every result is one JSONL
line, so a kill (or the user saying stop) still leaves usable data and a re-run
resumes where it stopped.

Usage:
    python3 probe-models.py                     # probe everything not yet done
    python3 probe-models.py --out /tmp/p.jsonl   # custom result file
    python3 probe-models.py --workers 3 --timeout 25
    python3 probe-models.py --only kios 9r       # prefixes only
    python3 probe-models.py --retry-429          # serial re-probe of 429s
    python3 probe-models.py --report             # summarise the JSONL, no probing

Workers stay at 3 by default: 14 workers against one credential pool produces a
429 flood that looks like model failures. A bare 429 is re-probed serially before
it is recorded as the verdict.
"""
import argparse
import collections
import json
import os
import queue
import threading
import time
import urllib.error
import urllib.request

DEFAULT_BASE = "http://127.0.0.1:20128/v1"
DEFAULT_OUT = "/root/.hermes/cache/scratch/probe_models.jsonl"
NON_CHAT = ("embedding", "-image", "nano-banana", "robotics", "computer-use", "deep-research")


def api_key():
    """Prefer OMNIROUTE_API_KEY from ~/.hermes/.env (grep, not `source`)."""
    env = "/root/.hermes/.env"
    if os.path.exists(env):
        for line in open(env):
            if line.startswith("OMNIROUTE_API_KEY="):
                return line.split("=", 1)[1].strip()
    return os.environ.get("OMNIROUTE_API_KEY", "")


def list_models(base, key):
    req = urllib.request.Request(base + "/models", headers={"Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return [m["id"] for m in json.loads(r.read()).get("data", [])]


def probe(base, key, model, timeout, retries=1):
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": "hi"}],
                       "max_tokens": 8}).encode()
    for attempt in range(retries + 1):
        req = urllib.request.Request(base + "/chat/completions", data=body,
                                     headers={"Authorization": f"Bearer {key}",
                                              "Content-Type": "application/json"})
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                r.read()
                return "ok", round(time.time() - t0, 1), None
        except urllib.error.HTTPError as e:
            body_txt = e.read(300).decode("utf-8", "ignore")
            if e.code == 429 and attempt < retries:
                time.sleep(3)
                continue
            return f"HTTP{e.code}", round(time.time() - t0, 1), body_txt[:160]
        except Exception as e:  # timeout / connection reset / TLS
            if attempt < retries:
                continue
            return type(e).__name__, round(time.time() - t0, 1), None
    return "HTTP429", 0.0, None


def load(out):
    rows = {}
    if os.path.exists(out):
        for line in open(out):
            try:
                r = json.loads(line)
                rows[r["id"]] = r
            except Exception:
                pass
    return rows


def report(out):
    rows = load(out)
    if not rows:
        print("belum ada hasil")
        return
    groups = collections.defaultdict(list)
    bad = collections.defaultdict(collections.Counter)
    for mid, r in rows.items():
        g = mid.split("/", 1)[0]
        if r["status"] == "ok":
            groups[g].append((mid, r.get("lat")))
        else:
            bad[g][r["status"]] += 1
    total_ok = sum(len(v) for v in groups.values())
    print(f"total diprobe: {len(rows)} | aktif: {total_ok} | gagal: {len(rows) - total_ok}")
    for g in sorted(groups, key=lambda x: -len(groups[x])):
        print(f"\n== {g} — {len(groups[g])} aktif")
        for mid, lat in sorted(groups[g], key=lambda x: (x[1] or 99)):
            print(f"  - {mid}  ({lat}s)")
    print("\n== gagal per grup")
    for g in sorted(bad):
        print(f"  {g}: {dict(bad[g])}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=DEFAULT_BASE)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--timeout", type=int, default=25)
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--retry-429", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--force", action="store_true", help="re-probe ids already recorded")
    a = ap.parse_args()

    if a.report:
        return report(a.out)

    key = api_key()
    models = list_models(a.base, key)
    if a.only:
        models = [m for m in models if m.split("/", 1)[0] in a.only]
    models = [m for m in models if not any(k in m.lower() for k in NON_CHAT)]

    done = load(a.out)
    if a.retry_429:
        todo = [m for m, r in done.items() if r["status"] in ("HTTP429", "TimeoutError")]
    else:
        todo = [m for m in models if a.force or m not in done]
    if not todo:
        print("tidak ada yang perlu diprobe")
        return report(a.out)

    print(f"todo {len(todo)} / {len(models)} katalog | workers={a.workers} timeout={a.timeout}s", flush=True)

    q = queue.Queue()
    for m in todo:
        q.put(m)
    lock = threading.Lock()

    def worker():
        while True:
            try:
                mid = q.get_nowait()
            except queue.Empty:
                return
            status, lat, body = probe(a.base, key, mid, a.timeout)
            with lock:
                with open(a.out, "a") as f:
                    f.write(json.dumps({"id": mid, "status": status, "lat": lat, "body": body}) + "\n")

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(max(1, a.workers))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    report(a.out)


if __name__ == "__main__":
    main()
