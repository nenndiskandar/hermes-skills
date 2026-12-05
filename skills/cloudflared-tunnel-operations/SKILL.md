---
name: cloudflared-tunnel-operations
description: "Use when a tunnel flaps or the host needs remote SSH access."
version: 1.1.0
author: Hermes Agent + USER
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [cloudflared, cloudflare, tunnel, networking, systemd]
---

# Cloudflared Tunnel Operations

## When to Use

Symptoms: user reports "Cloudflare Tunnel error", tunneled hostnames fail or flap, journal shows `TLS handshake with edge error ... i/o timeout`, the task is restarting/editing cloudflared or its protocol, or the user asks for a terminal/SSH into this box from outside (it is CGNAT — see the remote-shell section). This host has ONE named tunnel; quick tunnels are disabled — never spawn one as a workaround. The tunnel also fronts OmniRoute (`ai:20128`), so "omni.DOMAIN-NENDI-WEB-ID is down" can be a tunnel problem — check tunnel connection count before touching OmniRoute itself.

Connection counts (4 = healthy HA, 1–3 = degraded, 8 = two connectors on one tunnel), killing orphan
connectors, deleting tunnels (CF `1022` requires stopping the connector first) and standing up a tunnel
for a new VM: `references/tunnel-lifecycle-and-connectors.md`. End-to-end bring-up of a brand-new host
(tunnel → ingress order → connector binary path and token transport → DNS → verify):
`references/new-host-tunnel-onboarding.md`.

Hostname → service audit (catches 502s caused by ingress pointing at a dead port):
`references/hostname-health-audit.md`; re-runnable sweep: `scripts/audit-tunnel-hostnames.py`.

"Ada yang aneh?" / "cek semua" is a request for the full sweep, not a verbal reassurance: enumerate every
hostname from the tunnel configs, curl each, and check per-host disk/failed units. Report in two buckets —
**fixed now** (and what was wrong) and **found but needs a decision** (dead camera, apex that cannot
publish) — rather than a flat list of status codes.

