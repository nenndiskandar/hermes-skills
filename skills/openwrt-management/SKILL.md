---
name: openwrt-management
description: "Use when managing OpenWrt: WiFi, voucher portal, DNS, SSH."
version: 1.5.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [openwrt, openclash, dns, router, mihomo, modem, speedtest, bandwidth]
    related_skills: []
---

# OpenWrt Management Skill

**User:** USER (USER)
**Preferences:** Direct concise execution, no emoji spam, continue without prompting

## When to Use

Load this for any work on the OpenWrt routers (192.168.1.1, Amlogic B860H class): inspecting
interfaces or services, changing WAN/LAN/WiFi/DNS/firewall, recovering SSH or LuCI access,
enabling a hotspot, building a voucher or captive portal, or benchmarking the link.

## Always-on Rules

### 1. WAN Interface Verification
**Trigger:** Check OpenWrt network status
**Rule:** After any network change, verify actual interfaces exist before configuring WAN. Use `ip link show` or `cat /sys/class/net/` to list real interfaces before applying configuration. Misidentifying WAN device (e.g., configuring eth1 when only eth0 exists) will lock out network access.
**Command:** `ip link show` / `cat /sys/class/net/`

### 2. DNS Configuration via dnsmasq
**Trigger:** Set up DNS server or domain redirects
**Rule:** Use `/etc/dnsmasq.d/` for custom redirects; copy config to `/tmp/dnsmasq.cfg01411c.d/` after editing for immediate effect. Avoid modifying `/var/etc/dnsmasq.conf.cfg01411c` directly as it gets overwritten on restart.
**Command:** `uci add dnsmasq host`, `uci set dhcp.@host[-1].host=...`, `uci set dhcp.@host[-1].ip=...`, `/etc/init.d/dnsmasq restart`

### 3. WiFi Hotspot Without Password
**Trigger:** Set up AP mode WiFi
**Rule:** Use `uci set wireless.radio0.disabled='0'` and `uci set wireless.default_radio0.encryption='none'`. For captive portal, also set firewall zone `forward='REJECT'` to prevent internet access until login. Use `wifi up` to activate.
**Command:** `uci set wireless.radio0.disabled='0'` / `uci set wireless.default_radio0.encryption='none'` / `uci commit wireless` / `wifi up`

### 3b. Isolate WiFi From LAN Before Any Captive Portal
**Trigger:** Any hotspot / voucher / captive-portal work, or "enable WiFi" on a router that also serves the wired uplink and the SSH session
**Rule:** Do not enable the radio while `wifi-iface` still has `option network 'lan'`. Create a separate bridge + interface (e.g. `br-guest` 192.168.10.1/24), its DHCP pool and firewall zone, then repoint `wireless.default_radio0.network` to that interface. One bridge = one L2 segment, and a portal applied to it gates the wired clients and your own SSH connection along with the WiFi clients. Full command sequence: `references/guest-network-isolation.md`.
**Command:** `uci add network device` → `br-guest` + `ports` + `uci rename` the interface → `dhcp.guest` → `firewall zone guest` + forwarding to wan → `uci set wireless.default_radio0.network='guest'`

### 3c. Scheduled Rollback for Risky Remote Network Changes
**Trigger:** Applying network / firewall / wireless changes over an SSH session that the change itself could interrupt
**Rule:** Before applying, drop a `nohup` script on the router that sleeps N seconds (180 is enough), restores the `/etc/config/*` backups and reloads the services — then cancel it with `kill <pid>` once connectivity is confirmed. The reboot-and-lose-the-router failure mode is unrecoverable without physical access, so always leave an automatic path back.
**Command:** backup to `/root/cfg-backup/` → `nohup /tmp/rollback.sh &` (echo the PID) → apply → verify → `kill <pid>`

### 4. Captive Portal DNS + Server
**Trigger:** Redirect domains to router for captive portal
**Rule:** Add `address=/domain.com/192.168.1.1` to `/etc/dnsmasq.d/captive.conf` AND copy config to `/tmp/dnsmasq.cfg01411c.d/` for immediate effect. Disable `rebind_protection` in dhcp config if domain redirects fail. Set `uhttpd` home to `/www/` and place HTML files there.
**Command:** `echo 'address=/domain/192.168.1.1' >> /etc/dnsmasq.d/captive.conf` / `cp /etc/dnsmasq.d/captive.conf /tmp/dnsmasq.cfg01411c.d/` / `/etc/init.d/dnsmasq restart`

