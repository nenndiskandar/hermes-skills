---
name: free-proxy-hunting
description: Use when finding free VPN/proxy nodes to import.
version: 1.1.0
author: Hermes Agent + USER
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [vpn, v2ray, proxy, subscription, hysteria2]
---

# Free Proxy Hunting

## When to Use

User asks for free VPN nodes or proxy subscription links.

## Core Facts

- Public CloudFront domains often have dead backends. Verify nodes via real proxy requests (e.g. xray + HTTP 204) rather than raw TCP connect.
- Modern Xray drops `allowInsecure` in `tlsSettings`.
