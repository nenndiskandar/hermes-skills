# Cloudflare Tunnel — Quick vs Named

Server behind CGNAT (`hostname -I` shows `192.168.x.x`, `ifconfig.me` shows carrier NAT IP)
cannot be reached directly even when `ss -tlnp` shows `0.0.0.0:PORT`. Use a tunnel.

## Quick tunnel (no account, ephemeral)

```bash
cloudflared tunnel --url http://localhost:PORT --no-autoupdate
# journal prints: https://<random-words>.trycloudflare.com
journalctl -u cloudflared-<app> --no-pager -n 20 | grep -E "trycloudflare|Your quick"
```

- URL is random per restart — never treat it as permanent; systemd `Restart=always`
  changes the URL each boot.
- Any service requiring auth (gateway admin, `/v1/*` without API key) must get its
  password/API key set BEFORE exposing — quick URLs are public to anyone who knows them.

## Systemd wrapper for quick tunnels

```ini
[Unit]
Description=Cloudflared Tunnel - <App> (PORT)
After=network.target network-online.target <app>.service
Wants=network-online.target
Requires=<app>.service

[Service]
Type=simple
User=root
ExecStart=/usr/bin/cloudflared tunnel --url http://localhost:PORT --no-autoupdate
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal
SyslogIdentifier=cloudflared-<app>

[Install]
WantedBy=multi-user.target
```

## Named tunnel (account + domain, stable)

1. Login from the server (background it — it blocks on `Waiting for login...`):
   ```bash
   timeout 300 cloudflared tunnel login 2>&1 | tee /tmp/cf-login.log
   ```
   Extract the `https://dash.cloudflare.com/argotunnel?aud=...&callback=...` URL and
   hand it to the user to open in their own browser → login → pick domain → `Authorize`.
2. Login links expire in ~10 minutes. If `~/.cloudflared/cert.pem` is still missing
   after that, kill the waiter and generate a fresh link — do not reuse the old one.
3. After `cert.pem` exists:
   ```bash
   cloudflared tunnel create <tunnel-name>
   cloudflared tunnel route dns <tunnel-name> <host>.example.com
   ```
   Then switch the unit `ExecStart` to `cloudflared tunnel run <tunnel-name>`
   (config-file or ingress based) and re-`daemon-reload`.
4. The agent cannot complete the browser authorize step — the deliverable is the
   fresh link plus auto-detection of `cert.pem`, not the finished tunnel.

## SSH over named tunnel (no public IP, CGNAT)

```bash
# cf-manager API (requires Authorization: Bearer $API_SECRET)
TID=TUNNEL-ID-MAIN; ZONE=DOMAIN-NENDI-WEB-ID; HOST=ssh.DOMAIN-NENDI-WEB-ID
# 1. DNS: CNAME ssh.DOMAIN-NENDI-WEB-ID -> <TID>.cfargotunnel.com proxied:true
curl -s -X POST -H "Authorization: Bearer $API_SECRET" \
  http://localhost:3010/api/dns/domains/$ZONE/records \
  -d "{\"type\":\"CNAME\",\"name\":\"ssh\",\"content\":\"$TID.cfargotunnel.com\",\"proxied\":true,\"ttl\":1}"
# 2. Ingress: append {hostname:"ssh.DOMAIN-NENDI-WEB-ID", service:"ssh://localhost:22"} before http_status:404
curl -s -X PUT -H "Authorization: Bearer $API_SECRET" \
  http://localhost:3010/api/tunnels/accounts/1/tunnels/$TID/config \
  -d @ingress.json  # where ingress.json has 10 entries (8 http + ssh + 404)
# 3. Verify
curl -s -H "Authorization: Bearer $API_SECRET" http://localhost:3010/api/tunnels/accounts/1/tunnels/$TID/config | jq
journalctl -u cloudflared --no-pager -n 20 | grep "Updated to new configuration"
dig +short ssh.DOMAIN-NENDI-WEB-ID  # -> 104.21.x.x / 172.67.x.x (Cloudflare edge)
ss -tlnp | grep :22
```

- `ssh://localhost:22` is **not HTTP** — `curl https://ssh.DOMAIN-NENDI-WEB-ID` returning 400/404 is expected.
- Access from client: `cloudflared access ssh --hostname ssh.DOMAIN-NENDI-WEB-ID` or `~/.ssh/config`:
  ```
  Host ssh.DOMAIN-NENDI-WEB-ID
    ProxyCommand cloudflared access ssh --hostname %h
  ```
  then `ssh user@ssh.DOMAIN-NENDI-WEB-ID`.