### 5. SSH Access Recovery After Package Install
**Trigger:** SSH (dropbear) stops working after installing new packages (e.g., openNDS), or SSH/LuCI stops accepting credentials
**Rule:** If SSH fails post-install, access via LuCI browser at `http://192.168.1.1/cgi-bin/luci/`, go to **System → Administration → SSH Access**, and re-enable `Allow SSH login for root` + `Password Authentication`. If LuCI is inaccessible, perform factory reset (hold Reset button 10-15s).
**Command:** LuCI web → System → Administration → SSH Access → Save & Apply

### 5a. Primary Access Path: SSH Over LAN, Not LuCI Forms
**Trigger:** Need to inspect or change router config
**Rule:** Use `sshpass -p '<root-password>' ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null root@192.168.1.1 '<cmd>'` over the wired LAN. Do NOT spend turns scripting `curl` POSTs against `/cgi-bin/luci/` to log in — every attempt returns the same `403` + `x-luci-login-required: yes`, so you cannot tell a wrong password from a working one, and even the tunnel URL behaves identically. Confirm the root password with the user and go straight to SSH. Keep LuCI for what only it shows (menu inventory, screenshots for the user); do the work over SSH.
**Command:** `sshpass -p '<pw>' ssh root@192.168.1.1 'uci show network; brctl show; logread | tail -20'`

### 5c. Show The User The LuCI Screen When They Ask For "Tampilan"
**Trigger:** User asks what the router UI looks like, or wants to see the result of a network change
**Rule:** Take a real screenshot from the LuCI session and deliver it as an image — do not describe the dashboard in prose. Log in once in the browser, navigate to the relevant page (`/cgi-bin/luci/admin/network/network` for interfaces, `/network/wireless` for radio/SSID), `capture_screenshot()`, copy the PNG into a stable path, and reply with `MEDIA:/path`. A text dump of `document.body.innerText` is a useful supplement, never a substitute.


### 5b. Fallback Access Via Cloudflare Tunnel
**Trigger:** LAN SSH (`ssh root@192.168.1.1`) and LuCI (`http://192.168.1.1/cgi-bin/luci/`) are both unreachable or reject credentials
**Rule:** This router (iskanWRT, Amlogic B860H) is also exposed through Cloudflare tunnels managed by cf-manager. Use these instead of fighting the LAN path:
- LuCI web: `https://owrt.DOMAIN-NENDI-WEB-ID` → `http://192.168.1.1:80`
- Interactive shell (ttyd): `https://sshowrt.DOMAIN-NENDI-WEB-ID` → `http://192.168.1.1:7681`
- MetaCubeXD / Mihomo dashboard: `https://metacubex.DOMAIN-NENDI-WEB-ID` → `http://192.168.1.1:9090`
**Command:** open the tunnel URL in a browser; no credentials needed on the tunnel side

### 3d. Voucher Portal Stack That Works Here: nodogsplash + binauth
**Trigger:** User wants a voucher hotspot ("biar bisa voucheran") on this router
**Rule:** Skip opennds/pirania/daloRADIUS firmware swaps. `opkg install nodogsplash`, point it at the guest netdev, add a binauth shell hook that validates codes against a flat-file DB, and serve an admin CGI panel from the LAN. Include tariff badge and direct WhatsApp purchase button (`https://wa.me/<number>?text=...`) on the splash page so users can easily buy vouchers. Hostname lookup via `/tmp/dhcp.leases` enriches the online clients table with device names (e.g. Xiaomi-11T). `gatewayinterface` takes the **netdev name** (`phy0-ap0`), never the uci interface name (`guest`). Full config, verify steps and daily ops: `references/voucher-portal-nodogsplash.md`. Disable firewall flow offloading (`flow_offloading='0'`) so packet marking (`0x30000`) works and authenticated clients can reach the internet.
**Command:** `uci set nodogsplash.@nodogsplash[0].gatewayinterface='phy0-ap0'` + `gatewayiprange='192.168.10.0/24'` + `binauth='/usr/bin/voucher-auth.sh'` → `uci set firewall.@defaults[0].flow_offloading='0'` → `/etc/init.d/nodogsplash restart` → `ndsctl status`

