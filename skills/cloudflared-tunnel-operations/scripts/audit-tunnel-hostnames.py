#!/usr/bin/env python3
"""Audit every hostname in every cf-manager tunnel ingress and report its HTTP code.

Usage:
    CFM_TOKEN=<bearer> python3 audit-tunnel-hostnames.py
    CFM_TOKEN=<bearer> python3 audit-tunnel-hostnames.py --base http://127.0.0.1:3010

The bearer is the cf-manager API token (the dashboard value), never the Cloudflare API token.
Prints: code | hostname | tunnel | service  — plus a summary of anything not in 200/302/307/401.
"""
import argparse
import concurrent.futures as futures
import json
import os
import subprocess
import urllib.request


def api(base, path):
    req = urllib.request.Request(base + path)
    req.add_header("Authorization", "Bearer " + os.environ["CFM_TOKEN"])
    req.add_header("User-Agent", "curl/8")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode())


def code_for(host):
    try:
        out = subprocess.run(
            ["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}",
             "--max-time", "15", f"https://{host}/"],
            capture_output=True, text=True, timeout=25,
        ).stdout.strip()
        return out or "000"
    except Exception:
        return "000"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:3010")
    ap.add_argument("--account", default="1")
    args = ap.parse_args()

    tunnels = api(args.base, f"/api/tunnels/accounts/{args.account}/tunnels")["data"]
    rows = []
    for t in tunnels:
        cfg = api(args.base, f"/api/tunnels/accounts/{args.account}/tunnels/{t['id']}/config")["data"]
        ingress = cfg if isinstance(cfg, list) else cfg.get("config", {}).get("ingress", [])
        for rule in ingress:
            host = rule.get("hostname")
            if host:
                rows.append((host, t["name"], rule.get("service", "")))

    with futures.ThreadPoolExecutor(max_workers=8) as pool:
        codes = list(pool.map(lambda r: code_for(r[0]), rows))

    ok = {"200", "301", "302", "307", "401"}
    for (host, name, service), code in sorted(zip(rows, codes), key=lambda x: x[1]):
        print(f"{code}  {host:34} {name:22} {service}")

    bad = [(c, h, n, s) for (h, n, s), c in zip(rows, codes) if c not in ok]
    print(f"\n{len(rows)} hostname, {len(bad)} perlu dicek:")
    for c, h, n, s in bad:
        print(f"  {c}  {h}  ({n} -> {s})")
    print("\n502 = cek port origin (ss -ltnp), 404 = cek /health app atau catch-all, "
          "000 = DNS belum terbit.")


if __name__ == "__main__":
    main()