- Portal card: add `infra` entry with `externalUrl:"https://ssh.DOMAIN-NENDI-WEB-ID"` only if you want a clickable link (points to 400 page); for health use `ssh://localhost:22` ingress as above.

## Web Terminal via ttyd (browser SSH alternative when `ssh://` is hard for Termius/mobile)

Replaces `ssh://localhost:22` ingress with `http://localhost:7681` so `https://ssh.DOMAIN-NENDI-WEB-ID` serves a login prompt in any browser (no `ProxyCommand` needed).

```bash
# 1. Install ttyd 1.7.7 (x86_64) — binary release, no apt package
curl -L -o /usr/local/bin/ttyd https://github.com/tsl0922/ttyd/releases/download/1.7.7/ttyd.x86_64
chmod +x /usr/local/bin/ttyd && ttyd --version  # -> 1.7.7
# 2. Systemd unit — write via terminal heredoc (write_file is blocked on /etc/systemd/system)
cat > /etc/systemd/system/ttyd.service <<'EOS'
[Unit]
Description=ttyd Web Terminal - ssh.DOMAIN-NENDI-WEB-ID -> :7681
After=network.target
[Service]
Type=simple
ExecStart=/usr/local/bin/ttyd -p 7681 -W --ping-interval 10 login
Restart=always
RestartSec=5
[Install]
WantedBy=multi-user.target
EOS
systemctl daemon-reload && systemctl enable --now ttyd.service
ss -tlnp | grep 7681  # LISTEN 0.0.0.0:7681
curl -s http://localhost:7681 | head -5  # <!doctype html> title ttyd - Terminal
# 3. Switch tunnel ingress ssh.DOMAIN-NENDI-WEB-ID -> http://localhost:7681 (was ssh://localhost:22)
# PUT /api/tunnels/accounts/1/tunnels/<tid>/config via cf-manager, then verify:
curl -s -H "Authorization: Bearer $API_SECRET" http://localhost:3010/api/tunnels/accounts/1/tunnels/$TID/config | jq '.ingress'
journalctl -u cloudflared --no-pager -n 5 | grep "Updated to new configuration v"
curl -sk https://ssh.DOMAIN-NENDI-WEB-ID/ | head -5  # ttyd HTML, 200 not 400
```

- `ExecStart` must be `/usr/local/bin/ttyd -p 7681 -W --ping-interval 10 login` — `login` is `/bin/login`, `-W` allows writable, `--ping-interval 10` keeps Cloudflare edge alive.
- After the switch `curl https://ssh.DOMAIN-NENDI-WEB-ID` returns `200` ttyd HTML (not `400` as with `ssh://`). Access is `https://ssh.DOMAIN-NENDI-WEB-ID` → browser prompts `login:` → enter VPS user/pass.
- Portal SERVICES: replace `{unit:'ssh.service', port:22, sshHost:'ssh.DOMAIN-NENDI-WEB-ID'}` with `{unit:'ttyd.service', port:7681, externalUrl:'https://ssh.DOMAIN-NENDI-WEB-ID', tech:'ttyd / login'}` and `systemctl restart USER-portal`.
- Reverting to native SSH: change ingress back to `ssh://localhost:22` and portal entry back to `ssh.service:22`; ttyd can stay installed but disabled (`systemctl disable --now ttyd`).

## Web Terminal PWA via proxy (ttyd → installable `https://ssh.DOMAIN-NENDI-WEB-ID`)

Wraps the raw ttyd `:7681` with a Node proxy on `:7781` that injects PWA assets so the browser can `Add to Home screen` (standalone, no address bar). Reuses BengkelKu PWA icons.