### 6. Firewall Zone Configuration
**Trigger:** Manage network access for WiFi clients
**Rule:** Zone `lan` output can be set ACCEPT or REJECT. `forward=REJECT` blocks internet for clients. Change to `forward=ACCEPT` if clients need internet after "login". Always restart firewall: `/etc/init.d/firewall restart`.
**Command:** `uci set firewall.@zone[0].forward='REJECT'` / `uci commit firewall` / `/etc/init.d/firewall restart`

### 7. Network Bandwidth Testing
**Trigger:** Measure upload/download throughput from OpenWrt host to public internet
**Rule:** Run `speedtest --simple --bytes` from speedtest-cli. Do not pass `--multi` — speedtest-cli v2.1.3 does not support it (only `--single` for single-connection). Use custom speedtest endpoints (e.g. `cbn.speedtestcustom.com`) for ISP-specific benchmarks; results vary by server selection and method. Install via venv: `python3 -m venv /root/.hermes/venv && /root/.hermes/venv/bin/pip install speedtest-cli` then `/root/.hermes/venv/bin/speedtest --simple --bytes`.
**Command:** `/root/.hermes/venv/bin/speedtest --simple --bytes`

## Pitfalls (Generalizable Rules + Why)

### Pitfall: Nodogsplash 5.0.2 microhttpd Returns 503/500 on OpenWrt 24.10 with Modern libmicrohttpd
**Why:** Nodogsplash 5.0.2 bundled with standard OpenWrt package feeds often crashes or throws HTTP 500 / 503 Internal Server Error when interacting with newer versions of `libmicrohttpd` (v1.0+) due to internal API/callback mismatches.
**Rule:** Avoid relying on Nodogsplash's internal webserver (`port 2050`) for custom splash pages if it throws HTTP 500. Instead, use an independent `uhttpd` instance or route captive interception through standard uhttpd CGI (`/cgi-bin/wifi-login`), or keep Nodogsplash strictly as a firewall/binauth controller without serving complex htdocs templates.

### Pitfall: Raw 302 Redirect Confuses Mobile Captive Portal Browsers
**Why:** Immediate raw 302 redirects to external domains upon successful voucher login can cause Android/iOS captive portal webviews (CPD) to stall or fail to dismiss the sign-in notification.
**Rule:** Return an explicit success screen with `meta-refresh` (e.g., 2 seconds) pointing to the destination URL (e.g., `http://www.google.com`), giving captive assistants time to detect active internet (`generate_204`) and close cleanly.

### Pitfall: Unsanitized `$redir` Causes `404 /cgi-bin/redir`
**Why:** When clients visit the splash page directly (or CPD sends non-standard parameters), `$redir` can contain literal `"redir"` or unencoded paths. A CGI redirecting via `Location: $REDIR` treats `"redir"` as a relative URI, resolving to `/cgi-bin/redir` which does not exist on uhttpd.
**Rule:** Always validate and sanitize `$REDIR` in login handlers: default to `http://www.google.com` if `$REDIR` does not match `http://*` or `https://*`. Render validation errors directly in-place with HTTP 200 rather than looping redirects.

### Pitfall: WhatsApp Link in Captive Portal (Use Custom URL Scheme `whatsapp://`)
**Why:** Using `https://web.whatsapp.com/...` attempts to open WhatsApp Web (fails on mobile browsers / asks for QR code). Standard web links (`https://api.whatsapp.com/...` or `wa.me`) require browser HTTP/HTTPS transport that may be blocked or trapped inside restricted mobile captive portal webviews.
**Rule:** For captive portal splash pages, use deep links with custom scheme `whatsapp://send?phone=<country_code_number>&text=<encoded_text>`. When clicked on Android/iOS, this invokes the native WhatsApp application directly without browser routing. HP operating systems automatically route background app traffic via cellular data when Wi-Fi lacks internet access.