A tunnel stuck at 1–3 conns does not heal itself — `systemctl restart cloudflared` on the owning host
restores 4 conns within ~15s (brief outage for that host's hostnames only).

## This host's setup

- Unit `/etc/systemd/system/cloudflared.service` (system unit, root, enabled). Shape — `Type=notify`, retry/grace flags so a transient edge loss does not exit the whole tunnel. ExecStart protocol is re-pinned per incident (the live file currently reads `--protocol quic` — always read it before editing); standing preference is `--protocol auto` per the protocol section below:
  ```
  ExecStart=/usr/bin/cloudflared tunnel --protocol auto --retries 10 --grace-period 30s run --token-file PATH-TO-CF-TOKEN
  Restart=always
  RestartSec=5
  TimeoutStartSec=0
  ```
- Serves: drama:3003, portal:3005, clipper:3006, clip:3006, cf:3010, ai:20128, oto:3007, ttyd browser `ssh.DOMAIN-NENDI-WEB-ID → http://localhost:7781` (ttyd-pwa PWA proxy at `PATH-TO-TTYD-PWA` `express+http-proxy` injecting `manifest.webmanifest`/`sw.js`/`icons` into `http://127.0.0.1:7681` ttyd `1.7.7`, `ws /ws` via `upgrade` proxy; raw `http://localhost:7681` still serves ttyd directly), sshowrt:192.168.1.1:7681, owrt:192.168.1.1:80, metacubex:192.168.1.1:9090, andromodem:192.168.1.1:49153, plus `ssh-direct.DOMAIN-NENDI-WEB-ID → ssh://localhost:22` for native SSH via `cloudflared access ssh` (ingress via cf-manager wizard :3010, reuse mode, token `PATH-TO-CF-TOKEN` id `TUNNEL-ID-MAIN`).

- Instabox secondary tunnel (`ssh instabox`, tunnel `TUNNEL-ID-INSTABOX`): DNS zone `DOMAIN-NENDI-MY-ID` CNAMEs to that tunnel. Ingress: `om.DOMAIN-NENDI-MY-ID → http://localhost:20128` (OmniRoute/Ollama), `iskanflix.DOMAIN-NENDI-MY-ID → http://localhost:5376` (Node service), `herman.DOMAIN-NENDI-MY-ID → http://localhost:58387` (Hermes Agent). Keep this tunnel separate from the main-host tunnel id `TUNNEL-MAIN-ID-...`.
- **Domain separation convention (standing rule)**: `*.DOMAIN-NENDI-WEB-ID` → main tunnel `TUNNEL-MAIN-ID` (main host `IP-LAN-MAIN`), `*.DOMAIN-NENDI-MY-ID` → Instabox tunnel `TUNNEL-INSTABOX-ID` (VM). Never mix: a hostname in the wrong tunnel returns 502 because the service lives on the other box.
- **Active zone is `DOMAIN-MY-AI-MY-ID` (verify the live ingress before trusting any zone name).** The main tunnel `TUNNEL-MAIN-ID` ingress currently carries ONLY `*.DOMAIN-MY-AI-MY-ID` hostnames, and zone `DOMAIN-NENDI-WEB-ID` is defunct — all primary hostnames (drama/portal/omni/cf/apex) are NXDOMAIN there, with just a few stray CNAMEs left pointing at the Instabox tunnel. Never conclude "all hostnames down" from `DOMAIN-NENDI-WEB-ID` NXDOMAIN alone: read the live ingress (`GET .../tunnels/TUNNEL-MAIN-ID/config`) to learn which zone is actually in use, then probe those hostnames. A defunct zone with leftover records is by design here, not a fault to fix.
- **Public probe `000` on this box is usually local WARP interception, not a tunnel fault.** `curl https://<host>/` to a public name returns `000` because WARP maps the name to `198.18.x` locally; `dig @1.1.1.1` can also come back empty under interception. Probe via the edge instead: `curl --resolve <host>:443:<edge-ip> https://<host>/` where `edge-ip = dig +short REGION1-ARGO @1.1.1.1 | head -1`. Only trust a `000` as a real outage after the edge-resolve probe also fails AND the local origin (`curl 127.0.0.1:<port>`) is checked.
- Stale-hostname hygiene: when deleting a hostname, delete its DNS CNAME in the same pass; otherwise the CNAME dangles while the tunnel serves 404/catch-all and is easy to miss.

- Network: VPS LAN on `enp2s0` behind OpenWrt `192.168.1.1` (armsr/armv8 24.10.4) — the LAN address is **DHCP**, not fixed (observed `.111`, later `.132`), so read it fresh with `ip -4 addr show enp2s0` before writing any ingress service target, LAN scan, or `http://192.168.x.y:port` URL. WAN is CGNAT — this host has NO directly accessible public IP at all; the egress address (`curl https://api.ipify.org`) is the ISP NAT pool, not ours, and an egress IP remembered from older notes is stale. Inbound reachability = Cloudflare Tunnel or LAN only; never add DNAT/port-forward for public SSH on CGNAT — use the named tunnel.
- Public probes (verify against the LIVE ingress zone first — currently `DOMAIN-MY-AI-MY-ID`): `https://drama.DOMAIN-MY-AI-MY-ID` -> 200; `https://omni.DOMAIN-MY-AI-MY-ID` -> 307 redirect is its HEALTHY answer, not an error; `portal` -> 302 is healthy. The older `*.DOMAIN-NENDI-WEB-ID` probe names are defunct (NXDOMAIN) and must not be used as the health check.
- Steady state = 4 registered connections (`connIndex=0..3`, locations `cgk*` Jakarta / `sin*` Singapore) + journal silence.

## Fast path (restart-first — the precheck output IS the diagnosis)

1. One evidence batch — state, recent errors, flap size:
   ```bash
   systemctl status cloudflared --no-pager | head -15
   journalctl -u cloudflared -n 60 -o cat | grep -E 'Registered|Lost connection|TLS handshake'
   journalctl -u cloudflared --since '24 hours ago' -o cat | grep -c 'TLS handshake with edge error'
   ```
   Hundreds of handshake timeouts per day = chronic degradation of the active transport.
2. Restart — cheap, restores connections, and re-runs the precheck:
   ```bash
   systemctl restart cloudflared; sleep 30
   journalctl -u cloudflared --since '2 min ago' -o cat | tail -25
   ```
3. Read the precheck block: per region (region1/region2) it reports DNS Resolution / UDP Connectivity / TCP Connectivity / Cloudflare API pass-fail, then `precheck complete ... suggested_protocol=<quic|http2>`. A failing `TCP Connectivity` ("HTTP/2 connection is blocked or unreachable") with `suggested_protocol=quic` means the http2 path is degraded — flip protocol (below). Trust precheck over deeper forensics.
4. Confirm recovery: four `Registered tunnel connection` lines with `protocol=<yours>` and zero new `ERR` lines; re-run the public probes.

## Protocol switch (http2 <-> quic)

The healthy transport flips over time as path filtering/congestion changes — never assume the last forced protocol is still right; re-read `suggested_protocol` every incident. Prefer `--protocol auto` in the unit (cloudflared then picks per its precheck); pin `--protocol quic` or `--protocol http2` explicitly only when you must force one during an incident. History: quic has failed with `:7844: i/o timeout` and with `timeout: no recent network activity` while TCP 443 to the same edge stayed up, and http2 has failed with `TCP Connectivity FAIL` while QUIC passed — so "the protocol that worked last week" is not a default.

Symptom that means flip now: repeated `WRN Connection terminated error="failed to dial to edge with quic: timeout: no recent network activity"` plus `ha_connections` oscillating 2–4 while endpoints still answer 200 from the surviving slots.

```bash
cp /etc/systemd/system/cloudflared.service /root/.hermes/cache/scratch/cloudflared.service.bak
sed -i 's/--protocol http2/--protocol quic/' /etc/systemd/system/cloudflared.service   # reverse: swap the two strings
systemctl daemon-reload && systemctl restart cloudflared
```

`daemon-reload` is mandatory — a bare restart reuses the old ExecStart. Verify after ~30s with step 4 above.

**Asymmetric throughput = transport throttling, not an app fault.** Benchmark the same upload both ways — `curl -T <file> http://127.0.0.1:<port>/<path>` vs `curl -T <file> https://<host>/<path>`. Localhost instant (hundreds of MB/s) while the tunnel measures ~100 KB/s, downloads normal, and the journal fills with `Incoming request ended abruptly: context canceled` on the PUT/POST while GETs stay green → the active transport's upload path is throttled and large browser uploads die at Cloudflare's proxy timeout with HTTP 524 mid-transfer. Flip the protocol; do not debug the app behind it. A partial file left at the target path after such a failure is corrupt — delete it before any retry.

## Verification rules

- Connection count is the health metric, not endpoint reachability: a degraded tunnel serves 200s from 1/4 connections while three slots retry forever — never conclude "fine" from a green curl alone.
- QUIC is UDP: `ss -tnp | grep cloudflared` no longer lists the tunnel and `ss -unp` may show nothing either. The journal's `Registered tunnel connection ... protocol=quic` lines are the authoritative proof — never diagnose "down" from ss alone.
- Cleared = 4 registrations + no fresh handshake `ERR`/`WRN` lines + public probes green.

## Remote shell access from outside (SSH)

There is no inbound reachability: CGNAT. A `bash /dev/tcp/<egress-ip>/22` hairpin
test can answer from the carrier/NAT and look like success — never conclude "SSH
is public" from it. Compare banners instead: this host is Debian 12 / OpenSSH
9.2, so an `OpenSSH 8.4p1 Debian-5+deb11u7` banner on the egress IP proves a
different machine. `curl https://internetdb.shodan.io/<ip>` gives hostnames,
open ports and CVEs from outside — the fastest truth about what is exposed.

Working paths, in order of effort:
1. Tailscale mesh (Recommended for Termius & mobile clients) — nothing to install on the client beyond the app, survives roaming/mobile data. Connect directly to Tailscale IP `IP-TAILSCALE` on port 22. Full procedure and the auth-link trap:
   `references/remote-shell-tailscale.md`.
2. Existing tunnel hostname `ssh-direct.DOMAIN-NENDI-WEB-ID → ssh://localhost:22`, consumed
   with `cloudflared access ssh --hostname ssh-direct.DOMAIN-NENDI-WEB-ID`. Needs the
   cloudflared binary on the client (OpenSSH CLI or Termux on Android). **Note:** Mobile clients like **Termius** do not support `ProxyCommand` or custom command wrappers.

Interactive work over a phone connection belongs in tmux: `/usr/local/bin/htui`
attaches-or-creates session `hermes` running `hermes --tui`. A bare `hermes` dies
with the socket; inside tmux re-attaching resumes the conversation.

## Pitfalls

- Tunnel-watchdog: `portal` sekarang mengembalikan `302` ketika sehat (bukan `200` semata). Jangan menganggap `302` = sehat dan `530` = sehat — `302` adalah redirect yang diharapkan dari portal gateway, `530` adalah Cloudflare origin error dan HARUS diperlakukan sebagai masalah. Jika watchdog sempat melaporkan `portal HTTP 530` sebagai `[TUNNEL] OK`, itu bug di logika klasifikasi.

- **`no more connections active and exiting` = every slot lost at once, restart the unit now.** When the journal shows repeated `TLS handshake with edge error ... :7844: i/o timeout` on connIndex 0..3 followed by `Unregistered tunnel connection` + `no more connections active and exiting`, the process exits and systemd's `Restart` brings it back — but `RestartSec` plus a full precheck run can leave hostnames answering `530` for a minute or more. Two rules follow: (a) a `530`/error on ONE hostname is never evidence that its service is down — check `ss -tlnp | grep <port>` and `curl 127.0.0.1:<port>` first, because a healthy local app behind a dead tunnel looks identical to a dead app; (b) when the whole surface is `530`, do NOT restart app services — fix the tunnel.
- **Stale /etc/hosts pin is a CAUSE of failure, not a fix.** Entries `IP-ARGO1 REGION1-ARGO` / `IP-ARGO2 region2...` (some older notes recommend adding them for `Could not lookup srv records`) pin cloudflared to two old IPs → precheck `UDP FAIL` + `TCP FAIL` together while plain HTTPS from the box works. Diagnose by comparing `getent hosts REGION1-ARGO` (should be many IPs) against `dig +short ... @1.1.1.1`; one static IP = stale pin. Fix is comment-out the pin and restart, never add another pin.

- **MTU blackhole**: Jika tunnel QUIC gagal dengan `timeout: no recent network activity` dan TCP ke edge IP terhubung, turunkan MTU interface ke 1280 (`ip link set <interface> mtu 1280`) sebelum restart tunnel. Ini mencegah ClientHello ~1300 byte terpotong oleh router/proxy.

- **Protocol flip**: Jika precheck menampilkan `suggested_protocol=http2` saat QUIC error berulang, atau sebaliknya, selalu lakukan `sed -i 's/--protocol http2/--protocol quic/' /etc/systemd/system/cloudflared.service && systemctl daemon-reload && systemctl restart cloudflared`. Jangan mengasumsikan stickiness — re-read every incident.
- **Adding a hostname via cf-manager API** (:3010, `cf-manager` docker, account `nendi` id `ACCOUNT-ID-CF...`). Secret from container env (`docker inspect cf-manager` → `API_SECRET`). Two steps, both mandatory — either one alone leaves the hostname dead:
  1. **DNS CNAME first**: `POST /api/dns/domains/<zone>/records` body `{"type":"CNAME","name":"<sub>","content":"<tunnel-id>.cfargotunnel.com","proxied":true,"ttl":1}`. Without this, `curl` returns `Could not resolve host` (000), not 404/530.
  2. **Ingress rule second**: `PUT /api/tunnels/accounts/1/tunnels/<tunnel-id>/config` body `{"ingress":[...]}`. The PUT is a FULL REPLACE: GET current config, insert new rule before `http_status:404` catch-all, PUT entire array back. **PUT body shape: bare `{"ingress":[...]}` at top level** — wrapping as `{"config":{"ingress":[...]}}` returns `HTTP 400` and leaves config untouched. GET returns `data` as flat array; build PUT from that array directly. Successful PUT echoes `version` incremented — verify before trusting the write.
  - **Headers**: Always send `Authorization: Bearer $SECRET` + `User-Agent: Mozilla/5.0` + `Content-Type: application/json`. Missing `User-Agent` triggers Cloudflare WAF 403 even with valid bearer.
  - **Localhost preference**: Ingress services must point to `http://127.0.0.1:<port>` or `http://localhost:<port>`, NOT LAN IPs (`192.168.x.y`). The host IP is DHCP-assigned and drifts (observed `.111`, `.131`, `.132`) — localhost routing survives lease changes.
  - **Service location pre-flight**: Before adding ingress, confirm the target service listens on the host that owns the tunnel: `ss -tlnp | grep <port>` on main host for tunnel `TUNNEL-MAIN-ID`, `ssh instabox 'ss -tlnp | grep <port>'` for `TUNNEL-INSTABOX-ID`. A service on the main host (e.g. `bansos` on `0.0.0.0:17070`) cannot be reached by an Instabox-tunnel ingress (`localhost:17070` inside VM is empty → 502).
  - Verify from outside with `curl --resolve <host>:443:<edge-ip> https://<host>/` (WARP intercepts public names to `198.18.x` locally; direct HTTPS fails). After DNS creation, loop `dig +short <host> @1.1.1.1` — propagation can take minutes.
- **A hostname in ingress with no DNS record returns `000` (does not resolve), not `404`/`530`.** `curl` → `Could not resolve host` while every neighbour subdomain answers fine means the zone record is missing, not the tunnel or the app. Symptom that isolates it: `dig NS <zone> @8.8.8.8` shows the Cloudflare nameservers (zone delegated, fine) but `dig A <host> @<zone-ns> +short` is empty — the zone is healthy and the record simply does not exist. Subdomain ingress rules do not create DNS; the record is a separate write, and the apex (`DOMAIN-NENDI-MY-ID`) needs its own record just like `www`.
- **Instabox is a separate VM, not the same host.** Services on Instabox (Hermes `58387`, iskanflix `5376`, OmniRoute/Ollama `20128`) are NOT reachable from the main host via `127.0.0.1:<port>` or LAN IP — they live in Instabox's network namespace. Diagnosing "service down" by curling `localhost`/LAN from the main host always gives connection refused; run `ss -tlnp` (or `curl`) **inside** the VM (`ssh instabox 'ss -tlnp'`) before concluding a service is dead. Domain split is enforced: `*.DOMAIN-NENDI-WEB-ID` → main tunnel `TUNNEL-MAIN-ID` (main host), `*.DOMAIN-NENDI-MY-ID` → Instabox tunnel `TUNNEL-INSTABOX-ID` (VM). An ingress in the wrong tunnel (e.g. `iskanflix.DOMAIN-NENDI-WEB-ID → http://127.0.0.1:5376` in main tunnel) returns 502 because the main host has no 5376 listener — fix by moving the hostname to the correct tunnel, not by starting a service on the wrong box.
  - **Main host services** (tunnel `TUNNEL-MAIN-ID`): `bansos` (17070), Hermes dashboard (9119), portal (3005), drama (3003), clipper (3000), clip (3006), apps (3008), music (3009), oto (3007), stream (8080), file manager TinyFileManager (5244), ssh (7781), owrt (80), metacubex (9090), andromodem (49153), 9r (20127), omni/llm (20128), cf (3010), DOMAIN-NENDI-WEB-ID root (3004).
  - **Instabox services** (tunnel `TUNNEL-INSTABOX-ID`): OmniRoute/Ollama (20128), iskanflix (5376), Hermes (58387).
- **Cloudflare Edge WAF blocks requests with no/empty User-Agent.** Calling `https://cf.DOMAIN-NENDI-WEB-ID/api/...` (or any public hostname fronted by the tunnel) from Python `urllib` or bare `curl` returns `HTTP 403 Forbidden` even with a valid `Authorization: Bearer` token — the WAF challenge/reject is the cause, not the secret. Always send `User-Agent: Mozilla/5.0` (plus the standard browser headers) on every request through the public tunnel hostname. The same API works unauthenticated over `http://127.0.0.1:3010` locally, so prefer the local loopback when the caller is on the main host.
- **Instabox subdomain helper**: `/root/add_subdomain.py` on Instabox adds a subdomain end-to-end (DNS CNAME + tunnel ingress). Usage: `sudo python3 /root/add_subdomain.py <subname> <domain> <port>`. Targets tunnel `TUNNEL-INSTABOX-ID` (Instabox). **Endpoint must be `https://cf.DOMAIN-NENDI-WEB-ID` + `User-Agent: Mozilla/5.0`** — `http://127.0.0.1:3010` and `http://172.17.0.1:3010` are NOT reachable from inside the VM (different network namespace; `Connection refused`), so a script hardcoding loopback silently fails on every call. Rewrite via base64 (`echo <b64> | base64 -d | sudo tee /root/add_subdomain.py`) to avoid heredoc quoting damage; `sudo tee` required because `/root` is not writable by SSH user. Main-host equivalent: `/root/add_instabox_subdomain.py` — runs on main host, targets Instabox tunnel.
- **Pre-flight before adding any subdomain: confirm the target service listens on the host that owns the tunnel.** `ss -tlnp | grep <port>` on the main host for tunnel `TUNNEL-MAIN-ID`, `ssh instabox 'ss -tlnp | grep <port>'` for `TUNNEL-INSTABOX-ID`. A service on the main host (e.g. `bansos` on `0.0.0.0:17070`) cannot be reached by an Instabox-tunnel ingress (`localhost:17070` inside the VM is empty → 502); the fix is routing that hostname through the main tunnel, never starting a duplicated service on the wrong box.
- **Scanning the egress IP with nmap audits the carrier, not this host.** `nmap <ifconfig.me result>` returns whatever the CGNAT pool exposes to that address (telnet, RDP, netbios, someone else's nginx) and none of it is yours — never present it as this server's attack surface. Confirm identity first (`bash -c 'exec 3<>/dev/tcp/<ip>/22; head -1 <&3'` and compare the `OpenSSH ... Debian-...` banner against `ssh -V`), then scan the real LAN address (`ip -4 addr show <iface>`) for the actual open-port inventory. Exposure that matters here is the `0.0.0.0` listeners (`ss -tlnp | awk '$4 !~ /^127\.|^\[::1\]/'`): ttyd 7681 has no auth and omniroute 20128 runs without an API key, with ufw/iptables empty.
- A 502 through a HEALTHY tunnel means the downstream service is dead on the box, not a tunnel fault: `nc -z 127.0.0.1 <port>`, then `systemctl start <unit>`. Known self-stopping units on this host: alist 5244, USER-drama 3003, autoclipper-webjs 3000, autoclipper-v3 3006, ttyd 7681 + ttyd-pwa 7781, USER-portfolio 3004 (DOMAIN-NENDI-WEB-ID root), hermes-dashboard 9119.
- Edge `TLS handshake ... i/o timeout` is NOT a local MTU/firewall problem when TCP to the same IP:port connects, `ping -M do -s 1472 <edge-ip>` passes, and `ip -s link show enp2s0` counters are clean — that combination means the path degrades ONE transport; flip it instead of rebuilding the network stack. One evidence batch is enough; restart-first.
- All `connIndex` lost at once ("Lost connection with the edge" / "connection with edge closed") = external event (PoP or path). Cross-check `https://www.cloudflarestatus.com/api/v2/summary.json` (CGK/SIN component status) and `/api/v2/incidents/unresolved.json` — the overall banner and region components can read "major outage" from stale metadata while the incidents list shows nothing active; the per-PoP component + incident list are the signal.
- User expects quick remediation on ops incidents — restart early, keep each diagnostic stage to a single batched command, report result-first then cause, short.
- Journal noise to ignore: `Tunnel connection curve preferences: [X25519MLKEM768 ...]` and `ICMP proxy feature is disabled` (ping_group_range).
- cloudflared ships from the apt package; a protocol flip fixes path issues — version bumps are not the remedy.

- **Standing user rule: never modify the OpenWrt router (`192.168.1.1`).** Diagnose tunnel/network incidents from the server side only (curl, journal, TCP probes); do not SSH into the router to change firewall/nft/QoS even when it looks like the cause — route the finding to the user instead. SSH to it fails anyway (password auth only, no key).
- **Both transports failing simultaneously = path-level interference; stop flipping protocols.** Signature: QUIC connections register then die within seconds (`failed to accept QUIC stream: timeout: no recent network activity`) AND a forced `--protocol http2` gets `TLS handshake with edge error: EOF` on every attempt, while HTTPS to cloudflare.com:443 stays 200, plain HTTP to non-Cloudflare hosts times out, outbound SSH closes during banner exchange, and ICMP shows 100% loss. That is ISP DPI/throttling or a middlebox killing non-standard-HTTPS traffic selectively — cycling `auto`/`http2`/`region us` in circles is wasted effort. Leave `--protocol auto` (it retries and reattaches when the path clears), keep local services healthy, and tell the user the blocker is outside the box. A tunnel on a DIFFERENT network answering 307/302 while this host 530s proves config/DNS are innocent — check that first to avoid re-debugging correct configuration.
