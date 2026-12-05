---
name: openwrt-voucher-stability-v3
description: Use when building OpenWrt captive portal voucher networks.
version: 1.0.0
author: Hermes Agent
license: MIT
---

# OpenWrt Voucher & Captive Portal Stability

- **DHCP Force**: Always ensure DHCP guest force is enabled (`uci set dhcp.guest.force='1' && uci commit dhcp`) so dnsmasq serves lease to guest AP interfaces without refusing.
- **Firewall Flow Offloading**: Keep flow offloading disabled (`firewall.@defaults[0].flow_offloading='0'`) to prevent bypassing iptables mangle table / packet marking (`0x30000`) required for session tracking.
- **Port 80 CGI Bypass**: Insert an iptables exception rule `-d <GATEWAY_IP> -p tcp --dport 80 -j RETURN` at the top of the `ndsOUT` chain so login pages served by uhttpd are not DNAT'd to microhttpd port 2050.
- **OpenClash Guest Routing**: Ensure guest Wi-Fi clients marked as authenticated (`0x30000`) are correctly routed through OpenClash TUN/proxy via `ip rule` fwmark and mangle table entries.
- **uhttpd CGI Headers**: Always output HTTP status and content type headers properly (`Status: 302 Found\r\nLocation: ...\r\n\r\n`) to prevent blank white screens or 500 errors.
