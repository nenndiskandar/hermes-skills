---
name: cf-manager-operations
description: "cf-manager zones, DNS, token, container and tunnel ops."
version: 1.0.0
author: Hermes Agent + USER
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [cloudflare, cf-manager, dns, docker, api-token]
---

# CF Manager Operations

## When to Use

User asks which domains are registered on their Cloudflare account, to add DNS records or tunnel hostnames, to inspect/rotate the Cloudflare API token, or reports that cf-manager is down / `/api/dns/domains` is empty / the `:3010` dashboard is broken.

cf-manager manages Cloudflare account `nendi` (`ACCOUNT-ID-CF...`). It also stores the tunnel ingress config used by `cloudflared-tunnel-operations`; for the ingress API payload shape see that skill.

For mapping domains to VMs/tunnels, the one-domain-per-VM rule, the "apex stays empty until ordered" rule, and DNS publish verification (`dig` against the zone NS, not the API), see `references/domain-vm-mapping.md`.

Before blaming credentials, tunnels or ingress for a name that will not resolve, read `references/blocked-subdomains.md` — Cloudflare silently refuses to publish some hostnames (`info`, `bansos`, `freepi` in some zones) while returning API success, and a CNAME can also fail because of its **target tunnel** rather than its name or zone. The control-name test in that file separates name-block / zone-block / tunnel-block; do not assume a whole zone is broken from one failed record.

## Container setup (known-good)

- Docker container `cf-manager`, image `ghcr.io/hefy2027/cf-manager:latest`, host `3010 -> container 3000`, data volume `/root/cf-manager/data:/app/data`, compose file `/root/cf-manager/docker-compose.yml`.
- `docker compose` v2 (v2.39.1) is installed at `/usr/local/lib/docker/cli-plugins/docker-compose`; the old `docker-compose` v1 binary is absent. If the plugin ever goes missing, reinstall it rather than rewriting the deployment as a bare `docker run`: `mkdir -p /usr/local/lib/docker/cli-plugins && curl -sSLo /usr/local/lib/docker/cli-plugins/docker-compose https://github.com/docker/compose/releases/download/v2.39.1/docker-compose-linux-x86_64 && chmod +x /usr/local/lib/docker/cli-plugins/docker-compose && docker compose version`.
- Required env vars on `docker run`: `ENCRYPTION_KEY`, `API_SECRET`, `DB_PATH=/app/data/cf-manager.db`, `LOG_DIR=/app/data/logs`. **Without `LOG_DIR` the logger defaults to `/data/` and the container crash-loops with `EACCES: permission denied, mkdir '/data/'`.**
- Public DNS is mandatory: compose `dns: [1.1.1.1, 8.8.8.8]` or `--dns 1.1.1.1 --dns 8.8.8.8`. The host resolver `192.168.1.1` (OpenWrt) cannot resolve `api.cloudflare.com` from inside the container -> `wget: bad address 'api.cloudflare.com'` -> every zones/tunnel call returns `Connection error` and `/api/dns/domains` returns `[]`.
- Host must have `net.ipv4.ip_forward=1`. If `resolv.conf` already lists 1.1.1.1 but requests still time out, check `cat /proc/sys/net/ipv4/ip_forward` — `0` means container egress is broken regardless of DNS. Runtime fix `echo 1 > /proc/sys/net/ipv4/ip_forward`; persist with `net.ipv4.ip_forward=1` in `/etc/sysctl.conf`.
- The stock entrypoint runs `chown -R node:node /app` on every start. With a large `node_modules` on the overlay this blocks node startup for minutes and makes health checks flap. Image `ghcr.io/hefy2027/cf-manager:nochown` (entrypoint drops the chown; host data volume pre-chowned to `1000:1000`) starts in seconds. Use it for predictable restarts. Do not kill the chown process by hand as a routine step — use the image.

## List zones — procedure

