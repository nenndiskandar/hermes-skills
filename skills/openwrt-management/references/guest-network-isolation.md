# Guest Network Isolation (WiFi in its own bridge)

Purpose: give WiFi its own broadcast domain so captive-portal / voucher work can never
cut the wired LAN path (the SSH session, the STB, the uplink). Do this BEFORE installing
any portal package.

## Why it is required

A `wifi-iface` carrying `option network 'lan'` joins the radio into `br-lan`. While WiFi and
wired clients share one bridge they are one L2 segment, and firewall zones cannot split
traffic inside a bridge — so a portal on the WiFi clients would gate the wired clients too,
including the SSH connection used to configure the router.

## Procedure (verified on OpenWrt 24.10 / Amlogic B860H / rtl8189fs)

1. Back up configs first:
   ```
   mkdir -p /root/cfg-backup
   for f in network wireless firewall dhcp; do cp /etc/config/$f /root/cfg-backup/$f.$(date +%s); done
   ```

2. Create the guest bridge device and interface:
   ```
   uci add network device
   uci set network.@device[-1].name='br-guest'
   uci set network.@device[-1].type='bridge'
   uci add_list network.@device[-1].ports='wlan0'
   uci set network.@device[-1].ipv6='0'

   uci add network interface
   uci set network.@interface[-1].device='br-guest'
   uci set network.@interface[-1].proto='static'
   uci set network.@interface[-1].ipaddr='192.168.10.1'
   uci set network.@interface[-1].netmask='255.255.255.0'
   uci rename network.@interface[-1]='guest'
   uci commit network
   ```
   Name the section with `uci rename` AFTER the options are set. Assigning the name in the
   same batch (`uci set network.@interface[-1]=guest`) fails with
   `uci: Parse error (unknown) at line 1` and leaves an unnamed section behind.

3. DHCP pool for the guest subnet:
   ```
   uci set dhcp.guest=dhcp
   uci set dhcp.guest.interface='guest'
   uci set dhcp.guest.start='100'
   uci set dhcp.guest.limit='150'
   uci set dhcp.guest.leasetime='12h'
   uci set dhcp.guest.dhcpv4='server'
   uci commit dhcp
   ```

4. Firewall zone plus forwarding:
   ```
   uci add firewall zone
   uci set firewall.@zone[-1].name='guest'
   uci set firewall.@zone[-1].input='ACCEPT'
   uci set firewall.@zone[-1].output='ACCEPT'
   uci set firewall.@zone[-1].forward='ACCEPT'   # flip to REJECT only once the portal is live
   uci add_list firewall.@zone[-1].network='guest'
   uci add firewall forwarding
   uci set firewall.@forwarding[-1].src='guest'
   uci set firewall.@forwarding[-1].dest='wan'
   uci commit firewall
   ```

5. Move the radio into the guest network and enable it:
   ```
   uci set wireless.radio0.disabled='0'
   uci set wireless.default_radio0.network='guest'
   uci set wireless.default_radio0.disabled='0'
   uci commit wireless
   ```

6. Apply and verify:
   ```
   /etc/init.d/network reload
   wifi down; wifi up          # prefer this over 'wifi reload' on firmware with CRLF wifi scripts
   brctl show                  # br-lan: eth0 only | br-guest: phy0-ap0
   ip a show br-guest          # expect 192.168.10.1/24
   iwinfo                      # SSID up on the expected channel
   ```

## Expected end state

```
br-lan    192.168.1.1/24   eth0       wired: server, STB, uplink
br-guest  192.168.10.1/24  phy0-ap0   WiFi: portal / voucher candidates
```

## Rollback

Restore the `/root/cfg-backup/*` copies, then `/etc/init.d/network reload`, `wifi down; wifi up`,
`/etc/init.d/firewall restart`, `/etc/init.d/dnsmasq restart`. Verify wired reachability of the
router before touching anything else.

## Voucher/portal packages that run on this class of router

- `opennds` — captive portal with FAS (Forward Authentication Service); needs OpenWrt 22.03+
  with nftables/FW4 for the modern workflow. Install: `opkg update && opkg install opennds`.
- `pirania` (libremesh) — voucher DB plus CLI (`voucher add|activate|deactivate|list_active`),
  uhttpd redirect helper on port 59080, also runs in read-for-access mode without vouchers.
- Firmware images that ship daloRADIUS + CoovaChilli preinstalled exist for B860H-class STBs,
  but they pin an older OpenWrt branch — prefer adding `opennds` to the current firmware over
  reflashing, and only reflash when the user explicitly asks for a prebuilt image.
