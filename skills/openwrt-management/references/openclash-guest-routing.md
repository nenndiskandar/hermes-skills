# Routing Guest / Voucher Clients Through OpenClash

Goal: clients on the guest WiFi (voucher portal) exit to the internet via the OpenClash
proxy node, while the router's own traffic keeps using the WAN, and the captive portal
keeps working for unauthenticated clients.

## 1. The one setting that matters

```sh
uci set openclash.config.enable_rule_proxy='1'   # proxy LAN clients, not just the router
uci commit openclash
/etc/init.d/openclash restart
```

With `en_mode='redir-host-tun'` the core creates a `utun` device and the firewall gets
`iifname "utun" accept` / `oifname "utun" accept` forwarding plus policy rules
(`fwmark 0x162 lookup 354`, `lookup 52`). Forwarded LAN traffic is routed into `utun` by
those rules — **no `nat` rule of your own is needed**.

## 2. Disable proxy authentication before relying on any redirect path

If `openclash.@authentication[0].enabled='1'`, the redir/mixed ports demand an
`Authorization` header. A transparent client (or a `REDIRECT`ed packet) sends none, so the
connection is dropped and the client sees a black hole — no error, just timeouts.

```sh
uci set openclash.@authentication[0].enabled='0'
uci commit openclash
/etc/init.d/openclash restart
```

This only removes client-side proxy auth; it does not weaken the WAN. Re-enable it when
the guest path no longer depends on redirect-based interception.

## 3. Do NOT insert guest HTTP/HTTPS redirect rules

Every variant tried here broke something:

| Attempt | Symptom |
|---|---|
| nft chain `clash_guest` (priority `dstnat - 10`) redirecting all 80/443 | pre-auth clients hit the proxy instead of the splash → login impossible |
| same chain, `meta mark & 0x30000 == 0x30000` only | counters increment, but auth-clients die (`google=000`) once auth is on |
| `iptables -t nat -R ndsOUT 3 ... REDIRECT --to-ports 7892` | replaced nodogsplash's mark-`RETURN`, killing the normal accept path |
| `iptables -t nat -I PREROUTING 1 ... multiport --dports 80,443` | same black hole, plus `conntrack -F` churn |

nodogsplash's own `ndsOUT` must stay intact:

```
1  RETURN  -d <gw> tcp dpt:80            # portal CGI on port 80
2  RETURN  mark 0x20000/0x30000          # trusted users
3  RETURN  mark 0x30000/0x30000          # authenticated → TUN handles proxying
4  DNAT    tcp dpt:80 → <gw>:2050        # pre-auth → splash
5  ACCEPT
```

If a bad chain was created, remove it: `nft delete chain inet fw4 clash_guest`, then
flush and rebuild `nat PREROUTING` with the single nodogsplash jump:

```sh
iptables -t nat -F PREROUTING
iptables -t nat -A PREROUTING -i <ap-netdev> -s <guest-subnet> -j ndsOUT
conntrack -F
```

## 4. Verify by exit IP, from a real client

The router's own `curl` goes out over the WAN, so it can never prove the guest path.
Name the measurement path every time you quote an IP:

| command | what it actually measures |
|---|---|
| `curl -s https://ipinfo.io/ip` on the router | default route — TUN if Clash is intercepting, WAN otherwise |
| `curl -s --interface usb0 https://ipinfo.io/ip` | the USB modem's own egress, never the router WAN |
| `curl -s --interface <wlan> https://ipinfo.io/ip` | the guest path (this is the one that matters) |

On this box the uplink is a USB modem, so `ip -4 route show | grep default` shows
`via 192.168.42.129 dev usb0` and there is no ethernet default route at all. Do not
expect the datacenter IP (Biznet `103.127.98.65`) from the router — that belongs to the
LAN server on another box, not to this WAN.

```sh
# from a WiFi client that logged in with a voucher
curl -s --interface <wlan> https://wtfismyip.com/json   # IP + ISP + city in one call
curl -s --interface <wlan> https://ipinfo.io/ip
curl -s --interface <wlan> https://ipinfo.io/ip | xargs -I{} curl -s "http://ip-api.com/line/{}?fields=isp,as"
```

Different ISP/AS between the two = the guest path really is proxied.

## 5. Reading the config to explain "which exit node am I on"

`/etc/openclash/universal.yaml` on this setup ends with:

```yaml
- DST-PORT,80,GLOBAL
- DST-PORT,443,GLOBAL
- MATCH,DIRECT
```

so all web traffic lands in the `GLOBAL` selector. Resolve the chain live:

```sh
SEC=$(grep -E "^secret:" /etc/openclash/universal.yaml | sed 's/^secret: *//' | tr -d "\"'")
curl -s -H "Authorization: Bearer $SEC" http://127.0.0.1:9090/proxies/GLOBAL   | tr ',' '\n' | grep now
curl -s -H "Authorization: Bearer $SEC" http://127.0.0.1:9090/proxies/MODEM.1  | tr ',' '\n' | grep now
curl -s -H "Authorization: Bearer $SEC" http://127.0.0.1:9090/connections | tr '{' '\n' | grep -o '"chains":\[[^]]*\]'
```

A client IP that belongs to a mobile carrier while the router is on a datacenter ISP is
**expected**, not a leak: `GLOBAL → MODEM.1 → 1-TSEL-BIZNET` is a Trojan exit node on
Telkomsel. Say so plainly and offer the three real options: point `GLOBAL` at `DIRECT`,
add a `SRC-IP-CIDR,<guest-subnet>,DIRECT` rule above the DST-PORT rules, or switch the
selector to a Biznet-egress node.

### Switching selectors from the CLI

```sh
curl -s -X PUT -H "Authorization: Bearer $SEC" -H 'Content-Type: application/json' \
  -d '{"name":"DIRECT"}' http://127.0.0.1:9090/proxies/GLOBAL
curl -s -X PUT -H "Authorization: Bearer $SEC" -H 'Content-Type: application/json' \
  -d '{"name":"1-TSEL-BIZNET"}' http://127.0.0.1:9090/proxies/MODEM.1
```

A `PUT` returns an empty body on success — silence is not an error. Always re-read the
selector afterwards and re-measure the client exit IP, because a successful PUT does not
guarantee the WAN can reach the new node.

Pick the target once and stop. Flipping `GLOBAL` between `DIRECT` and node selectors
while re-running the same test produces contradictory IPs and makes the change look
broken; each measurement is only valid for the state that was live when it ran.

## 6. Testing with the agent's own USB WiFi — without losing the uplink

The agent connects over the wired LAN. A USB wlan adapter can join the guest SSID safely:

```sh
ip link set <wlan> up; iw dev <wlan> scan | grep SSID
wpa_supplicant -i <wlan> -c /tmp/wpa-test.conf -D nl80211   # run as a background job
sleep 8; iw dev <wlan> link; dhclient <wlan>
```

Pitfalls that cost time:

- `dhclient` does not install a default route when the host already has one, so
  `curl --interface <wlan>` dies with "no route to host". Add a scratch table instead of
  touching the main route: `ip route replace default via <guest-gw> dev <wlan> table 100` +
  `ip rule add from <client-ip> table 100 pref 100`.
- `/var/run/wpa_supplicant-test` left behind makes the next start fail with
  "ctrl_iface exists and seems to be in use". `rm -rf` it before retrying.
- Clean up afterwards: delete the `ip rule`, `ip route flush table 100`, `ip addr flush`
  the adapter, `ip link set <wlan> down`. Never leave policy routing pointing at the guest
  gateway — remove it before dropping the wlan. Re-check the host with a plain
  `curl`.

## 7. Full end-to-end proof (captive → login → proxy)

```sh
# 1 pre-auth must be redirected to the splash
curl -s --interface <wlan> -o /dev/null -w '%{http_code} %{redirect_url}\n' \
  http://connectivitycheck.gstatic.com/generate_204      # 307 → http://<gw>:2050/splash.html?redir=...
# 2 grab the token, then log in with a fresh voucher
curl -s --interface <wlan> 'http://<gw>:2050/splash.html' | grep -oE 'name="tok" value="[a-f0-9]+'
/usr/bin/voucher-gen.sh 1 60 1000 1000 2000
curl -s --interface <wlan> "http://<gw>/cgi-bin/wifi-login?username=<CODE>&tok=<TOK>&redir=http%3A%2F%2Fwww.google.com" \
  | grep -o 'Berhasil Terhubung'
# 3 internet + proxy exit IP
curl -s --interface <wlan> -o /dev/null -w 'gen204=%{http_code}\n' http://connectivitycheck.gstatic.com/generate_204
curl -s --interface <wlan> https://ipinfo.io/ip
```