1. Local API: `curl -s -H 'Authorization: Bearer <API_SECRET>' -H 'User-Agent: Mozilla/5.0' http://127.0.0.1:3010/api/dns/domains`. Loopback needs no auth, but sending both headers works everywhere and avoids WAF surprises if the call goes through the public hostname.
2. `{"success":true,"data":[]}` does NOT mean the account has no domains. Check `tail /root/cf-manager/data/logs/app-*.log` for `Failed to fetch zones for account ... Connection error` and verify container DNS + ip_forward (above).
3. To answer the user regardless of container health, query the Cloudflare API directly from the HOST using the decrypted token (host DNS works even when container DNS is broken). Verify with `GET /user/tokens/verify`, then `GET /zones?per_page=50`.
4. Zone cache TTL is 5 minutes: after fixing the network, restart the container to clear a cached empty result instead of waiting.

## Token handling

- Token lives in `data/cf-manager.db` -> `accounts.api_token`, encrypted `aes-256-gcm`. Wire format `ivHex:encHex` with the 16-byte GCM tag appended to the ciphertext (older rows use `ivHex:tagHex:encHex`). Key is `ENCRYPTION_KEY` from the container env; a non-64-hex value is SHA-256 hashed to 32 bytes.
- Use `scripts/decrypt_cf_token.py` to recover the plaintext, then call the CF API from the host. The script needs `pycryptodome` (`python3 -m pip install pycryptodome`) AND the key passed in — it exits with `set ENCRYPTION_KEY env var` otherwise, and capturing that exit as "the token" produces a garbage header and a `6003 / 6111` rejection. Pull the key straight from the container and keep the result off the wire:
  ```bash
  KEY=$(docker inspect cf-manager --format '{{range .Config.Env}}{{println .}}{{end}}' | grep ^ENCRYPTION_KEY= | cut -d= -f2-)
  ENCRYPTION_KEY="$KEY" python3 scripts/decrypt_cf_token.py > /tmp/cftok && chmod 600 /tmp/cftok
  ```
  Then `-H "Authorization: Bearer $(cat /tmp/cftok)"`. A working token is ~40-53 chars and `GET /user/tokens/verify` returns `{"status":"active"}`.
- Record CRUD works BOTH ways: the local cf-manager API exposes it at `/api/dns/domains/<zone>/records` (GET list, POST create, PUT/DELETE `/records/<id>`) with the `API_SECRET` bearer — verified end-to-end for a full hostname rename done purely over loopback — and direct `api.cloudflare.com` with the decrypted token also works. Prefer loopback from the main host: no WAF, no token-decryption step.
- Never print the full token into chat. Report token id/status from `/user/tokens/verify` and only a short prefix if needed.
- A token rejected with `6003 / 6111 Invalid format for Authorization header` usually means a raw ciphertext was used instead of the decrypted value.

## Rename a tunnel (remote, no dashboard)

The `/accounts/{account_id}/tunnels/{id}` endpoint returns **405 "Method not allowed for this authentication scheme"** for PATCH/PUT with the scoped API token. Use the legacy `/cfd_tunnel/{id}` endpoint instead — it works with the same token:

- `PATCH https://api.cloudflare.com/client/v4/accounts/{account_id}/cfd_tunnel/{tunnel_id}` body `{"name":"<new>"}` → 200, `result.name` updated.
- Verify: `GET .../cfd_tunnel/{tunnel_id}` → `result.name`, and `GET http://127.0.0.1:3010/api/tunnels/accounts/1/tunnels` on cf-manager shows the new name with unchanged `healthy` status.
- Tunnel name is a display label only — ingress, DNS CNAMEs and live connections are unaffected; no restart needed.
- **Creating and deleting tunnels over the API**: `POST /accounts/{acc}/cfd_tunnel` with `{"name":...}` creates one; its connector token comes from `GET .../cfd_tunnel/{id}/token` (240-char JWT — capture to a file, never through terminal stdout, which redacts it). Deleting requires clearing connections first (`DELETE .../cfd_tunnel/{id}/connections`) then the tunnel itself; deleting a tunnel that still owns hostnames leaves them all `530`.

