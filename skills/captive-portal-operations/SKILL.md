---
name: captive-portal-operations
description: "Use when building captive portal voucher Wi-Fi systems."
version: 1.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [captive-portal, nodogsplash, openwrt, voucher, wifi]
    related_skills: [openwrt-management]
---

# Captive Portal Operations Skill

## When to Use
Use when configuring, styling, troubleshooting, or deploying captive portal voucher systems on OpenWrt, Nodogsplash, or embedded Linux router gateways.

## Core Rules & Lessons

### 1. WhatsApp Deep Linking in Captive Portals
- **Rule:** Always use custom URL scheme `whatsapp://send?phone=<country_code_number>&text=<encoded_text>` for purchase/support buttons on captive portal splash and login pages.
- **Why:** `https://web.whatsapp.com/` opens WhatsApp Web (prompts for QR code on mobile). `https://api.whatsapp.com/` or `wa.me` links can get trapped inside restrictive mobile captive portal webviews. The `whatsapp://` scheme triggers OS-level intent to launch the native mobile app directly.

### 2. High-Converting Hotspot Pricing Structure
- **Rule:** Display a clean, balanced 2-column pricing grid with duration on the left and price in bold emerald green on the right. Standard Indonesian RT/RW Net tiers: 6 Jam (Rp 2k), 1 Hari (Rp 3k), 3 Hari (Rp 10k), 7 Hari (Rp 20k), 14 Hari (Rp 35k), 30 Hari (Rp 50k).
- **Why:** Clear duration-price pills prevent ragged text dumps and help users choose packages quickly without confusion.

### 3. Separation of Destructive Admin Operations
- **Rule:** Never place a global database wipe button ("Reset DB") on the primary voucher dashboard or header. Isolate destructive actions inside a dedicated Settings subpage (`?page=settings`) requiring explicit confirmation dialogs.
- **Why:** Prevents catastrophic accidental database loss during routine checks or voucher generation.

### 4. Bypass Local CGI Gateways from Captive Portals
- **Rule:** Insert an iptables return rule before captive portal DNAT: `iptables -t nat -I ndsOUT 1 -d <gateway_ip> -p tcp --dport 80 -j RETURN`, AND ensure this rule is hooked into `/etc/init.d/nodogsplash` on startup (wait/insert loop) or firewall reload.
- **Why:** Nodogsplash recreates the `ndsOUT` chain on restart, completely wiping manually added rules. Without automatic re-insertion on daemon start, clients submitting forms to local port 80 get DNAT-looped back into port 2050, resulting in silent refresh and dropped error notifications.

### 5. Mobile-Friendly Authentication Feedback
- **Rule:** Avoid raw 302 redirects to external domains immediately after voucher validation. Serve an intermediate 2-second success screen with a meta-refresh tag.
- **Why:** Gives mobile Captive Portal Assistants adequate time to query network connectivity probes and cleanly dismiss sign-in notifications.

### 6. Transparent Proxy Integration with OpenClash & TUN
- **Rule:** Do NOT inject manual `iptables` / `nft` port redirects (e.g. `--to-ports 7892/7895`) on pre-authenticated guest traffic. Let OpenClash TUN handle routing transparently after Nodogsplash authenticates and marks client packets with `0x30000`. Keep `enable_rule_proxy='1'` enabled.
- **Why:** Blindly redirecting guest ports (80/443) before authentication hijacks the captive portal redirect itself and prevents clients from reaching the gateway login page or splash screen. Once clients are authenticated and assigned mark `0x30000`, their packets are accepted into forwarding and automatically captured by OpenClash TUN.

### 7. Fixed Outgoing IP / Proxy Node Locking in OpenClash
- **Rule:** If the user requires client traffic to exit via a specific ISP/IP (e.g. Biznet vs Telkomsel) through V2Ray/Trojan nodes in OpenClash, change proxy groups from dynamic `url-test` to manual `select` type in both runtime and source configs (`/etc/openclash/config/universal.yaml`), then explicitly lock `GLOBAL` and the respective modem selector to that target node (e.g. `1-TSEL-BIZNET`). If multi-node failover is desired between two specific egress nodes, restrict `proxies:` in `url-test` to only those two vetted nodes.
- **Why:** In default configurations, multi-modem proxy groups like `MODEM.1` use `url-test` health checks that automatically hop to different upstream nodes (such as regional mobile IP exit nodes). Setting the group to `type: select` or filtering node lists prevents automatic failover away from the required dedicated egress IP.

### 8. Mobile PWA Admin Tables: Horizontal Scroll Containers
- **Rule:** When rendering data tables on mobile administrative panels (e.g., voucher lists, connected DHCP/NDS client tables), wrap `<table>` inside a `.table-responsive` container with `overflow-x: auto`, `-webkit-overflow-scrolling: touch`, `min-width: 550px`, and `white-space: nowrap`.
- **Why:** Without an explicit horizontal scroll container, dense tabular data wraps aggressively on small mobile viewports, squishing monospace MAC addresses and action buttons into illegible vertical text stacks.

### 9. Service Worker Caching Exclusions & Cookie Attributes for Tunnel/HTTPS Access
- **Rule:** When serving admin panels or captive portal processors through Cloudflare Tunnels (HTTPS), always set cookies with `Path=/; HttpOnly; SameSite=Lax; Secure`. Furthermore, ensure the PWA Service Worker (`sw.js`) explicitly bypasses dynamic paths (like `/cgi-bin/voucher` or `/cgi-bin/wifi-login`) and does not cache auth responses.
- **Why:** Modern browsers reject session cookies delivered over HTTPS if `SameSite` / `Secure` attributes are missing on cross-scheme redirects. In addition, aggressive Service Worker asset caching will cache the unauthenticated login screen, preventing users from logging in or causing infinite redirection loops.

### 10. OpenWrt Boot WiFi Initialization & Script CRLF Hygiene
- **Rule:** Always sanitize OpenWrt shell scripts under `/lib/wifi/` with `dos2unix` or `sed -i "s/\r$//"`. If physical wireless radios fail to spin up on boot despite `disabled '0'`, add an explicit `sleep 3 && /sbin/wifi up` in `/etc/rc.local`. Furthermore, chain Nodogsplash restart right after (`sleep 3 && /etc/init.d/nodogsplash restart`) so the captive portal daemon attaches after the AP interface is fully ready.
- **Why:** Windows CRLF line endings (`\r\n`) in `/lib/wifi/mac80211.sh` cause Busybox ash to crash with `syntax error: unexpected word (expecting "in")` during boot, leaving the wireless daemon in an uninitialized dead state. Additionally, if Nodogsplash starts before the AP interface (`phy0-ap0`) is active, it dies with missing device errors and clients join without any captive portal intercept.

### 11. Dnsmasq Interface Rejection & DHCP Server Conflict on Guest Netdev
- **Rule:** Always set `option force '1'` on the guest DHCP pool (`uci set dhcp.guest.force='1' && uci commit dhcp`) when running a captive portal on a dedicated AP interface (`phy0-ap0`).
- **Why:** Dnsmasq frequently detects residual packets or considers netdevs as already having a DHCP server (`found already running DHCP-server on interface 'phy0-ap0' refusing to start`). Without `force 1`, dnsmasq refuses to bind the guest pool (`no address range available for DHCP request via phy0-ap0`), causing connected wireless clients to hang endlessly on \"Obtaining IP address\" and disconnect.
