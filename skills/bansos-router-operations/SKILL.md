---
name: bansos-router-operations
description: "Use when managing bansos-router: patch, update, verify."
version: 1.0.0
author: USER
license: MIT
metadata:
  hermes:
    tags: [bansos-router, systemd, cloudflare-tunnel, patch]
    related_skills: [vm-credentials, cloudflared-tunnel-operations]
---

# Bansos-Router Operations

## When to Use

- The bansos-router dashboard/UI is down or returns error codes via a domain.
- You need to upgrade bansos-router to a newer release on the host or Instabox VMs.
- Settings must be reachable by LAN IP but blocked from the public Cloudflare domain.
- Cloudflare tunnel returns 502 for bansos domains and DNS refresh fails.

## Procedure

### 1. Diagnose health
```
systemctl status bansos-router --no-pager
curl -s -o /dev/null -w "local: %{http_code}\n" http://127.0.0.1:17070/healthz
curl -s -o /dev/null -w "web.id: %{http_code}\n" --max-time 20 https://bansos.DOMAIN-NENDI-WEB-ID/healthz
curl -s -o /dev/null -w "my.id: %{http_code}\n" --max-time 20 https://bansos.DOMAIN-NENDI-MY-ID/healthz
```

### 2. Patch dist/cli/index.js
Patch `/root/.nvm/versions/node/v22.23.3/lib/node_modules/bansos-router/dist/cli/index.js` (host) or `PATH-TO-BANSOS-ROUTER/dist/cli/index.js` (VM Instabox):

**a) Bypass host/origin guards** so Cloudflare Tunnel domain traffic reaches the UI:
- `if (!isHostTrusted(req))` -> `if (false)`
- `if (method === "POST" && !isOriginTrusted(req))` -> `if (false)`

**b) Rewrite `handleAdmin`** to block settings via public domain but allow IP/LAN:
Replace the `if (!isLoopbackBind(...))` block with host-header-based check:
```javascript
const admHost = String(req.headers.host || "").toLowerCase();
const admIsLocal = ["192.168.", "10.", "172.", "127.", "localhost", "[::1]", "169.254."].some(function (p) { return admHost.startsWith(p); });
if (!admIsLocal) {
  return { status: 403, body: { error: { message: "settings cannot be changed via public domain" } } };
}
```

**c) Hide GitHub footer link** in the built UI JS bundle under `dist/ui/assets/`:
Add `hidden` to the className of the element with `aria-label` `GitHub Repository`.

### 3. Update to latest version
Host:
```
cd /root/bansos-router
git checkout -- package-lock.json
git pull origin main
npm install --ignore-scripts
npm run build
INST=/root/.nvm/versions/node/v22.23.3/lib/node_modules/bansos-router
cp dist/cli/index.js $INST/dist/cli/index.js
rm -rf $INST/dist/ui && cp -r dist/ui $INST/dist/ui
cp package.json $INST/package.json
chmod +x $INST/dist/cli/index.js
systemctl restart bansos-router
```

Instabox VMs (build in place, no node_modules copy needed):
```
ssh instabox 'cd PATH-TO-BANSOS-ROUTER && git checkout -- package-lock.json 2>/dev/null && git pull origin main && npm install --ignore-scripts && npm run build && sudo systemctl restart bansos-router'
```
Re-apply the step-2 patches afterward (the build wipes them). Fleet-update pattern that works: write the update script + patch script to `/tmp/` on the main host, scp BOTH to each VM's `/tmp/`, then `ssh <vm> "bash /tmp/script"` in a loop — the patch script must take the dist path as argv (`python3 /tmp/patch_bansos.py PATH-TO-BANSOS-ROUTER/dist/cli/index.js`); a hard-coded main-host path in the script fails on VMs with `IndexError: list index out of range`. Verify each VM's result inside the loop (service active + healthz) instead of trusting the loop's exit code — an SSH drop mid-batch silently skips a VM.

Current fleet state: host + all 5 Instabox VMs run the same version (`node -e "console.log(require('./package.json').version)"` in the repo dir reports it); the local main-host catalog differs from VM catalogs (main host serves `hy4-flash-free`-style ids, VMs serve `flint-40b-free`) — test the local `bansos/` prefix with a model id from `/v1/models`, not the VM model list.

### 4. Verify
```
systemctl is-active bansos-router
systemctl show bansos-router -p NRestarts --value
curl -s -o /dev/null -w "local: %{http_code}\n" http://127.0.0.1:17070/healthz
curl -s -o /dev/null -w "public models: %{http_code}\n" https://bansos.DOMAIN-NENDI-WEB-ID/v1/models   # expect 200; 530 right after a restart = cloudflared reconnecting, wait 15s and re-curl before touching ingress/DNS
curl -s -o /dev/null -w "domain config: %{http_code}\n" https://bansos.DOMAIN-NENDI-WEB-ID/bansos/config                      # expect 403
curl -s -o /dev/null -w "IP config: %{http_code}\n" -H 'Host: IP-LAN-MAIN:17070' http://127.0.0.1:17070/bansos/config   # expect 200
```

### 5. DNS fix (if Cloudflare Tunnel 502s)
If `/etc/resolv.conf` points at a dead resolver (e.g. `192.168.10.1` while the wlan interface is linkdown), write:
```
nameserver 192.168.1.1
nameserver 1.1.1.1
nameserver 8.8.8.8
options timeout:2 attempts:2
```
Save a copy as `/etc/resolv.conf.manual` first, then `systemctl restart cloudflared`. Symptom: cloudflared logs `Failed to refresh DNS local resolver ... i/o timeout` and curl to the domain returns `000`.

## Pitfalls

- **Patch wiped on rebuild**: `npm run build` regenerates `dist/cli/index.js` from source and overwrites manual patches. Always re-apply patches after a build, then restart.
- **Heredoc escaping breaks inline Python**: nested quotes/backslashes in `python3 -c '...'` or unquoted heredocs cause `bash: syntax error near unexpected token`. Write the patch script to a file with a quoted heredoc (`cat > /tmp/patch.py <<'PYEOF'`) and run `python3 /tmp/patch.py`.
- **Do not hoist functions to fix ReferenceErrors**: moving `sendJson`/`validatePath`/`clientDisconnectSignal` declarations above their use produces `SyntaxError: Unexpected reserved word` at the top-level `await main2()`; replacing the offending guard call with `if (false)` is safe.
- **Instabox has no `/root/.nvm` path**: the daemon runs `node dist/cli/index.js` from `WorkingDirectory=PATH-TO-BANSOS-ROUTER`; copy/build there, not from the host's global node_modules.
- **`rsync` is absent on Instabox**: use `sudo cp` for file copies.

## User Preferences

- **Settings guard**: access via public Cloudflare domain -> 403; via LAN IP/loopback -> 200.
- **GitHub footer link hidden** in the web UI.
- **Concise output**, no emoji spam; report status as a compact table or labelled lines.
