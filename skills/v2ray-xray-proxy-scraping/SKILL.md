---
name: v2ray-xray-proxy-scraping
description: Use when bypassing Cloudflare WAF blocks via Xray proxy.
version: 1.0.0
author: Hermes Agent
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [proxy, v2ray, xray, vmess, cloudflare, scraper, puppeteer, socks5]
---

# V2Ray / Xray Proxy Scraping & Cloudflare Bypass

Use when a scraper or backend encounters strict Cloudflare blocks (403 Forbidden / Challenge) due to datacenter/cloud IP restrictions, and needs to route traffic through a residential or proxy server (VMess/VLESS/SOCKS5/HTTP).

## Procedure

1. **Download and Unzip Xray-core**:
   ```bash
   curl -L -o xray.zip https://github.com/XTLS/Xray-core/releases/download/v1.8.24/Xray-linux-64.zip
   unzip -o xray.zip -d xray-bin
   ```

2. **Configure Xray Client (`xray-config.json`)**:
   Set up local SOCKS5 and HTTP inbounds coupled with the remote proxy outbound (e.g. VMess with WebSocket + TLS):
   ```json
   {
     "log": { "loglevel": "warning" },
     "inbounds": [
       { "port": 10808, "listen": "127.0.0.1", "protocol": "socks", "settings": { "udp": true } },
       { "port": 10809, "listen": "127.0.0.1", "protocol": "http", "settings": {} }
     ],
     "outbounds": [
       {
         "protocol": "vmess",
         "settings": {
           "vnext": [{
             "address": "PROXY_SERVER_ADDRESS",
             "port": 443,
             "users": [{ "id": "UUID", "alterId": 0, "security": "auto" }]
           }]
         },
         "streamSettings": {
           "network": "ws",
           "security": "tls",
           "tlsSettings": { "serverName": "SNI_DOMAIN", "allowInsecure": false },
           "wsSettings": {
             "path": "/websocket-path",
             "headers": { "Host": "SNI_DOMAIN" }
           }
         }
       },
       { "protocol": "freedom", "tag": "direct" }
     ]
   }
   ```

3. **Run Xray Daemon**:
   ```bash
   xray -config xray-config.json &
   ```

4. **Configure Puppeteer Proxy Argument**:
   Pass `--proxy-server=socks5://127.0.0.1:10808` in Puppeteer launch arguments (`args` array):
   ```typescript
   this.browser = await puppeteer.launch({
     headless: true,
     args: [
       '--no-sandbox',
       '--proxy-server=socks5://127.0.0.1:10808',
     ],
   });
   ```

## Pitfalls & Rules

- **Cloudflare Datacenter Blocks**: Cloudflare often blocks cloud/datacenter IPs with 403 Forbidden or Turnstile challenges. Routing Puppeteer through a SOCKS5/HTTP local proxy backed by a VMess/VLESS outbound successfully routes traffic through residential or proxy IPs.
- **SOCKS5 vs HTTP proxy in Puppeteer**: Use `--proxy-server=socks5://127.0.0.1:10808` directly in Chromium/Puppeteer launch arguments for stable socket proxying.