### Pitfall: Destructive Database Actions Belong in Dedicated Settings Page
**Why:** Placing a "Reset DB" or full wipe button on the primary header or main dashboard creates severe risk of accidental voucher database loss during routine checks or voucher generation.
**Rule:** Isolate destructive administrative actions (Reset DB, Change Admin Password) inside a dedicated Settings page (`?page=settings`), requiring explicit secondary confirmation dialogs (`confirm(...)`), leaving the main dashboard focused purely on operational stats and voucher lists.

### Pitfall: Single Active Session with Dynamic MAC Takeover
**Why:** Mobile devices (Android/iOS) enable MAC address randomization by default. Permanently locking a voucher to a single MAC prevents users from reconnecting if their MAC changes or reconnects under a randomized address.
**Rule:** Implement single active session semantics: record the active voucher's remaining time window (`activation_epoch + duration_sec`), but automatically kick the old MAC (`ndsctl deauth <old_mac>`) and register the new incoming MAC address when a valid, unexpired voucher code is submitted from a different MAC.

### Pitfall: Hostname Resolution for Captive Portal Clients
**Why:** Nodogsplash client lists (`ndsctl clients`) report only IP and MAC addresses, leaving device ownership ambiguous on the admin dashboard.
**Rule:** Enrich client monitoring tables by cross-referencing MAC addresses against `/tmp/dhcp.leases` (field 2 = MAC, field 4 = Hostname). Display detected hostnames (e.g. `Xiaomi-11T`) alongside IPs and MACs.

### Pitfall: ndsctl deauth Requires Lowercase MAC & Authenticated State
**Why:** Nodogsplash client lookups (`ndsctl deauth` or `ndsctl auth`) are case-sensitive and expect lowercase MAC addresses (e.g., `be:a4:ed:57:89:03`). If uppercase MAC or a client in `Preauthenticated` state is targeted, ndsctl fails with `Client <mac> not found`.
**Rule:** Always normalize MAC strings to lowercase (`tr '[:upper:]' '[:lower:]'`) before calling `ndsctl deauth "$M"` or `ndsctl auth "$M"`.

### Pitfall: Strict 1-MAC Binding Fails with MAC Randomization (Use Single Active Session)
**Why:** Android and iOS randomize MAC addresses per connection by default. Permanently locking a voucher to the first MAC locks legitimate users out upon reconnect.
**Rule:** Enforce a Single Active Session policy: validate vouchers within their active time window (`activation_ts + duration`), but automatically deauth/kick (`ndsctl deauth <old_mac>`) the previous MAC whenever a new MAC logs in with that code.

### Pitfall: Routing Guest Voucher Clients Through OpenClash — Let TUN Do It
**Why:** OpenClash in `redir-host-tun` mode already forwards LAN clients through its own utun interface once `enable_rule_proxy='1'` is set; the iptables/nftables `nat` rules it prints are only DNS hijack plus TUN accept marks. Adding your own REDIRECT chain on top (into `:7892`) creates a second path that either hijacks the pre-auth splash (`:2050`) or sends authenticated clients into the redir-port — which stalls them when `authentication` is enabled and needs proxy auth headers that a transparent client never sends. Result: captive portal AND internet both dead, with the client stuck at `pre=000` / `google=000`.
**Rule:** Do the minimum — `uci set openclash.config.enable_rule_proxy='1'` + `uci commit openclash` + restart OpenClash. Do NOT insert REDIRECT rules into `ndsOUT`, `nat PREROUTING`, or a new nft chain for guest HTTP/HTTPS; leave `ndsOUT` exactly as nodogsplash built it (gateway RETURN, mark RETURN, DNAT port 80 → `:2050`, ACCEPT). If `openclash.@authentication[0].enabled='1'`, set it to `0` before relying on any redirect-based path — transparent clients cannot answer a proxy auth challenge. Verify by exit IP, not by rule inspection: a real WiFi client must show the proxy node's IP while the router's own `curl https://ipinfo.io/ip` shows the WAN IP. Recipe and rule-reading decision table: `references/openclash-guest-routing.md`.

