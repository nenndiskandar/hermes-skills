# dnsmasq Configuration Guide

## Domain Redirect to Router (Captive Portal)

Add these lines to `/etc/dnsmasq.d/captive.conf`:

```
address=/google.com/192.168.1.1
address=/apple.com/192.168.1.1
address=/microsoft.com/192.168.1.1
address=/facebook.com/192.168.1.1
address=/amazon.com/192.168.1.1
address=/netflix.com/192.168.1.1
address=/youtube.com/192.168.1.1
address=/twitter.com/192.168.1.1
address=/reddit.com/192.168.1.1
address=/github.com/192.168.1.1
address=/stackoverflow.com/192.168.1.1
address=/medium.com/192.168.1.1
```

After editing, copy to the runtime config directory:

```bash
cp /etc/dnsmasq.d/captive.conf /tmp/dnsmasq.cfg01411c.d/
/etc/init.d/dnsmasq restart
```

## Disabling Rebinding Protection

If domain redirects don't work, disable in `/etc/config/dhcp`:

```bash
uci set dhcp.@dnsmasq[0].rebind_protection='0'
uci commit dhcp
/etc/init.d/dnsmasq restart
```

## Popular Domain Detection

For captive portal detection, also add:

```
address=/connectivitycheck.gstatic.com/192.168.1.1
address=/captive.apple.com/192.168.1.1
address=/msftconnecttest.com/192.168.1.1
address=/1.1.1.1/192.168.1.1
```

## Notes

- Always use `/tmp/dnsmasq.cfg01411c.d/` for active config
- Original `/etc/dnsmasq.d/` is the source of truth
- Restart dnsmasq after any change