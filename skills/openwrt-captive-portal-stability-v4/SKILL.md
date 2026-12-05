---
name: openwrt-captive-portal-stability-v4
description: Use when building or debugging OpenWrt captive portals.
version: 1.0.0
---

# OpenWrt Captive Portal & Network Stability Rules

- **CRITICAL - Do NOT touch eth0 or br-lan**: Never restart the entire `network` service (`/etc/init.d/network restart`) or touch `eth0` / `br-lan` config as it drops uplink and host connection. Manage wireless interfaces individually via `/sbin/wifi`.
- **DHCP Force**: Always enable DHCP force on guest interfaces (`uci set dhcp.guest.force='1' && uci commit dhcp`) to prevent dnsmasq from refusing leases.
- **Flow Offloading**: Keep firewall flow offloading disabled (`firewall.@defaults[0].flow_offloading='0'`) to ensure iptables mangle packet marking (`0x30000`) for authenticated clients is not bypassed.
- **OpenClash Integration**: Route authenticated guest traffic through OpenClash TUN/proxy by ensuring proper packet marking (`fwmark 0x30000`) and matching `ip rule` / routing table entries.