### 8. One Target, One Answer — Do Not Oscillate Between Proxy Paths
**Trigger:** Working out where traffic exits (which ISP / which selector), or any guest-routing change that keeps "not working"
**Rule:** Decide the intended exit once — ask the user if unclear — then make exactly one change, verify the exit IP from a real client, and stop. Do NOT flip `GLOBAL` between `DIRECT` and node selectors, or tear down and rebuild `nat PREROUTING`, hoping a different combination lands. Each flip invalidates the previous test and reads to the user as "kacau". If two runs give different answers, the diff is state you changed in between, not a new discovery — revert to the last verified-good state before trying another variant.
**Command:** `curl -s --interface <wlan> https://wtfismyip.com/json` from the client, plus the selector chain from `:9090/proxies/GLOBAL` → `MODEM.1`; report both, then stop.

### User Style: Compact & Dense UI for Router Admin Panels
**Why:** User specifically prefers concise, dense, and streamlined interfaces on router management pages. Bulky cards and excessive margins make monitoring client tables and voucher lists unwieldy on mobile.
**Rule:** Design admin panels with compact tables (font 11-12px, padding 4-6px, monospaced codes/MACs, dense grids) so stats, voucher lists, and online clients fit neatly on a single screen without endless scrolling.

### Pitfall: Flow Offloading Breaks Nodogsplash Packet Marking
**Why:** OpenWrt flow offloading (`flow_offloading='1'`) bypasses iptables `mangle` table for established connections. This causes authenticated client packets to miss the `mark 0x30000` set by `ndsOUT`, leading them to be dropped/rejected by `ndsNET`.
**Rule:** When deploying nodogsplash or any captive portal utilizing iptables packet marking on OpenWrt, disable flow offloading (`uci set firewall.@defaults[0].flow_offloading='0'`).

### Pitfall: SSH Connection Reset During Key Exchange
**Why:** `kex_exchange_identification: read: Connection reset by peer` on port 22 means the router is mid-reboot/reload, not that credentials are wrong. The SSH daemon is not yet ready to complete handshake. Once the router finishes booting, the listener comes back and normal auth applies.
**Rule:** When SSH to 192.168.1.1 resets at key exchange, wait for the router to finish restarting (user confirms restart), then retry. Do NOT treat the reset as an authentication failure or escalate to credential resets on that evidence alone.

### Pitfall: LuCI Login Returns 403 With Login-Required Header
**Why:** An unauthenticated request to `/cgi-bin/luci/` gets `HTTP 403` with header `x-luci-login-required: yes`. A POST with `luci_username`/`luci_password` that does not match returns the same 403 — there is no distinct "wrong password" status to distinguish empty-password setups from credential-locked ones.
**Rule:** When LuCI returns 403, do not assume the password is blank. Try the tunnel fallback (`https://owrt.DOMAIN-NENDI-WEB-ID`) which bypasses LuCI auth, or confirm credentials with the router owner before brute-forcing.

### Pitfall: WiFi AP Interface Is Renamed From wlan0
**Why:** Once the AP starts, the driver renames the netdev — rtl8189fs on this hardware turns `wlan0` into `phy0-ap0` (`dmesg`: `phy0-ap0: renamed from wlan0`). Any later `ip a show wlan0` returns `Device "wlan0" does not exist`, which reads like the radio failed to come up.
**Rule:** Never verify a running AP by name `wlan0`. Use `iwinfo` for the SSID/channel and `brctl show` for bridge membership; the member of the guest bridge is the AP netdev under whatever name the driver gave it.

### Pitfall: WiFi AP Not Starting On Boot Due to CRLF in `/lib/wifi/mac80211.sh`
**Why:** Vendor-built or custom OpenWrt images (like Amlogic armbian/ophub builds) often carry CRLF line endings in `/lib/wifi/mac80211.sh`. BusyBox ash fails on `\r` tokens during boot, aborting `/sbin/wifi up` with `syntax error: unexpected word (expecting "in")`. The WiFi radio never initializes on boot, even though `disabled '0'` is set in `/etc/config/wireless`.
**Rule:** When WiFi AP does not come up after reboot or `wifi status` throws syntax errors, run `sed -i "s/\r$//" /lib/wifi/mac80211.sh`. Also ensure `/sbin/wifi up` is explicitly invoked in `/etc/rc.local` (`sleep 3 && /sbin/wifi up`) followed by `/etc/init.d/nodogsplash restart` so the radio and captive portal are guaranteed to turn on after all custom network services initialize.

