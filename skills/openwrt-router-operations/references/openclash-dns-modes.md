# OpenClash / mihomo DNS modes and multi-modem config anatomy

## Mode trade-offs

| Mode | DNS answer | ICMP (ping by name) | Notes |
|---|---|---|---|
| fake-ip (`enhanced-mode: fake-ip`) | fake IP from `fake-ip-range` (default IP-FAKE-16) | never works — fake IP is not routable | fastest, best for rule/proxy throughput; breaks ping, traceroute, and anything that resolves then opens a raw/ICMP socket; breaks some LAN/DDNS access by name |
| redir-host (`enhanced-mode: redir-host`) | real IP | works | ping/traceroute/lighttpd/watchcat behave; slightly slower; what Indonesian YouTube tutorials switch to when "tidak bisa ping" |
| fake-ip + tun (`tun: enable: true`, `stack: system`) | fake IP | works (clash terminates ICMP) | only option that keeps fake IPs AND ICMP; TUN on OpenWrt conflicts with routing/firewall4 more often |

Ping in redir-host mode leaves via the raw WAN path, not through the proxy — fine for reachability checks, misleading if the user expects proxy latency.

## Switching mode (UCI, takes effect on restart)

```bash
# to redir-host
uci set openclash.config.operation_mode='redir-host'
uci set openclash.config.en_mode='redir-host'
uci set openclash.config.dns_mode='redir-host'
uci commit openclash && /etc/init.d/openclash restart
# back to fake-ip
uci set openclash.config.operation_mode='fake-ip'
uci set openclash.config.en_mode='fake-ip'
uci set openclash.config.dns_mode='fake-ip'
uci commit openclash && /etc/init.d/openclash restart
```

`operation_mode` + `en_mode` are the keys the runtime actually reads; `dns_mode` alone changes nothing — `uci set openclash.config.dns_mode='redir-host'` + restart still answers 198.18.x.x. Set all three, then verify with `nslookup google.com 127.0.0.1` — it must return a real IP, not a 198.18/15 one.

LuCI path: Services → OpenClash → Global Settings. When the page footer button reads "switch page to Fake-IP mode", the page is currently in Redir-Host; the "Operation Mode" dropdown is the actual setting.

Other UCI keys that shape DNS behaviour: `enable_redirect_dns`, `redirect_dns` (dnsmasq redirect hijack), `dns_port` (default 7874), `dnsmasq_noresolv`, `custom_fakeip_filter`, `store_fakeip`, `router_self_proxy`, `proxy_mode`. Logs: `/tmp/openclash.log`, `/tmp/openclash_start.log` (`[Tip] DNS Hijacking Mode is Dnsmasq Redirect`, `Firewall4 was Detected, Use NFTABLE Rules`).

## Multi-modem load-balance config anatomy (Indonesian tutorial family)

Fingerprint of these configs: hand-written YAML with `proxy-providers: Acc1/Acc2/Acc3` (type: file → `./proxy_provider/account-N.yaml`), groups `MODEM.1/.2/.3` (type: fallback, `use: [AccN]`), a `LOAD-BALANCE` group (type: load-balance, `strategy: round-robin`, proxies = the MODEM.* groups), a `GLOBAL` select group, and rules that end in `- MATCH,GLOBAL` (i.e. everything is proxied). Vendor fields like `secret:` / `authentication: Clash:<name>` identify the channel the config came from.

Two variants exist and they are NOT equivalent:
- **Account-based** (this family): load-balance splits traffic across proxy accounts; nothing binds to a modem. Modems are only the physical WAN.
- **Interface-based** (REYRE-STB / ZD Tutorial style): each modem gets its own proxy-group with `type: select` + `interface-name: usb0|eth1|wlan0` + `proxies: [DIRECT]`, and the load-balance group references those groups. Requires distinct `Use Gateway Metric` per tethered interface (LuCI → Network → Interfaces → Edit → Advanced Settings) so the kernel keeps them apart.

When a user's config has the account-based shape but they quote an interface-based tutorial, say which half is missing (`interface-name`) rather than rewriting the file.

## curl --interface returns http=000 on OpenWrt with TPROXY active

When TPROXY (transparent proxy) is enabled, any HTTP request from the router shell itself is captured by the redirect rules and sent through mihomo/proxy. Binding to `--interface usb0` only sets the local source address — the kernel then routes the packet through the TPROXY table, which may send it through a different path or resolve differently. Result: `http=000`, 0 B/s. This is NOT an interface problem; it is TPROXY capturing the request. The only reliable per-modem throughput measurement from the router shell is the mihomo API `/proxies/<group>/delay` call — not curl.

## Reference links for users

- "Atasi Openwrt Tidak Bisa Ping" (Ajat31st) — https://www.youtube.com/watch?v=lEWgX30j8QI — the fake-IP → redir-host fix, demonstrated with ping/lighttpd/watchcat.
- REYRE-STB load balancing — https://www.youtube.com/watch?v=_C8w0tLB5c4 and https://www.youtube.com/watch?v=-DySlZ1O0lo
- ZD Tutorial dual modem LB — https://www.youtube.com/watch?v=1yky8JYE2yI
- Written config walkthrough — https://github.com/malikshi/open_clash
