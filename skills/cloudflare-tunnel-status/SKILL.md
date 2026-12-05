---
name: cloudflare-tunnel-status
description: "Verify cloudflared tunnel and public domain status."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [cloudflare, tunnel, network, systemd]
    related_skills: []
---

# Cloudflare Tunnel Status Verification

## When to Use
Use when the user asks to check cloudflared, verify a tunnel is up, find what domain a tunnel exposes, or confirm a public domain is reachable via a Cloudflare Tunnel.

## Procedure (always, in order)

1. **Binary and version.** Run `which cloudflared` and `cloudflared version`. Note both paths if present (commonly `/usr/local/bin/cloudflared` and `/data/home/bin/cloudflared`).
2. **Running process.** Run `ps aux | grep -i cloudflared | grep -v grep`. Confirm a `tunnel run` or `tunnel --token-file` process is active and note its PID.
3. **Systemd service.** Run `systemctl status cloudflared` and `systemctl is-active cloudflared`. Confirm `active (running)` and `enabled`.
4. **Service unit.** Read `/etc/systemd/system/cloudflared.service`. Extract the `ExecStart` command — token-based tunnels use `--token-file PATH-TO-CF-TOKEN`; config-based tunnels use `--config /path/to/config.yml`.
5. **Token file.** Run `sudo cat PATH-TO-CF-TOKEN` (root-only, mode 600). Decode the JWT: header+payload fields `a` = account ID, `t` = tunnel ID. The token carries account + tunnel IDs only — **never** the domain mapping.
6. **Local config check.** List `/etc/cloudflared/` and `~/.cloudflared/`. Absence of `config.yml`/`cert.pem` confirms a token-only tunnel; no ingress rules or hostname mapping exist on disk.
7. **List tunnels (expect failure).** Run `cloudflared tunnel list`. For token-only tunnels it errors: `Cannot determine default origin certificate path. No file cert.pem...`. This is expected, **not** a failure — token tunnels don't need a local cert.
8. **Listening ports.** Run `ss -tlnp` to see what local service the tunnel is proxying (e.g. Ollama on 11434, a web app on 3000/8000). If nothing relevant listens, the tunnel may be up but its origin is down.
9. **DNS resolution.** From Python: `socket.gethostbyname(domain)`. Confirm it resolves to a Cloudflare edge IP (172.67.x.x / 104.x.x.x range).
10. **HTTP/HTTPS verification.** `GET http://<domain>` and `GET https://<domain>` with a browser UA. Confirm HTTP 200 and `Server: cloudflare` / `cf-cache-status` headers.

## Pitfalls (generalizable rules)

- `cloudflared tunnel list` errors on token-only tunnels — do not treat the cert.pem error as a tunnel failure; it means the tunnel is token-driven and the domain lives in Cloudflare Zero Trust dashboard, not locally.
- Use Cloudflare v4 API with a Personal Access Token (PAT) and Zone ID to automate CNAME DNS records creation and Cloudflare Tunnel ingress rules configuration via Python scripts rather than manual dashboard interaction.
- The JWT token contains account ID and tunnel ID only; the public domain mapping is **not** on this machine. To find the domain, check Cloudflare Zero Trust → Networks → Tunnels, or resolve/curl candidate domains.
- No local `config.yml` means no ingress rules on disk; do not grep `/etc/cloudflared` for hostname mappings — they won't exist.
- Journalctl for cloudflared may return no entries due to group permissions; absence of logs is not evidence the service is down.

## User preferences

- Report: binary version, service state, tunnel ID/account ID, domain (if verified), and whether it's serving — plain claims, no filler.
- Match reply length to weight of the ask; do not narrate tool calls the user can see.
- Do not soften with 'Great question' or 'I'd be happy to'.

## references/

- `references/domain-verification-recipe.md` — reusable recipe for resolving + curling a candidate tunnel domain to confirm it maps to this tunnel.

## scripts/

- `scripts/verify-tunnel-domain.py` — deterministic probe: resolves a domain to Cloudflare edge IP and GETs http/https, prints status and server header.
