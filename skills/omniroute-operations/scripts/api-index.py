#!/usr/bin/env python3
"""Dump / grep the OmniRoute endpoint catalog (GET /api/openapi/spec).

The spec is NOT OpenAPI: top-level keys are info/servers/tags/endpoints/schemas.
`paths` does not exist. Iterate endpoints[] (method, path, tags, summary).

Usage:
  api-index.py                       # tag-grouped index -> stdout
  api-index.py -o /tmp/index.txt     # write to file
  api-index.py -g combo              # endpoints whose path/summary/tags match
  api-index.py --tags                # tag list with counts
  api-index.py --spec /path/spec.json  # offline copy instead of fetching
"""
import argparse, collections, json, os, sys, urllib.request

BASE = os.environ.get("OMNIROUTE_URL", "http://127.0.0.1:20128")


def api_key():
    k = os.environ.get("OMNIROUTE_API_KEY")
    if k:
        return k
    for line in open("/root/.hermes/.env"):
        if line.startswith("OMNIROUTE_API_KEY="):
            return line.strip().split("=", 1)[1]
    sys.exit("OMNIROUTE_API_KEY not found (env or /root/.hermes/.env)")


def load(path):
    if path:
        return json.load(open(path))
    req = urllib.request.Request(BASE + "/api/openapi/spec",
                                 headers={"Authorization": "Bearer " + api_key()})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--out")
    ap.add_argument("-g", "--grep")
    ap.add_argument("--tags", action="store_true")
    ap.add_argument("--spec")
    a = ap.parse_args()

    spec = load(a.spec)
    eps = spec.get("endpoints") or []
    if not eps:
        sys.exit("no endpoints[] in spec - wrong payload (not OpenAPI paths)")
    ver = (spec.get("info") or {}).get("version", "?")
    bytag = collections.defaultdict(list)
    for e in eps:
        for t in (e.get("tags") or ["(none)"]):
            bytag[t].append(e)

    out = []
    if a.tags:
        out.append(f"OmniRoute API {ver} - {len(eps)} endpoints, {len(bytag)} tags")
        for t, rows in sorted(bytag.items(), key=lambda kv: -len(kv[1])):
            out.append(f"{len(rows):5d}  {t}")
    elif a.grep:
        q = a.grep.lower()
        for e in sorted(eps, key=lambda x: x["path"]):
            hay = " ".join([e.get("path", ""), e.get("summary", ""), " ".join(e.get("tags") or [])]).lower()
            if q in hay:
                out.append(f"{e['method']:6s} {e['path']}  - {e.get('summary','')} [{','.join(e.get('tags') or [])}]")
        out.insert(0, f"match '{a.grep}' in {ver}:")
    else:
        out.append(f"OmniRoute API {ver} - {len(eps)} endpoints, {len(bytag)} tags")
        out.append("")
        for t in sorted(bytag):
            out.append(f"== {t} ({len(bytag[t])})")
            for e in sorted(bytag[t], key=lambda x: x["path"]):
                out.append(f"  {e['method']:6s} {e['path']}  - {e.get('summary','')}")
            out.append("")

    text = "\n".join(out)
    if a.out:
        open(a.out, "w").write(text)
        print(f"{len(eps)} endpoints / {len(bytag)} tags -> {a.out}")
    else:
        print(text)


if __name__ == "__main__":
    main()
