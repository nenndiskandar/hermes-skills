# Systemd Unit Templates

## Node app (USER-portal pattern)

```ini
[Unit]
Description=Iskan Portal - Status Dashboard
After=network.target network-online.target
Wants=network-online.target

[Service]
Type=simple
User=root
WorkingDirectory=/root/USER-portal
Environment=PORT=3005
Environment=NODE_ENV=production
Environment=PATH=/root/.nvm/versions/node/v22.23.3/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
ExecStart=/root/.nvm/versions/node/v22.23.3/bin/node server.js
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal
SyslogIdentifier=USER-portal

[Install]
WantedBy=multi-user.target
```

## OmniRoute gateway

```ini
[Unit]
Description=OmniRoute - AI Gateway Proxy (3.8.51)
After=network.target network-online.target
Wants=network-online.target

[Service]
Type=simple
User=root
WorkingDirectory=PATH-TO-OMNIROUTE
Environment=PORT=20128
Environment=NODE_ENV=production
Environment=PATH=/root/.nvm/versions/node/v22.23.3/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
ExecStart=/root/.nvm/versions/node/v22.23.3/bin/omniroute serve --port 20128 --no-open
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal
SyslogIdentifier=omniroute

[Install]
WantedBy=multi-user.target
```

## 9Router (existing reference)

```ini
[Unit]
Description=9Router MIBP - npm run start
After=network.target network-online.target
Wants=network-online.target

[Service]
Type=simple
User=root
WorkingDirectory=/root/9router-mibp-version
Environment=NODE_ENV=production
Environment=PATH=/root/.nvm/versions/node/v22.23.3/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
ExecStart=/root/.nvm/versions/node/v22.23.3/bin/npm run start
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal
SyslogIdentifier=9router-mibp

[Install]
WantedBy=multi-user.target
```

## Standalone binary daemon (freepi-bridge pattern)

```ini
[Unit]
Description=FreePi Bridge (OpenAI-compatible HTTP API for FreePi)
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/root
ExecStart=/root/.local/bin/freepi-bridge start
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

## User service (hermes-gateway)

User units live at `~/.config/systemd/user/<name>.service` and need linger:

```bash
loginctl enable-linger root
systemctl --user daemon-reload
systemctl --user enable --now hermes-gateway.service
loginctl show-user root | grep Linger  # must be yes
```

## Cloudflared quick tunnel (ephemeral, no account)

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
Extract the public URL with:
```bash
journalctl -u cloudflared-<app> --no-pager -n 20 | grep -E "trycloudflare|Your quick"
```
See `references/cloudflare-tunnel.md` for named-tunnel upgrade (stable DNS).

## Common commands

```bash
# Create (system scope) — use terminal heredoc, not write_file
cat > /etc/systemd/system/myapp.service <<'EOS'
[Unit]...
EOS
systemctl daemon-reload
systemctl enable myapp.service   # auto-boot
systemctl start myapp.service
systemctl status myapp --no-pager
journalctl -u myapp --no-pager -n 50
ss -tlnp | grep :3005
timeout 4 curl -s http://localhost:3005/api/health
```
