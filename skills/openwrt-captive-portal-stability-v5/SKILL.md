---
name: openwrt-captive-portal-stability-v5
description: Use when building OpenWrt captive portals and vouchers.
version: 1.1.0
author: Hermes Agent
license: MIT
---

# OpenWrt Captive Portal & Voucher Networks

### Critical Interface Isolation (Standing Gate)
- **Strictly Protect Management LAN**: NEVER edit, flush, rebind, or alter primary interfaces (`eth0` and `br-lan`). Never restart the whole network service (`/etc/init.d/network restart`). Captive portal intercept rules, NAT, DHCP, and packet marking MUST strictly target dedicated guest wireless interfaces (e.g. `phy0-ap0` on `192.168.10.0/24`). Manage WiFi exclusively via `/sbin/wifi`.

### SSH & Dropbear Protection
- **Avoid Repeated Automated SSH Logins**: Never brute-force or test multiple passwords in rapid loops against Dropbear. Dropbear enforces rate-limiting / temporary lockouts (`MAX_AUTH_TRIES`), temporarily locking the calling IP (`Permission denied`) even with the correct password. Prefer key authentication (`authorized_keys`).

### DHCP & Wireless Interface Rules
- **DHCP Force on Guest**: Always enable DHCP force on guest interfaces (`uci set dhcp.guest.force='1' && uci commit dhcp`). OpenWrt dnsmasq otherwise refuses to assign IP leases with `no address range available` when detecting interface state flapping or pre-existing listeners.
- **CRLF Script Check**: Verify `/lib/wifi/*.sh` and init scripts use pure UNIX line endings (`\n`). Windows `\r\n` (CRLF) causes `/sbin/wifi up` to fail silently at boot with syntax errors.

### Captive Portal & CGI Web Handling
- **Microhttpd Pitfall**: Built-in microhttpd in older captive daemons (Nodogsplash / openNDS 10.x) frequently fails with HTTP 500 on OpenWrt 24.x due to `libmicrohttpd` ABI changes. Route portal traffic to a dedicated `uhttpd` instance or uhttpd CGI (`/www/cgi-bin/wifi-login`).
- **uhttpd CGI Headers**: Always output HTTP status before Location headers (`Status: 302 Found\r\nLocation: ...\r\n\r\n`) to prevent blank white screens.
- **Cloudflare Cookie Hygiene**: When serving admin panels (`/cgi-bin/voucher`) behind Cloudflare Tunnels (HTTPS edge to HTTP backend), use `Set-Cookie: vtok=...; Path=/; HttpOnly; SameSite=Lax`. Omit the `Secure` flag if uhttpd receives requests via plain HTTP.
- **No Service Worker Caching**: Never register service workers (`sw.js`) that cache dynamic CGI endpoints (`/cgi-bin/voucher` or `/cgi-bin/wifi-login`), as mobile browsers will serve stale cached HTML and loop during form submit.

### Routing & OpenClash Proxy Coexistence
- **Disable Flow Offloading**: Flow offloading MUST remain disabled (`firewall.@defaults[0].flow_offloading='0'`) so packet marking (`0x30000`) in iptables mangle is not bypassed by hardware/kernel flow tables.
- **OpenClash Policy Routing**: Route authenticated guest traffic through OpenClash TUN by pairing packet marks with ip rules:
  ```sh
  iptables -t mangle -A PREROUTING -i phy0-ap0 -s 192.168.10.0/24 -j MARK --set-mark 0x30000
  ip rule add fwmark 0x30000 lookup 354 prio 90
  ```
- **Tethering DHCP Renew Protection**: USB modem DHCP renewals (`usb0`) trigger periodic firewall reloads that clear dynamic captive chains. Maintain a script in `/etc/hotplug.d/iface/` to restore portal rules on interface up.