### Pitfall: Dnsmasq Refuses DHCP on Dedicated Guest AP Interface (`phy0-ap0`)
**Why:** Dnsmasq can detect transient traffic or assume an existing DHCP server is already listening on `phy0-ap0`, logging `found already running DHCP-server on interface 'phy0-ap0' refusing to start` and `no address range available for DHCP request via phy0-ap0`. Client smartphones associate to the SSID but fail to obtain an IP address and promptly disconnect.
**Rule:** Always enforce authoritative DHCP binding on the guest pool by setting `uci set dhcp.guest.force='1'`, commit, and restart dnsmasq. Verify generated config in `/var/etc/dnsmasq.conf.*` contains the `dhcp-range=set:guest,...` line.

### Pitfall: wifi reload Fails With `\r: not found` / syntax error
**Why:** `/lib/wifi/mac80211.sh` in some vendor-built images carries CRLF line endings, so BusyBox `sh` reads `wlan\r` as a token and aborts with `syntax error: unexpected word`. The radio is usually still fine — the reload wrapper is what broke.
**Rule:** When `wifi reload` emits `\r: not found`, run `sed -i "s/\r$//" /lib/wifi/mac80211.sh` to permanently fix line endings, then run `wifi up`. Verify state with `iwinfo` / `brctl show`.

### Pitfall: uci batch Cannot Name A Section Inline
**Why:** `uci set network.@interface[-1].=guest` or `uci set network.@interface[-1]=guest` inside a batch aborts the whole batch with `Parse error (unknown) at line 1`, leaving a partially written config with an unnamed `config interface` block.
**Rule:** Add the section, set its options, then name it with `uci rename <pkg>.@<type>[-1]='<name>'`, and commit afterwards. If an unnamed block already landed in the file, fix the `config interface` line directly rather than re-running the batch.

### Pitfall: Editing /etc/init.d/nodogsplash In Place Breaks The Whole Portal
**Why:** Appending a function block with `cat >> /etc/init.d/nodogsplash` after a script that already ends with `}`, or injecting a call into `start_service()` with an in-place text edit, easily leaves an unbalanced brace. procd then fails with `/etc/rc.common: line N: syntax error: unexpected "}"`, `ndsctl status` shows nothing, and the portal silently stops re-installing its firewall rules — which reads like "captive portal broken after OpenClash change".
**Rule:** Before deploying any edit to a router init script, run `sh -n <file>` on the host copy, scp it over, then run `sh -n` again over SSH. Recover by truncating the file at `stop_service() {` and re-appending a clean, syntax-checked tail rather than trying to patch around the break.

### Pitfall: BusyBox Tool Shortages on the Router
**Why:** The router shell is BusyBox: `ps aux` is rejected (`ps: unrecognized option: a`), and `cat -A`, `od` are absent. Diagnostics that work on the Debian host silently fail over SSH.
**Rule:** On the router use `ps w`, `netstat -tlnp` (or `ss -tlnp`), `logread` and `brctl show` for inspection; keep `ps aux`, `od`, `cat -A` for the host side only.

### Pitfall: Browser Tab Goes `about:blank` After A LuCI Form Submit
**Why:** Submitting the LuCI login form can drop the scripted tab's JavaScript context; the next `js(...)` evaluates in `about:blank` and returns empty (`document.querySelectorAll('a').length` == 0), which reads like the page has no menu at all.
**Rule:** If `js("location.href")` reports `about:blank` or a menu scrape comes back empty, re-navigate with `new_tab('http://192.168.1.1/cgi-bin/luci/')` and re-check `page_info()` before concluding anything about the UI.

### Pitfall: nodogsplash Dies On The uci Interface Name
**Why:** `option gatewayinterface 'guest'` fails at `get_iface_mac ioctl(SIOCGIFHWADDR): No such device` because the guest interface groups a netdev the driver renamed to `phy0-ap0`; nodogsplash does raw ioctls, not uci lookups, and procd respawns it into the same failure. `ndsctl status` then reports `not running` with no other clue.
**Rule:** Put the real netdev in `gatewayinterface`, discovered via `ip -o -4 addr show | grep "<guest-ip>"`. Confirm `ndsctl status` shows both `Managed interface` and a concrete `Managed IP range` — `0.0.0.0/0` there means `gatewayiprange` is missing and the rules match every source.

