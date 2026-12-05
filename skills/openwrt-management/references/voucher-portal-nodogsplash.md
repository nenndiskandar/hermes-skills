# Voucher Captive Portal with nodogsplash (this router class)

Verified end to end on OpenWrt 24.10 / Amlogic B860H / rtl8189fs. Prerequisite: the WiFi is
already isolated in its own interface with IP 192.168.10.1/24 — see
`references/guest-network-isolation.md`. Do that first, then come back here.

## Why nodogsplash and not opennds

`opennds` needs OpenWrt 22.03+ on nftables/FW4 and a separate FAS backend to get vouchers.
`nodogsplash` (5.x, `opkg install nodogsplash`) ships a splash page, an `ndsctl` control CLI
and a **binauth** hook — enough for a self-contained voucher portal with no RADIUS and no
extra service. One package plus two shell scripts, and it gates only the interface you name.

## Critical: `gatewayinterface` takes the NETDEV name

```
uci set nodogsplash.@nodogsplash[0].gatewayinterface='phy0-ap0'   # NOT 'guest'
```

Passing the uci interface name (`guest`) makes the daemon die on every respawn with
`get_iface_mac ioctl(SIOCGIFHWADDR): No such device` / `Could not get MAC address information
of guest, exiting...`, and `ndsctl status` reports `not running`. The guest *interface name*
resolves to a netdev that the wifi driver renames once the AP starts (`wlan0` → `phy0-ap0`), so
look it up with `ip -o -4 addr show` and use whatever name owns 192.168.10.1.

## Full config

```
uci set nodogsplash.@nodogsplash[0].enabled='1'
uci set nodogsplash.@nodogsplash[0].gatewayinterface='phy0-ap0'
uci set nodogsplash.@nodogsplash[0].gatewayname='WiFi Voucher'
uci set nodogsplash.@nodogsplash[0].gatewayaddress='192.168.10.1'
uci set nodogsplash.@nodogsplash[0].gatewayiprange='192.168.10.0/24'
uci set nodogsplash.@nodogsplash[0].webroot='/etc/nodogsplash/htdocs'
uci set nodogsplash.@nodogsplash[0].splashpage='splash.html'
uci set nodogsplash.@nodogsplash[0].statuspage='status.html'
uci set nodogsplash.@nodogsplash[0].sessiontimeout='0'      # 0 = never force out
uci set nodogsplash.@nodogsplash[0].authidletimeout='0'
uci set nodogsplash.@nodogsplash[0].preauthidletimeout='30'
uci set nodogsplash.@nodogsplash[0].binauth='/usr/bin/voucher-auth.sh'
uci commit nodogsplash
/etc/init.d/nodogsplash restart
```

The option is `gatewayiprange` — not `iprange`, not `gatewayip`. Omit it and the portal runs
with `Managed IP range: 0.0.0.0/0`, which makes the firewall rules match every source address.
Always confirm `ndsctl status` shows `Managed IP range: 192.168.10.0/24` before declaring done.

## Voucher store and scripts

- `/etc/vouchers/vouchers.db`, one row per code:
  `CODE|duration_min|up_kbit|down_kbit|active|mac|used_at_epoch` (owner 600)
- `/usr/bin/voucher-auth.sh` — binauth hook (template: `templates/voucher-auth.sh`). Called as
  `auth_client <mac> '<user>' '<pass>'`; prints `<seconds> [up] [down]` and exits 0 to accept,
  exits 1 to reject. It burns the row (`active` → `used`, records MAC + timestamp) so a code
  cannot be reused.
- `/usr/bin/voucher-gen.sh` — generator (template: `templates/voucher-gen.sh`).
  `voucher-gen.sh <count> <minutes> [up_kbit] [down_kbit]`.
- `/www/cgi-bin/voucher` — admin panel on the LAN (template: `templates/voucher-panel.cgi`).
  Served by the existing uhttpd at `http://192.168.1.1/cgi-bin/voucher`, sha256 password in
  `/etc/vouchers/admin.pass`. Guest clients cannot reach it: zone `guest` allows only
  53/67/80 to the router.

## Splash page form contract

Use the variables nodogsplash substitutes — `$gatewayname`, `$tok`, `$redir`, `$authaction`,
`$clientmac`, `$error_msg` — with a GET form carrying `tok`, `redir`, plus `username` (the
code) and a constant `password`, because binauth receives `$3` = username, `$4` = password.
Mobile CPD browsers may block external `.css`/`.js`, so inline the styles in `splash.html`.

## Verify without a phone

```
/usr/bin/voucher-auth.sh auth_client AA:BB:CC:DD:EE:FF "<active-code>" "voucher"; echo $?  # 0 + seconds
/usr/bin/voucher-auth.sh auth_client AA:BB:CC:DD:EE:FF "WRONG" "voucher"; echo $?            # 1
/usr/bin/voucher-auth.sh auth_client 11:22:33:44:55:66 "<same-code>" "voucher"; echo $?     # 1 (used)
iptables -L FORWARD -n -v | grep nds   # expect: in phy0-ap0, src 192.168.10.0/24 only
ping -c2 192.168.1.1                   # from the admin host: LAN path untouched
```

Do not judge the splash page by `curl http://192.168.10.1:2050/` from the router itself — the
source address is the gateway, not a portal client, so it answers `500`/`503 Internal Server
Error` even when the portal is healthy. Trust `ndsctl status` and a real WiFi client.

## Daily operations

```
voucher-gen.sh 10 60            # 10 codes, 1 hour
voucher-gen.sh 5 1440           # 5 codes, 1 day
cat /etc/vouchers/vouchers.db
ndsctl clients                  # who is online
ndsctl deauth <MAC>             # kick one client
ndsctl status
```
