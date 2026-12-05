#!/usr/bin/env python3
"""Refresh Hermes's provider_models_cache.json from the configured gateways.

Scope comes from `custom_providers` in config.yaml: only providers listed there
are probed, because the picker only ever reads those. Writing a cache entry for
a gateway that is no longer configured invents a phantom provider.

Writes BOTH cache key shapes per provider (the picker reads whichever matches
the current config form):
    custom:<name>              e.g. custom:omniroute
    custom:<base_url>#<fp>     e.g. custom:http://127.0.0.1:20128/v1#<blake2b16>

No Hermes imports -> no ruamel/venv dependency.

Usage: python3 scripts/refresh-model-cache.py [--cache PATH] [--dry-run] [--prune]
"""

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request

# Known gateways on this host: (name, base_url, env var with the bearer, port marker).
# Used only as a fallback when config.yaml cannot be parsed, and to identify keys
# that --prune may remove.
KNOWN_GATEWAYS = [
    ("9router", "http://127.0.0.1:20127/v1", None, ":20127"),
    ("omniroute", "http://127.0.0.1:20128/v1", "OMNIROUTE_API_KEY", ":20128"),
]
DEFAULT_CACHE = os.path.expanduser("~/.hermes/provider_models_cache.json")
DEFAULT_ENV = os.path.expanduser("~/.hermes/.env")
DEFAULT_CONFIG = os.path.expanduser("~/.hermes/config.yaml")


def load_env(path):
    env = {}
    try:
        with open(path) as fh:
            for line in fh:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip()
    except OSError:
        pass
    return env


def configured_providers(config_path):
    """[(name, base_url, key_env)] from custom_providers, parsed without yaml.

    Returns [] when the file or block is missing, so the caller can fall back.
    """
    try:
        with open(config_path) as fh:
            text = fh.read()
    except OSError:
        return []

    out, cur, in_block = [], {}, False
    for line in text.splitlines():
        if not in_block:
            if line.startswith("custom_providers:"):
                in_block = True
            continue
        # A new top-level key ends the block.
        if line and not line[0].isspace() and not line.startswith("-"):
            break
        s = line.strip()
        if s.startswith("- "):
            if cur.get("name") and cur.get("base_url"):
                out.append((cur["name"], cur["base_url"], cur.get("key_env")))
            cur = {}
            s = s[2:]
        if ":" in s:
            k, v = s.split(":", 1)
            k, v = k.strip(), v.strip().strip('"\'')
            if k in ("name", "base_url", "key_env") and v:
                cur[k] = v
    if cur.get("name") and cur.get("base_url"):
        out.append((cur["name"], cur["base_url"], cur.get("key_env")))
    return out


def fetch_ids(base_url, token, timeout=20):
    req = urllib.request.Request(base_url.rstrip("/") + "/models")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read())
    return [m["id"] for m in payload.get("data", []) if isinstance(m, dict) and "id" in m]


def prune_unconfigured(cache, names, bases):
    removed = []
    for key in list(cache):
        for kn, kb, _, port in KNOWN_GATEWAYS:
            if key == "custom:" + kn or key.startswith(f"custom:{kb}#") or port in key:
                if kn in names or any(port in b for b in bases):
                    continue
                removed.append(key)
                del cache[key]
                break
    return removed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=DEFAULT_CACHE)
    ap.add_argument("--env", default=DEFAULT_ENV)
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--prune", action="store_true",
                    help="delete cache keys for gateways no longer in custom_providers")
    args = ap.parse_args()

    env = load_env(args.env)
    providers = configured_providers(args.config)
    if not providers:
        print("config.yaml: custom_providers unreadable, falling back to known gateways",
              file=sys.stderr)
        providers = [(n, b, e) for n, b, e, _ in KNOWN_GATEWAYS]
    else:
        print("config.yaml custom_providers: " + ", ".join(n for n, _, _ in providers),
              file=sys.stderr)

    try:
        with open(args.cache) as fh:
            cache = json.load(fh)
    except (OSError, ValueError):
        cache = {}

    now = int(time.time())
    summary = {}

    for name, base_url, key_env in providers:
        token = env.get(key_env, "") if key_env else None
        try:
            models = fetch_ids(base_url, token)
        except Exception as exc:  # gateway down / auth / timeout
            print(f"{name}: SKIP ({exc})", file=sys.stderr)
            continue
        fp = hashlib.blake2b(json.dumps(models, sort_keys=True).encode(),
                             digest_size=16).hexdigest()[:16]
        entry = {"models": models, "fp": fp, "at": now, "ttl": 3600}
        cache["custom:" + name] = dict(entry)
        cache[f"custom:{base_url.rstrip('/')}#{fp}"] = dict(entry)
        summary[name] = len(models)

    removed = []
    if args.prune:
        removed = prune_unconfigured(cache,
                                     {n for n, _, _ in providers},
                                     {b.rstrip("/") for _, b, _ in providers})

    if args.dry_run:
        print(json.dumps({"refreshed": summary, "pruned": removed}, indent=2))
        return 0

    with open(args.cache, "w") as fh:
        json.dump(cache, fh, indent=2)

    for name, count in summary.items():
        print(f"{name}: {count} models")
    for key in removed:
        print(f"pruned: {key}")
    return 0 if summary else 1


if __name__ == "__main__":
    raise SystemExit(main())