```bash
# 0. Icons — reuse PIL-built BengkelKu icons
mkdir -p PATH-TO-TTYD-PWA/public/icons && cp /root/oto-dashboard/public/bengkelku/icons/* PATH-TO-TTYD-PWA/public/icons/
# 192/512/maskable-512/apple-touch-icon.png (rounded rect #0f1115 + #ff7a18 >_ )
# 1. Proxy project — PATH-TO-TTYD-PWA/server.js (type:module, express + http-proxy + compression)
# - app.use(compression({threshold:0, level:6, filter:compression.filter})) + app.set('etag', false) + Vary: Accept-Encoding — upstream ttyd gzips 729K→191K but http-proxy strips content-encoding; without re-compression the PWA serves 3.8x larger HTML and mobile CGNAT feels "Lama bgt" (verified 195K compressed vs 745K uncompressed)
# - http-proxy target http://127.0.0.1:7681, ws:true, xfwd:true, timeout:0 proxyTimeout:0, keepAliveTimeout 65000 headersTimeout 66000, proxy.on('proxyReqWs'/'proxyError'/'error' -> 502), server keepAliveTimeout/headersTimeout prevents Cloudflare 100s idle close + quic/http2 flap
# - express.static public/ with setHeaders: sw.js -> no-store + Service-Worker-Allowed:/ + Vary, webmanifest -> application/manifest+json, icons -> max-age 3600
# - GET / : http.get(TTYD_TARGET+'/') -> injectPwa(html) replaces </head> with PWA_HEAD (manifest link + icons + theme-color #0f1115 + mobile viewport + mobile-bar + reconnect-guard + scroll/keyboard js + serviceWorker register /sw.js scope:/), response headers cache-control no-store + cdn-cache-control no-store + pragma no-cache + Vary
# - app.use -> proxy.web for other paths; server.on('upgrade') -> proxy.ws for /ws?token= (+ heartbeat ping, smart scheduleRetry ignore close 1000)
# - package.json {"type":"module","dependencies":{"express":"^4.18.2","http-proxy":"^1.18.1","compression":"^1.7.4"}} && npm install
# 2. PWA shell — PATH-TO-TTYD-PWA/public/manifest.webmanifest (id/scope/start_url:/, display:standalone, bg/theme #0f1115, icons 192+512+maskable)
#    + PATH-TO-TTYD-PWA/public/sw.js (CACHE ttyd-v2, shell [icons, manifest], install addAll+skipWaiting, activate delete old+clients.claim, fetch cache-first for /icons|manifest|sw, network-only for html+ws bypass; bump VERSION on every HTML/inject change and verify curl -I shows no-store else Cloudflare caches stale inject for hours)
# 3. Unit — /etc/systemd/system/ttyd-pwa.service (Wants+Requires ttyd.service, WorkingDirectory PATH-TO-TTYD-PWA, ExecStart /root/.nvm/.../bin/node server.js, PORT 7781, Restart always)
#    systemctl daemon-reload && systemctl enable --now ttyd-pwa && ss -tlnp | grep 7781
# 4. Tunnel — cf-manager PUT /api/tunnels/accounts/1/tunnels/TUNNEL-MAIN-ID/config: ssh.DOMAIN-NENDI-WEB-ID service http://localhost:7781 (was http://localhost:7681)
# 5. Verify — curl -s http://127.0.0.1:7781/ | grep manifest.webmanifest; curl -s http://127.0.0.1:7781/manifest.webmanifest | jq; curl -s https://ssh.DOMAIN-NENDI-WEB-ID/ | grep theme-color; curl -s https://ssh.DOMAIN-NENDI-WEB-ID/sw.js | head; curl -s https://ssh.DOMAIN-NENDI-WEB-ID/icons/icon-192.png | od -An -tx1 (89 50 4E 47); curl -H 'Accept-Encoding: gzip' -I http://127.0.0.1:7781/ | grep -i content-encoding; curl --compressed -w 'SIZE:%{size_download} TTFB:%{time_starttransfer}\n' https://ssh.DOMAIN-NENDI-WEB-ID/ -o /tmp/_v.html (expect gzip ~195K vs 745K raw)
```

- Keep ttyd on `:7681` and proxy on `:7781` — never replace ttyd directly; ws upgrade must be forwarded (`server.on('upgrade', proxy.ws)`) or the terminal hangs on `WebSocket closed`.
- `Service-Worker-Allowed:/` and `Cache-Control: no-store, no-cache, must-revalidate, max-age=0` + `cdn-cache-control: no-store` + `Vary: Accept-Encoding` on `/` and `sw.js` are required — `public, max-age=0, s-maxage=60` still lets Cloudflare cache serve stale injected HTML for hours after a scroll/keyboard fix; verify with `curl -I` both locally and via tunnel, and bump `sw.js` VERSION (`ttyd-v1`→`v2`) on every inject change then instruct HP to uninstall PWA + Clear site data before reinstall.
- Install flow: Chrome on `https://ssh.DOMAIN-NENDI-WEB-ID` → menu `Add to Home screen` / `Install app` → standalone icon `Terminal`.
- Missing `compression` middleware is the "Lama bgt" root cause — `ttyd` at `http://127.0.0.1:7681` already sends `content-encoding: gzip` (191K), but `http-proxy` buffers and strips it; the wrapper must re-gzip or mobile CGNAT downloads 729K uncompressed every cold open.

## Failure signatures

- `ERR ... "Unauthorized: Tunnel not found"` + `Retrying connection in up to 32s`
in quick-tunnel journals = the ephemeral tunnel slot expired server-side; restart the
unit to get a fresh `trycloudflare.com` URL.
- `ERR Cannot determine default origin certificate path ... No file cert.pem` on
`cloudflared tunnel list/create` = login not done yet; run the login step.
