# DNS redirect with dnsmasq (address=)

Redirect specific domains to custom IP addresses using the `address=` directive in dnsmasq configuration.

## Procedure

1. **Create the config file** in `/etc/dnsmasq.d/` (directory must exist)
   ```bash
   mkdir -p /etc/dnsmasq.d
   echo "address=/USER.net/192.168.1.132" > /etc/dnsmasq.d/USER.conf
   ```

2. **Restart dnsmasq** to apply the change
   ```bash
   /etc/init.d/dnsmasq restart
   ```

3. **Verify** the redirect works
   ```bash
   nslookup USER.net 192.168.1.132
   ping -c 1 USER.net
   ```

## Pitfall

**The `/etc/dnsmasq.d/` directory must exist before writing config files.** If the directory is missing, `dnsmasq` will ignore any `address=` lines in the current config. Always create it first with `mkdir -p /etc/dnsmasq.d`.

## Domain-specific notes

- `address=/domain/IP` redirects **all** subdomains (e.g., `example.com`, `example.com.www`, `example.com:8080`)
- For port-specific redirects: `address=/example.com:8080/192.168.1.100`
- The redirect takes effect immediately after `dnsmasq restart`; no router reload required
- If you need to remove the redirect, delete the file in `/etc/dnsmasq.d/` and restart dnsmasq.
