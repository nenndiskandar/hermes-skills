# OpenClash Multi-Modem Config (MODEM groups / LOAD-BALANCE)

## Config source of truth — edits get overwritten
OpenClash regenerates `/etc/openclash/universal.yaml` from `/etc/openclash/config/universal.yaml` on every restart (check `uci get openclash.config.config_path`; it points at the source). Hand-editing the runtime `universal.yaml` works until the next restart, then it is silently reset. Always edit the file under `/etc/openclash/config/` and back up first:
```sh
mkdir -p /etc/openclash/backup-$(date +%Y%m%d-%H%M%S)
cp /etc/openclash/config/universal.yaml $BK/
cp /etc/openclash/proxy_provider/*.yaml $BK/
```

## Proxy provider YAMLs corrupted by appended LuCI HTML
`proxy_provider/*.yaml` files downloaded/subscribed through the LuCI page can have the page's HTML (e.g. `<script ...translate_js...>`, `<link ...oc-common.css...>`) appended to the end, which makes YAML invalid. A provider that fails to parse loads as an EMPTY group (`proxies:[]` in the API) — its whole MODEM group then fails every health check.

Sanity-check a provider:
```sh
ruby -ryaml -e 'd=YAML.load_file("account-3.yaml"); puts d["proxies"].size'
```
(A syntax error at the trailing HTML is the signature.) Strip the junk and keep the proxies:
```sh
sed -i '/<script/d; /<link/d; /<div/d; /<\/div>/d; /<body/d; /<html/d' account-3.yaml
```

## LOAD-BALANCE and dead MODEM groups
`LOAD-BALANCE` is `type: load-balance, strategy: round-robin` over the MODEM groups. Round-robin keeps sending to a dead group's proxy ports, so a DEAD MODEM in the list blackholes roughly 1/N of connections (N = members) — the router feels slow/lemot even when the working modem alone is fine. Diagnose via the API, not by feel:
```sh
# secret from `grep '^secret:' /etc/openclash/universal.yaml`
for g in MODEM.1 MODEM.2 LOAD-BALANCE; do
  echo -n "$g: "
  curl -s -m 15 -H "Authorization: Bearer $SECRET" \
    "http://127.0.0.1:9090/proxies/$g/delay?url=http%3A%2F%2Fwww.gstatic.com%2Fgenerate_204&timeout=5000"; echo
done
curl -s -H "Authorization: Bearer $SECRET" http://127.0.0.1:9090/proxies/LOAD-BALANCE | grep -oE '"all":\[[^]]*\]'
```
A group reporting `An error occurred in the delay test` is dead; `delay:N` is healthy. Remove dead members from the `LOAD-BALANCE.proxies:` list in the SOURCE config, restart, and re-read `proxies/LOAD-BALANCE` `all` to confirm. A single delay-test failure right after restart can be transient — run the test 2-3 times before declaring a group dead.

Individual proxy delay tests return `Resource not found` when the proxy name is used as a bare group path — use the MODEM group path instead.

## Interface binding (`interface-name`)
Each MODEM group binds its proxies to a tethering interface (`interface-name: usb0` / `usb1`). A group bound to an interface that does not exist (e.g. `usb2` with only two phones plugged) is dead — check `ip -br addr` and `ls /sys/class/net/` for which `usb*` actually exist.
