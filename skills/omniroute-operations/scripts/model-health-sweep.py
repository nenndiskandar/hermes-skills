#!/usr/bin/env python3
"""Health-sweep every /v1/models id through OmniRoute's own probe endpoint.

POST /api/models/test {"providerId": <prefix>, "modelId": <rest of id>} is the
cheapest liveness check: the gateway makes the upstream call and returns a
structured verdict, so no hand-rolled chat/completions per id.

Writes one JSONL line per model and resumes from that file, so a killed run
keeps its data.

  python3 model-health-sweep.py                        # sweep (4 workers, 25s)
  python3 model-health-sweep.py --prefix kios --gap 13 # serial, rate-limited upstream
  python3 model-health-sweep.py --report               # grouped, fastest-first

Verdicts: ok | gone (404) | error (upstream body quoted) | busy (transient after
retries) | rate_limited.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = os.environ.get("OMNIROUTE_URL", "http://127.0.0.1:20128")
OUT = "/root/.hermes/cache/scratch/health_sweep.jsonl"
TRANSIENT = ("429", "rate limit", "503", "no available channel", "timeout", "cooling", "all targets were skipped")


def api_key():
    key = os.environ.get("OMNIROUTE_API_KEY")
    if key:
        return key
    for line in open("/root/.hermes/.env"):
        if line.startswith("OMNIROUTE_API_KEY="):
            return line.split("=", 1)[1].strip()
    sys.exit("OMNIROUTE_API_KEY not found (env or /root/.hermes/.env)")


KEY = api_key()


def call(path, body=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method="POST" if data else "GET",
                                 headers={"Authorization": "Bearer " + KEY,
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def model_ids():
    return [m["id"] for m in call("/v1/models", timeout=30).get("data", [])]


def probe(mid, retries=2, timeout=25):
    pid, _, rest = mid.partition("/")
    if not rest:
        return {"id": mid, "provider": pid, "verdict": "error", "lat": 0.0, "error": "id has no prefix"}
    err = ""
    for attempt in range(retries + 1):
        t0 = time.time()
        try:
            body = call("/api/models/test", {"providerId": pid, "modelId": rest}, timeout=timeout)
            lat = round(time.time() - t0, 1)
            if body.get("status") == "ok":
                return {"id": mid, "provider": pid, "verdict": "ok", "lat": lat, "error": ""}
            err = str(body.get("error", ""))[:180]
        except urllib.error.HTTPError as e:
            lat = round(time.time() - t0, 1)
            err = e.read().decode(errors="replace")[:180]
        except Exception as e:  # timeout, reset, ...
            lat = round(time.time() - t0, 1)
            err = str(e)[:180]
        low = err.lower()
        verdict = "gone" if ("404" in low or "model not found" in low or "model_not_found" in low) else None
        if verdict:
            return {"id": mid, "provider": pid, "verdict": verdict, "lat": lat, "error": err}
        if "429" in low or "rate limit" in low:
            verdict = "rate_limited"
        if any(t in low for t in TRANSIENT) and attempt < retries:
            time.sleep(5 * (attempt + 1))
            continue
        return {"id": mid, "provider": pid, "verdict": verdict or "error", "lat": lat, "error": err}
    return {"id": mid, "provider": pid, "verdict": "busy", "lat": 0.0, "error": err}


def done_ids(path):
    ids = set()
    if os.path.exists(path):
        for line in open(path):
            try:
                ids.add(json.loads(line)["id"])
            except Exception:
                pass
    return ids


def sweep(prefixes, workers, timeout, gap, out):
    ids = [i for i in model_ids() if not prefixes or i.split("/")[0] in prefixes]
    seen = done_ids(out)
    todo = [i for i in ids if i not in seen]
    print(f"total {len(ids)} | done {len(seen)} | todo {len(todo)}", flush=True)
    with open(out, "a") as f:
        if gap:
            for mid in todo:
                rec = probe(mid, timeout=timeout)
                f.write(json.dumps(rec) + "\n")
                f.flush()
                print(rec["verdict"], mid, rec["lat"], rec["error"][:70], flush=True)
                time.sleep(gap)
        else:
            with ThreadPoolExecutor(max_workers=workers) as ex:
                futs = {ex.submit(probe, mid, 2, timeout): mid for mid in todo}
                for fut in as_completed(futs):
                    rec = fut.result()
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
                    print(rec["verdict"], rec["id"], rec["lat"], rec["error"][:70], flush=True)
    print("done", flush=True)


def report(out):
    rows = [json.loads(l) for l in open(out)]
    groups = {}
    for r in rows:
        groups.setdefault(r.get("provider", r["id"].split("/")[0]), []).append(r)
    for p, rs in sorted(groups.items()):
        ok = sorted((r for r in rs if r["verdict"] == "ok"), key=lambda r: r["lat"])
        bad = [r["verdict"] for r in rs if r["verdict"] != "ok"]
        print(f"{p}: {len(ok)}/{len(rs)} ok" + (f" | failures {bad}" if bad else ""))
        for r in ok:
            print(f"  {r['lat']:5.1f}s {r['id']}")
    dead = [r for r in rows if r["verdict"] in ("gone", "busy")]
    if dead:
        print("\nperlu re-probe serial / mati permanen:")
        for r in sorted(dead, key=lambda r: r["id"]):
            print(f"  {r['verdict']:11s} {r['id']}  {r['error'][:70]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4, help="parallel probes (keep <= 4; more manufactures 429s)")
    ap.add_argument("--timeout", type=int, default=25)
    ap.add_argument("--gap", type=float, default=0, help="seconds between probes; >0 runs serially")
    ap.add_argument("--prefix", action="append", default=[], help="only these prefixes (repeatable)")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    if a.report:
        report(a.out)
    else:
        sweep(set(a.prefix), a.workers, a.timeout, a.gap, a.out)


if __name__ == "__main__":
    main()
