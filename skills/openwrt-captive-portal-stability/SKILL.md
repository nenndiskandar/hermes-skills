---
name: openwrt-captive-portal-stability
description: Use when building or debugging OpenWrt captive portals.
version: 1.0.0
---

# OpenWrt Captive Portal & Voucher Networks

- **DHCP Force**: Always enable DHCP force on guest interfaces (`uci set dhcp.guest.force='1' && uci commit dhcp`) to prevent dnsmasq from refusing leases due to existing interface configurations.
- **Flow Offloading**: Keep firewall flow offloading disabled (`firewall.@defaults[0].flow_offloading='0'`) to ensure iptables mangle packet marking (`0x30000`) for authenticated clients is not bypassed.
- **Portal Web Server**: Avoid built-in Nodogsplash microhttpd if libmicrohttpd compatibility issues cause 500 internal errors; use a dedicated `uhttpd` instance on port 2050 coupled with proper CGI status headers (`Status: 302 Found\r\nLocation: ...\r\n\r\n`).
- **OpenClash Integration**: Route authenticated guest traffic through OpenClash TUN/proxy by ensuring proper packet marking (`fwmark 0x30000`) and matching `ip rule` / routing table entries.