Tunnel names seen live (`GET /api/tunnels/accounts/1/tunnels`): `TUNNEL-MAIN-ID` = `main-host`, `TUNNEL-INSTABOX-ID` = `VM-AGENT-MAIN`, `TUNNEL-ID-VM1..` = `VM-NENZHXM`, `TUNNEL-ID-VM2..` = `VM-NENDI1996`, plus per-VM tunnels named by VM (`VM-ISKANA`, `VM-NAME2`) whose IDs change whenever the provider re-provisions that VM. Always read the live list before writing DNS or ingress — a remembered ID is the classic cause of a `530`.

## Add or migrate a hostname (DNS + ingress, two writes)

Both writes are mandatory; either one alone leaves the hostname dead.

1. Pick the target tunnel ID. The DNS CNAME content and the ingress rule MUST be on the same tunnel — a mismatch returns `530` even when every other hostname is green.
2. DNS CNAME — two equivalent paths: local `POST http://127.0.0.1:3010/api/dns/domains/<zone>/records` (API_SECRET bearer) or direct `POST https://api.cloudflare.com/client/v4/zones/{zone_id}/dns_records` (decrypted token); body `{"type":"CNAME","name":"<host>","content":"<tunnel_id>.cfargotunnel.com","proxied":true,"ttl":1}`. Deleting a hostname: `DELETE /api/dns/domains/<zone>/records/<record_id>` — GET the record list first to fetch the id. A rename = delete old record + create new + swap the ingress hostname, all through the same API.
3. Ingress: `GET http://127.0.0.1:3010/api/tunnels/accounts/1/tunnels/{tid}/config`, insert the rule BEFORE the `http_status:404` catch-all, then `PUT` the whole array as `{"ingress":[...]}` (full replace). Handle both response shapes: `data` may be the flat array or `data.config.ingress` — normalize before iterating or the loop silently edits nothing.
4. Verify with `curl https://<host>/`; allow ~15s for cloudflared to pull remote config before concluding failure.
5. Bulk domain migration (`*.old.zone` → `*.new.zone`): create all new CNAMEs first, then rename the `hostname` field in each ingress rule across every affected tunnel, then probe the new names. Leave the stale CNAMEs in the old zone in place and ask before deleting them — mass deletion is destructive and the user may still need a transition window. An old zone going dark also breaks anything hardcoding the host — after the tunnel work, grep the apps that link to those hosts (e.g. USER-portal, see `USER-portal-operations`) and repoint them, otherwise the tunnel is green while every button inside the app is dead.

## Remove a hostname cleanly (reverse of add)

When the user asks to stop/delete a service and retract its hostname, undo BOTH writes in this order: (1) `GET` the ingress config, filter the rule out, `PUT` the full array back; (2) `DELETE http://127.0.0.1:3010/api/dns/domains/<zone>/records/<record_id>` (fetch the id from the record list first). Verify with a second `GET .../config` that the hostname is gone and a second records `GET` that no DNS record remains. A `curl https://<host>/` right afterwards can still answer `404` from the tunnel catch-all on cached CF edge even when DNS is gone — do not re-add anything; the name goes `000`/NXDOMAIN after propagation.

## Tear down a temporary deployment completely

When the user asks to "stop + delete clone + clean up": order is (1) `docker compose down -v --remove-orphans` from the deploy dir, with a manual backstop `docker rm -f <containers>; docker volume rm <vol>; docker network rm <net>` if compose output is empty but resources still exist; (2) `rm -rf` the deploy dir and any `/tmp/*openbot*` clones; (3) remove the hostname in BOTH places — filter the rule out of the tunnel ingress via `GET`/`PUT .../config`, then `DELETE /api/dns/domains/<zone>/records/<id>`; (4) verify with a second `GET .../config` that the rule is gone and a records `GET` that no DNS record remains. A `curl https://<host>/` right afterwards can still answer `404` from the tunnel catch-all on cached CF edge even when DNS is gone — do not re-add anything; the name goes `000`/NXDOMAIN after propagation.

## VM re-provisioned → its tunnel is replaced (hostname drops to 530)

