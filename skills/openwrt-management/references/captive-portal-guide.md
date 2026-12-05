# Captive Portal Setup Guide

## WiFi Hotspot Without Password

```bash
# Enable WiFi radio
uci set wireless.radio0.disabled='0'

# Set encryption to none (no password)
uci set wireless.default_radio0.encryption='none'

# Commit and activate
uci commit wireless
wifi up
```

## Captive Portal DNS Configuration

```bash
# Add domain redirects to dnsmasq
echo 'address=/google.com/192.168.1.1' >> /etc/dnsmasq.d/captive.conf
echo 'address=/connectivitycheck.gstatic.com/192.168.1.1' >> /etc/dnsmasq.d/captive.conf

# Copy to runtime config and restart
cp /etc/dnsmasq.d/captive.conf /tmp/dnsmasq.cfg01411c.d/
/etc/init.d/dnsmasq restart
```

## Firewall Configuration for Captive Portal

```bash
# Block internet access for clients until "login"
uci set firewall.@zone[0].forward='REJECT'
uci commit firewall
/etc/init.d/firewall restart

# After "login" - allow internet
uci set firewall.@zone[0].forward='ACCEPT'
uci commit firewall
/etc/init.d/firewall restart
```

## LuCI SSH Recovery

```bash
# 1. Login to LuCI: http://192.168.1.1/cgi-bin/luci/
# 2. Password: (empty/blank)
# 3. Go to: System → Administration → SSH Access
# 4. Check: "Allow SSH login for root" + "Password Authentication"
# 5. Click: Save & Apply
```