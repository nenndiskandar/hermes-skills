#!/usr/bin/env python3
"""Rank OmniRoute models by real quality, not by metadata.

Usage:
  python3 smart-bench.py                      # bench every 1M-ctx chat model in /v1/models
  python3 smart-bench.py --models a/b c/d     # bench only these ids
  python3 smart-bench.py --min-ctx 1000000    # only models at or above this context

The verdict is score/5 on five questions that cheap flash models get wrong
(logic, Collatz, format-following, percentage trap, trailing-zero factorial),
run at temperature 0. Ties break on fewer completion tokens, then latency.

Output: one line per model, then the ranked table, then JSON at --out.
Serial by design: a parallel sweep through the gateway returns empty
`choices` that look like dead models, and inflates latency.
"""
import argparse
import json
import statistics
import time
import urllib.error
import urllib.request

DEFAULT_BASE = "http://127.0.0.1:20128"

QUESTIONS = [
    ("logic",
     "Di sebuah pulau, penduduk adalah ksatria (selalu jujur) atau penipu (selalu bohong). "
     "A berkata: 'B adalah penipu.' B berkata: 'A dan C sejenis.' Apa jenis C? "
     "Jawab satu kata di akhir: KSATRIA atau PENIPU.",
     lambda t: "ksatria" in t.lower()),
    ("collatz",
     "Fungsi f(n) = n//2 jika n genap, 3n+1 jika ganjil. Berapa langkah sampai mencapai 1 "
     "untuk n=27? Akhiri 'JAWAB: <angka>'.",
     lambda t: "111" in _tail(t)),
    ("format",
     "Tulis HANYA 3 kata yang berima dengan 'malam', dipisah koma, tanpa penjelasan lain.",
     lambda t: t.strip().count(",") >= 2
     and len([l for l in t.strip().splitlines() if l.strip()]) <= 2),
    ("persen",
     "Harga naik 20%, lalu didiskon 20% dari harga baru. Dibanding harga awal: "
     "lebih murah, lebih mahal, atau sama? Jawab satu kata.",
     lambda t: "murah" in t.lower() and "mahal" not in t.lower()),
    ("faktorial",
     "Berapa banyak digit nol di akhir 100! ? Akhiri 'JAWAB: <angka>'.",
     lambda t: "24" in _tail(t)),
]


def _tail(text):
    """Answer-bearing tail, so a long reasoning dump does not fake a match."""
    t = text or ""
    return t.split("JAWAB")[-1].replace(".", "").replace(",", "").replace(" ", "")


def load_key(env_path="/root/.omniroute/server.env"):
    for line in open(env_path):
        if line.startswith("OMNIROUTE_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit("OMNIROUTE_API_KEY not found in " + env_path)


def api(base, key, path, body=None):
    req = urllib.request.Request(base + path, method="POST" if body else "GET")
    req.add_header("Authorization", "Bearer " + key)
    data = None
    if body is not None:
        req.add_header("Content-Type", "application/json")
        data = json.dumps(body).encode()
    with urllib.request.urlopen(req, data, timeout=120) as r:
        return json.loads(r.read().decode())


def ask(base, key, model, prompt, max_tokens=1500):
    t0 = time.time()
    body = {"model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": 0}
    try:
        d = api(base, key, "/v1/chat/completions", body)
        txt = (d["choices"][0]["message"].get("content") or "").strip()
        return txt, d.get("usage", {}).get("completion_tokens", 0), time.time() - t0
    except urllib.error.HTTPError as e:
        return "ERR HTTP %s %s" % (e.code, e.read().decode()[:80]), 0, time.time() - t0
    except Exception as e:  # timeout, reset, empty body
        return "ERR %s" % str(e)[:80], 0, time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=DEFAULT_BASE)
    ap.add_argument("--env", default="/root/.omniroute/server.env")
    ap.add_argument("--models", nargs="*")
    ap.add_argument("--min-ctx", type=int, default=1000000)
    ap.add_argument("--out", default="/root/.hermes/state/smart-bench.json")
    ap.add_argument("--rounds", type=int, default=1)
    args = ap.parse_args()

    key = load_key(args.env)
    if args.models:
        models = args.models
    else:
        catalog = api(args.base, key, "/v1/models")["data"]
        models = [m["id"] for m in catalog
                  if (m.get("context_length") or 0) >= args.min_ctx
                  and m.get("owned_by") != "combo"],
    if not models:
        raise SystemExit("no candidate models")

    rows = []
    for m in models:
        score, tokens, lat, det = 0, 0, [], []
        for name, prompt, check in QUESTIONS:
            txt, ct, sec = ask(args.base, key, m, prompt)
            tokens += ct
            lat.append(sec)
            try:
                ok = bool(check(txt))
            except Exception:
                ok = False
            score += 1 if ok else 0
            det.append(name + (" OK" if ok else " X"))
            print("  %-45s %-10s %s %.1fs" % (m, name, "OK" if ok else "X", sec),
                  flush=True)
        row = {"model": m, "score": score, "tokens": tokens,
               "avg_lat": round(statistics.mean(lat), 2), "detail": det}
        rows.append(row)
        print("== %d/5 tok=%d avg=%.1fs %s" % (score, tokens, row["avg_lat"], m),
              flush=True)

    rows.sort(key=lambda r: (-r["score"], r["tokens"], r["avg_lat"]))
    json.dump(rows, open(args.out, "w"), indent=1)
    print("\n=== RANK (score desc, tokens asc, latency asc) ===")
    for r in rows:
        print("%d/5 tok=%5d avg=%6.1fs  %s" % (r["score"], r["tokens"],
                                               r["avg_lat"], r["model"]))
    print("\nwritten:", args.out)


if __name__ == "__main__":
    main()