When a sandbox is rebuilt, its connector can come back under a **new tunnel name and ID** (e.g. `VM-ISKANA-OLD` disappears, `VM-ISKANA` appears) and may carry a different zone's hostnames than before. The old DNS CNAME then points at a tunnel that no longer exists → `530` on every hostname on it, while `cloudflared` inside the VM still runs fine and the loopback port answers `200`.

Procedure:
1. `GET /api/tunnels/accounts/1/tunnels` — match by **name**, record the new ID.
2. `GET .../tunnels/{newID}/config` — read the ingress it currently serves (the VM may now own a different zone).
3. For each hostname to keep, `PUT .../zones/{zone}/dns_records/{record_id}` with `content: "<newID>.cfargotunnel.com"` — a POST would create a duplicate, so look up the record id first.
4. PUT the full ingress array for the new tunnel (rules before the `http_status:404` catch-all).
5. Probe each hostname with `curl -o /dev/null -w '%{http_code}'` until all `200`.

Also check the VM side before blaming DNS: a rebuilt VM may have lost `/etc/systemd/system/cloudflared.service` entirely while keeping the binary and `/etc/cloudflared/*-token` (sometimes several tokens, e.g. `cf-token` + a provider-specific one, with the unit named `cloudflared-<x>.service`). `systemctl list-unit-files | grep -i cloudflared` plus `pgrep -af 'cloudflared tunne[l]'` tells you whether it runs under a unit or as a stray manual process; a stray process keeps serving until reboot, so recreate the unit and enable it.

## Pitfalls

- Normalize the DNS record-list response before matching names: `data` may be a bare array or a dict wrapping a `records` array, and record names may come back bare (`kilo`) or fully qualified (`kilo.<zone>`) — handle all shapes and match both forms, or the existence check misses the record and you create a duplicate CNAME.
- Newly created CNAME can stay unresolved for a while even when the record is correct: if you queried the name *before* creating it, resolvers cached the NXDOMAIN for the zone's SOA negative TTL (up to ~30 min). Confirm the write with `GET /zones/{zone_id}/dns_records?name=<host>` instead of re-running `dig`, and judge the rule from the ingress config — a `000` right after a successful POST is not a failed write.
- `530` on a hostname right after a DNS or ingress change = CNAME target tunnel ID ≠ tunnel whose ingress serves that hostname. Compare both before touching the tunnel service; a green curl on a neighbour is not proof.
- Treat `[]` from `/api/dns/domains` as a connectivity fault first, an empty account second.
- A hostname with no DNS record returns `000` (does not resolve), not `404`/`530`; `DOMAIN_NOT_FOUND` from cf-manager means the zone is not in its (possibly stale/empty) zone list, not that the zone is missing from Cloudflare.
- A proxied CNAME that will not publish can also be **tunnel-specific**, not name- or zone-specific: same zone, same hostname pattern, a random control name pointing at tunnel A resolves while the requested name (and any control name) pointing at tunnel B stays NXDOMAIN, and a plain CNAME to `example.com` or a non-proxied CNAME to tunnel B publishes normally. Test in one pass — control name → tunnel A (publish?), control name → tunnel B (publish?), control → `example.com` — and when only tunnel B fails, stop editing DNS and create a fresh tunnel for that VM, then point the CNAMEs at the new ID.
- Tunnel token from the API is a ~240-char string, but anything routed through tool stdout gets redacted to `eyJhIj...` (15 chars) and will be written as a broken token if used directly. Fetch it with `curl -o <file>` and extract with a Python one-liner inside that same shell, then `scp` the file — cf-manager's `GET /api/tunnels/accounts/1/tunnels/{id}/token` → `.data.token` works the same way. A `POST /cfd_tunnel` response looks like it returns a token but it is already masked.
- Healthy answers vary by zone and app: `307` from OmniRoute, `302` from portal, `404` at the root of the bansos app. Judge tunnel health from CF API `status` + connection count, not from a single status code.
- When asked to "list the hosts/VMs and their links", output only the compact VM → link mapping that was asked for. Do not dump every legacy hostname in the account — the user has corrected this; extra rows read as answering the wrong question.
- Report result first, cause second, short. Ops users expect one batched diagnostic command per stage and early remediation, not a long running narrative.