### Pitfall: Do Not Judge The Splash Page From The Router
**Why:** `curl http://<guest-gw>:2050/` sourced from the router has the gateway address as its source, not a portal client, so nodogsplash answers `500`/`503 Internal Server Error` on a perfectly healthy portal. Reading that as "the splash page is broken" sends you chasing the webroot, perms and CSS instead of the real state.
**Rule:** Verify the portal with `ndsctl status`, `iptables -L FORWARD -n -v | grep nds` (should be `in <ap-netdev>` + `src <guest-subnet>` only) and the binauth script invoked directly. The splash page itself is proven by a real WiFi client, or by rendering the template locally.

### Pitfall: BusyBox `tr | dd` Leaks 'Broken pipe' Into CGI Output
**Why:** `tr -dc '...' < /dev/urandom | dd bs=1 count=8` — dd exits after 8 bytes and `tr` writes "write error: Broken pipe" to stderr, which lands inside the HTML the CGI emits.
**Rule:** Generate short random tokens with a bounded read instead: `head -c 128 /dev/urandom | base64 | tr -dc 'A-Z2-9' | cut -c1-8`. Never pipe unbounded `/dev/urandom` into `dd` on the router.

### Pitfall: CGI Location Redirect Without Status Header Shows Blank Screen
**Why:** In uhttpd on OpenWrt, sending `Location: /...` without an explicit `Status: 302 Found\r\n` causes uhttpd to return `HTTP/1.1 200 OK` with an empty body. Browsers receive status 200 with 0 bytes and render a completely blank white page instead of redirecting.
**Rule:** Every CGI redirect must explicitly include `printf 'Status: 302 Found\r\n'` (or 303) before the `Location:` header and the terminating `\r\n\r\n`.

### Pitfall: Nodogsplash `$error_msg` Leaves Raw Literal in Splash Template
**Why:** When no login error exists, nodogsplash leaves the `$error_msg` placeholder unreplaced in `splash.html`. If placed raw in HTML, visitors see literal `$error_msg` text on the login card.
**Rule:** In `splash.html`, inspect `$error_msg` using client-side JavaScript (`var err = "$error_msg"; if (err && err !== "$error_msg") ...`) or conditional rendering so the unreplaced token never renders on the screen.

### Pitfall: CGI Login Redirect To '/' Lands In LuCI
**Why:** A CGI that sets `Location: /` sends the browser to uhttpd's index, which is LuCI — the panel session looks lost and the user sees a router login page after authenticating.
**Rule:** Redirect back to the CGI's own path (`Location: /cgi-bin/<name>`), always accompanied by `Status: 302 Found\r\n`, and clear cookies with `Max-Age=0` for logout rather than relying on path scope.

### Pitfall: uci rename Can Flip A `config device` Into `config interface`
**Why:** Running `uci rename network.<section>=<name>` on a bridge device section rewrites the first line to `config interface '<name>'`, so the bridge definition silently disappears from `ip a` output (the interface then binds the bare eth0 instead).
**Rule:** After any `uci rename` touching `/etc/config/network`, re-read the file and check each section's `config <type>` line; repair with a direct `sed -i` on that line, then `ubus call network reload` and re-verify `ip -o -4 addr show` plus reachability from the admin host.

### Pitfall: `curl --interface usb0` Does Not Prove The WAN IP
**Why:** When the uplink is a USB modem (`usb0`, 192.168.42.x) the default route is `via 192.168.42.129 dev usb0`, so source-binding a curl to `usb0` just asks the carrier for its own address — it returns the modem's public IP (e.g. Telkomsel `182.5.138.54`) and says nothing about where Clash or the LAN clients exit. Reporting that as "router IP" then contradicts the real WAN IP the user knows, and the conversation turns into an argument about whose number is right.
**Rule:** Before quoting any public IP, name which path produced it: plain `curl` from the router = default route (TUN/proxy if Clash is intercepting), `--interface usb0` = raw modem egress, `--interface <wlan>` from a joined guest client = the guest path. To identify the uplink ISP itself, read `ip -4 route show | grep default` first — the device there is the answer, and it may be a USB modem rather than the ethernet WAN the user assumes.

