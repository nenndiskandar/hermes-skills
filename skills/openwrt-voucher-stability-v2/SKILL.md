---
name: openwrt-voucher-stability-v2
description: Use when building OpenWrt captive portal voucher networks.
version: 1.0.0
---
# OpenWrt Voucher & Captive Portal Stability

- **DHCP Force**: Always ensure DHCP guest force is enabled (`uci set dhcp.guest.force='1' && uci commit dhcp`) so dnsmasq serves lease to guest AP interfaces without refusing.
- **Firewall Flow Offloading**: Keep flow offloading disabled (`firewall.@defaults[0].flow_offloading='0'`) to prevent bypassing iptables mangle table / packet marking (`0x30000`) required for Nodogsplash.
- **Port 80 CGI Bypass**: Insert an iptables exception rule `-d <GATEWAY_IP> -p tcp --dport 80 -j RETURN` at the top of the `ndsOUT` chain so login pages served by uhttpd are not DNAT'd to the microhttpd port 2050.
- **OpenClash Guest Routing**: Ensure guest Wi-Fi clients marked as authenticated (`0x30000`) are correctly routed through OpenClash TUN/proxy (port 7892) via `ip rule` fwmark and mangle table entries.
- **Persistent Hotplug Hooks**: Add an interface hotplug script under `/etc/hotplug.d/iface/` to restart Nodogsplash upon WAN/Tethering interface re-binds so captive firewall rules never get wiped.
- **uhttpd CGI Headers**: Always output HTTP status and content type headers properly (`Status: 302 Found\r\nLocation: ...\r\n\r\n`) to prevent blank white screens or 404/500 errors.
