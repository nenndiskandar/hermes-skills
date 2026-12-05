# Xray E2E Verification & Flag-Grouped Reporting

## Overview

A port connectivity test (`socket.create_connection`) produces massive false positives on CDN domains (e.g. CloudFront, Cloudflare): the edge IP responds on port 80/443 even when the upstream backend is completely dead (tested: 0/54 public CloudFront nodes routed real traffic). End-to-end verification through a real client is required whenever the user requests nodes that are "beneran connect" or "verified alive".

## Setup Standalone Xray

Download and unpack Xray-core directly into the scratch space:
```bash
cd /root/.hermes/cache/scratch
mkdir -p xraytest && cd xraytest
curl -sL -o xray.zip https://github.com/XTLS/Xray-core/releases/latest/download/Xray-linux-64.zip
unzip -o xray.zip >/dev/null 2>&1
chmod +x ./xray
```

## Critical Pitfall: Xray 26.x+ `allowInsecure` Deprecation

In Xray 26.3.x+, `"allowInsecure": true` was removed from `tlsSettings` and `realitySettings`.
- **Symptom:** Xray exits immediately with:
  `Failed to build TLS config. > common/errors: The feature "allowInsecure" has been removed and migrated to "pinnedPeerCertSha256".`
- **Fix:** Do NOT specify `"allowInsecure": true` in `tlsSettings`. Simply specify `"serverName": sni_or_host` and optional `"fingerprint": "chrome"`.

## Outbound Conversion Reference

### 1. VLESS (WebSocket / HTTPUpgrade / gRPC / Reality)
```json
{
  "protocol": "vless",
  "settings": {
    "vnext": [{
      "address": "<hostname_or_ip>",
      "port": 443,
      "users": [{"id": "<uuid>", "encryption": "none", "flow": "<flow>"}]
    }]
  },
  "streamSettings": {
    "network": "ws",
    "security": "tls",
    "wsSettings": {
      "path": "/",
      "headers": {"Host": "<sni_or_host>"}
    },
    "tlsSettings": {
      "serverName": "<sni_or_host>",
      "fingerprint": "chrome"
    }
  }
}
```

### 2. VMess (from base64 json)
Decode `vmess://<base64>` into JSON dict `j`:
```json
{
  "protocol": "vmess",
  "settings": {
    "vnext": [{
      "address": j["add"],
      "port": int(j["port"]),
      "users": [{
        "id": j["id"],
        "alterId": int(j.get("aid", 0)),
        "security": j.get("scy", "auto")
      }]
    }]
  },
  "streamSettings": {
    "network": j.get("net", "tcp"),
    "security": j.get("tls", "none")
  }
}
```

### 3. Trojan
```json
{
  "protocol": "trojan",
  "settings": {
    "servers": [{
      "address": "<hostname_or_ip>",
      "port": 443,
      "password": "<unquoted_password>"
    }]
  },
  "streamSettings": {
    "network": "ws",
    "security": "tls",
    "tlsSettings": {"serverName": "<sni_or_host>"}
  }
}
```

## E2E Testing Workflow

1. Start Xray with a local SOCKS5 inbound (port e.g. 20088) and the single outbound node being tested.
2. Probe `https://www.gstatic.com/generate_204` through SOCKS5:
   ```bash
   curl -s -x socks5h://127.0.0.1:20088 -o /dev/null -w '%{http_code}' --max-time 12 https://www.gstatic.com/generate_204
   ```
3. HTTP 204 or 200 = **CONNECT (working node)**. HTTP 000 / timeout = dead backend.
4. Kill Xray process before testing next node, or allocate disjoint ports in a `ThreadPoolExecutor`.

## Presentation: Grouping by Country Flag Emoji

User explicitly prefers structured output tagged with country flag emojis over flat unorganized lists:
- Extract country ISO code from remark (`#...`):
  ```python
  import re
  from urllib.parse import unquote
  def country(u):
      r = unquote(u.split('#', 1)[1]) if '#' in u else ''
      # Match 2-letter uppercase or flag emoji
      m = re.search(r'[\U0001F1E6-\U0001F1FF]{2}', r)
      if m:
          cps = [ord(c) - 0x1F1E6 for c in m.group()]
          return chr(cps[0] + 65) + chr(cps[1] + 65)
      m = re.search(r'\b([A-Z]{2})\b', r)
      return m.group(1) if m else '??'
  ```
- Generate flag emoji dynamically:
  ```python
  FLAG = lambda cc: chr(0x1F1E6 + ord(cc[0]) - 65) + chr(0x1F1E6 + ord(cc[1]) - 65) if len(cc) == 2 else '🏳️'
  ```
- Output format:
  ```markdown
  ### 🇨🇦 CA — Canada (N node)
  vless://...
  
  ### 🇩🇪 DE — Germany (N node)
  vless://...
  ```
