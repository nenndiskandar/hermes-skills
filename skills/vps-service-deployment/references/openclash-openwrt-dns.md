# OpenWrt OpenClash DNS — debugging DNS leaks / proxy routing

Applies to the user's OpenWrt box `192.168.1.1` (armsr 24.10.4) running OpenClash
in `fake-ip` mode with 3 USB modem WANs load-balanced via MODEM.1/2/3 → LOAD-BALANCE.

## The core pitfall: OpenClash regenerates the runtime config on every restart

The process loads `/etc/openclash/universal.yaml`:
```
ps w | grep '[c]lash'   # /etc/openclash/clash -f /etc/openclash/universal.yaml
```
BUT `/usr/share/openclash/yml_change.sh` **regenerates that file from UCI + the
source config** every start/restart. So editing `/etc/openclash/universal.yaml`
directly is futile — a watchdog (`openclash_watchdog.sh`) restarts OpenClash and
rewrites the file back, silently re-introducing old DNS servers.

Correct path to change DNS:
1. Set the UCI `dns_servers` entries (the source of truth):
   ```
   uci set openclash.@dns_servers[0].enabled='1'
   uci set openclash.@dns_servers[0].group='nameserver'
   uci set openclash.@dns_servers[0].ip='8.8.8.8'
   uci set openclash.@dns_servers[0].type='udp'
   ... repeat for nameserver/fallback entries ...
   uci set openclash.config.enable_custom_dns='1'
   uci set openclash.config.append_wan_dns='0'
   uci set openclash.config.append_default_dns='0'
   uci commit openclash
   ```
2. Clear the yml_change marshal cache so the regeneration is fresh:
   `rm -f /tmp/yaml_change_marshal`
3. Restart: `/etc/init.d/openclash restart`
4. Verify the *regenerated* runtime file, not the one you hand-edited:
   `grep -A 20 'dns:' /etc/openclash/universal.yaml`

`dns_servers[*].enabled='0'` is a silent trap: with `enable_custom_dns=1` but all
servers disabled, `yml_change.sh` falls back to whatever was already in
`universal.yaml` (stale Cloudflare/114.114/119.29 IPs) — so it looks like your edit
"didn't stick" when really no enabled UCI server existed to regenerate from.

## Site / porn filtering lives in a rule-provider, not DNS

xnxx.com being blocked while DNS is correct = the domain is in a RULE-SET:
```
/etc/openclash/rule_provider/reject.yaml  # 663 lines, categories:
  # > Google Ads / AdBlock / Media.net / Doubleclick / FastClick / Amazon
  # > Analytics (Yandex/Google Analytics/Hotjar/Sentry/Bugsnag...) / Social (FB/Twitter/YT/TikTok...)
  # > OEM (Realme/OPPO/Xiaomi/OnePlus/Huawei/Samsung/Apple)
  # > Situs Porn (baris ~281-540)  <-- xnxx.com, pornhub, eporner, etc.
  # > Blokiklan
```
`rules:` in `universal.yaml`: `RULE-SET,Reject,REJECT` before `MATCH,GLOBAL` — so
any domain in reject.yaml is dropped before it reaches the proxy. To allow one:
`sed -i '/DOMAIN-SUFFIX,xnxx.com/d' /etc/openclash/rule_provider/reject.yaml`
(then restart). Grep the file by category header (`grep -n '^#'`) to see what it blocks.

## Load-balance: per-connection, not per-packet

OpenClash `LOAD-BALANCE` (round-robin over MODEM.1/2/3) and mwan3 both split
**per connection** — one TCP connection uses one modem, so a single-thread
download/speedtest stays 1x. `1+1+1=3` only shows with 8-32 parallel connections
(IDM, torrent, multi-thread speedtest). Neither load-balance nor mwan3 can bond one
connection; only MPTCP/Speedify-type VPN bonding does. Check the GLOBAL selector's
`now` value to confirm it points at LOAD-BALANCE:
`curl -s 'http://127.0.0.1:9090/proxies/GLOBAL' -H 'Authorization: Bearer <secret>'`
(secret is in `universal.yaml` under `secret:`, not the UCI `authentication` password —
UCI `Clash:reyre` is the external-controller basic auth, the API bearer is `secret:`).

## DNS leak test reality

browserleaks.com/dns shows DNS as seen through the exit path. If the proxy is
V2Ray/Xray and its remote does its own DNS, you get a *mix* (Google + Cloudflare)
no matter how clean the local OpenClash config is — remaining Cloudflare IPs are
from the proxy's resolver, not the router. Re-test from a client behind the router
and check `172.71.x`/`172.69.x` (Cloudflare anycast) vs `8.8.8.8`-family (Google).
Clean `universal.yaml` + still mixed = the remaining is upstream, not local config.
