# Hostname → service health audit

Sweep every hostname registered in every tunnel ingress, so a single stale `service` port cannot hide
behind a green tunnel dashboard. A healthy tunnel says nothing about the origin port being right.

## Procedure

1. Pull the tunnel list, then `GET /api/tunnels/accounts/1/tunnels/{id}/config` for each, collecting
   `(hostname, service)` from `config.ingress`. `scripts/audit-tunnel-hostnames.py` does this and curls
   every hostname in parallel.
2. Read the code column, not just the failures:
   - `200` – fine
   - `302` / `307` – normal app redirect (portal, OmniRoute dashboard, clipper)
   - `401` – app-level auth (metacubex) – fine
   - `502` – connector is up but the origin port is dead or misrouted → see pitfall below
   - `404` – ambiguous: tunnel catch-all (hostname no longer in ingress) **or** the app's own 404
   - `000` / no DNS – record never published (see the apex/blocked-name notes)
3. For any 404/502, SSH to the owning host and separate the two cases:
   `ss -ltnp | grep :<port>` (is anything listening?) then `curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:<port>/health`.

## Pitfall: 502 means check the ingress port before the app

`502` from a tunneled hostname is almost always a port mismatch, not a crashed service. Compare the
`service` value in the tunnel config with `ss -ltnp` on that machine; the app may have moved (e.g. an
ingress still pointing at `:3000` while the service now binds `:3006`). Rewrite the ingress with the
config `PUT` instead of restarting the app, then re-curl.

## Pitfall: an app 404 at `/` is not a dead app

A backend-only service (API/server) answers `404` on `/` while `/health` returns `200`. Verify with
`/health` before "fixing" an app that is already up — and check process uptime (`ps -o etime`) to see
it has been serving for days.

## Pitfall: wildcard zones make deleted hostnames still resolve

In zones carrying `*.` → tunnel, a removed hostname keeps resolving to the edge and returns the
tunnel's catch-all `404`. DNS not being NXDOMAIN is therefore **not** evidence that cleanup failed —
verify against the ingress list (or the tunnel catch-all) instead of `dig` alone.

## Pitfall: check the hardware before debugging a media stack

A camera/stream hostname returning `502` with an empty output directory is usually a missing device:
`ls /dev/video*` first. No device means there is nothing to restart; removal of the hostname is the
honest fix.

## Machine health alongside the sweep

Per host: `df -h /`, `free -m`, `/proc/loadavg`, `systemctl --failed --no-legend`. A `systemctl
--failed` that reports 0 in a root shell can still hide user-scope failures — run `systemctl --user
--failed --no-legend` too. Leftover `app-org.chromium.Chromium-*.scope` entries are harmless debris
from headless browser runs, not a fault.