### Pitfall: WAN Device Mismatch
**Why:** Hardware-dependent interface naming. This Amlogic B860H platform has eth0 as the physical WAN port, not eth1. Configuring non-existent device locks out access.
**Rule:** Always verify real interfaces with `cat /sys/class/net/` before WAN config changes.

### Pitfall: dnsmasq Rebinding Protection
**Why:** `rebind_protection='1'` in `/etc/config/dhcp` blocks DNS returns of private IPs (192.168.x.x) for public domains, breaking captive portal.
**Rule:** If captive portal domains don't resolve to router IP, set `rebind_protection='0'` in dhcp config and restart dnsmasq.

### Pitfall: DNS Config Not Taking Effect
**Why:** dnsmasq reads config from `/tmp/dnsmasq.cfg01411c.d/` on restart, not just `/etc/dnsmasq.d/`. Always copy modified configs after editing.
**Rule:** After `uci` or `echo` changes to dnsmasq, run `cp /etc/dnsmasq.d/*.conf /tmp/dnsmasq.cfg01411c.d/` then `/etc/init.d/dnsmasq restart`.

### Pitfall: WiFi Not Activating After uci Changes
**Why:** `wireless` service may need restart. Use `wifi up` after uci wireless changes.
**Rule:** After `uci commit wireless`, always run `wifi up` or `/etc/init.d/wireless restart` (if exists).

### Pitfall: speedtest-cli lacks multi-thread flag
**Why:** speedtest-cli v2.1.3 only accepts `--single` (single connection) — `--multi` is rejected as unrecognized. The default mode uses multiple connections; `--single` simulates a typical single-file transfer.
**Rule:** Do not pass `--multi` to `speedtest`. Run `speedtest --simple --bytes` without connection flags for multi-connection test; use `--single` only to measure single-connection throughput.

### Pitfall: Speedtest results vary by server and method
**Why:** Different speedtest servers (speedtest.net vs custom ISP endpoints) and test methods (single vs multi connection, download/upload order, server selection) produce materially different throughput numbers. A custom endpoint like `cbn.speedtestcustom.com` reported 45.9 Mbps download while speedtest.net default mode reported 5.11 Mbyte/s from the same host.
**Rule:** When comparing results, note the server and endpoint used. Do not treat one endpoint's number as the authoritative throughput of the link; run against multiple servers if consistency matters.

## Support Files

- `references/guest-network-isolation.md` - Splitting WiFi into its own bridge/zone ahead of a captive portal (full uci sequence, verification, rollback) and the voucher packages that run on this hardware
- `references/voucher-portal-nodogsplash.md` - nodogsplash voucher portal end to end: config, binauth contract, splash variables, non-obvious verification, daily ops
- `templates/voucher-auth.sh` - binauth hook template (code validation, single-use burn, optional speed caps)
- `templates/voucher-gen.sh` - voucher generator template (count, minutes, up/down kbit)
- `templates/voucher-panel.cgi` - LAN admin panel CGI (login, generate, list, delete, clear-used, logout)
- `references/firmware-sources.md` - Where to download OpenWrt images (official selector, Amlogic S9xxx community build, B860H filenames) and when NOT to reflash
- `references/dnsmasq-guide.md` - DNS redirect and captive portal recipes
- `references/captive-portal-guide.md` - Captive portal setup steps
- `references/speedtest-methods.md` - Speedtest endpoint and method comparison notes
- `references/openclash-guest-routing.md` - Proxying guest/voucher clients via OpenClash TUN: what to set, what NOT to insert, and how to prove the exit IP from a real client without touching the uplink

## Quick Start Checklist

When setting up OpenWrt for this user:
1. ✅ Verify real interfaces: `cat /sys/class/net/`
2. ✅ Isolate WiFi into `br-guest` before any portal work: `references/guest-network-isolation.md`
3. ✅ Configure DNS: dnsmasq.d + copy to tmp
4. ✅ Set WiFi AP: uci + `wifi down; wifi up`
5. ✅ Captive portal + vouchers: `opkg install nodogsplash` → `references/voucher-portal-nodogsplash.md`
6. ✅ Test SSH: LuCI → System → SSH Access if needed
7. ✅ Reset if stuck: 10s hold Reset button
