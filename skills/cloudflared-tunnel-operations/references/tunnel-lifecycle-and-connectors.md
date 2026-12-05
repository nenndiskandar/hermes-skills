# Tunnel lifecycle & connector hygiene

## Connection counts mean redundancy, not capacity

`cloudflared` opens **4 connections by default**, one to each of 4 different Cloudflare edge POPs
(`sea10`, `sea11`, `pdx02`, `pdx03`, or `cgk01`/`sin02` from this host). Traffic load-balances across
them and a dead path is routed around instantly.

| conns | status | meaning |
|---|---|---|
| 4 | healthy | normal |
| 1–3 | degraded | some paths dropped (`timeout: no recent network activity` in journal = idle NAT/ISP drop); site still works, no redundancy until reconnect |
| 8 | healthy | **two connectors** on the same tunnel (two cloudflared processes) — cost is duplicate edge registrations, not bandwidth |

Everything healthy = 4 conns, 1 `client_id`. Check both:
`GET cf-manager /api/tunnels/accounts/1/tunnels` → per tunnel `status`, `len(connections)`,
`{c['client_id'] for c in connections}`.

## Duplicate connector (8 conns) — diagnose and kill the orphan

```bash
ssh <vm> 'sudo systemctl list-units --all | grep -i cloudflared; \
  ps -eo pid,ppid,etime,args | grep "[c]loudflared tunnel"'
```

A process whose **PPID is 1** and whose service is not listed by systemd is a leftover manual run
(inline `--token eyJ...`) from an earlier session. It registers to the same tunnel, so the tunnel
reports 8 connections. Kill the orphan PID, keep the systemd unit, then re-verify 4 conns / 1 client_id
and curl one live hostname.

## Deleting a tunnel

CF refuses with `1022 This tunnel has active connections. Please stop all cloudflared replicas`.
Order matters: `systemctl disable --now cloudflared` on the owning host (remove the unit file so a
reboot does not revive it) → then `DELETE /api/tunnels/accounts/1/tunnels/{id}` → confirm the count in
the tunnel list. Deleting the tunnel while the connector still runs leaves a 500 from cf-manager.

## New tunnel for a VM (order that works)

1. `POST /api/tunnels/accounts/1/tunnels {"name":"vm-<vm>"}` → returns `id` + `token`.
2. Write the ingress for the tunnel *before* starting the connector:
   `PUT /api/tunnels/accounts/1/tunnels/{id}/config {"ingress":[{hostname,service},…,{"service":"http_status:404"}]}`.
3. DNS: CNAME `<host>` → `{id}.cfargotunnel.com`, proxied (see cf-manager `references/blocked-subdomains.md`
   when the name will not publish).
4. On the VM: `/etc/cloudflared/<name>-token` (600, base64-decoded), unit
   `cloudflared-<name>.service` with `Type=notify`, `--protocol quic --retries 10 --grace-period 30s`,
   `run --token-file …`, `Restart=always`. Enable + start, then verify at the authoritative NS with
   `dig` and fetch with `curl --resolve <host>:443:<cf-ip> https://<host>/` — recursive resolvers cache
   the pre-creation NXDOMAIN for the zone SOA minimum (1800s) and will lie for half an hour.

## Two pitfalls that cost a round trip each

- **203/EXEC** right after installing the unit = wrong binary path. The system binary is
  `/usr/local/bin/cloudflared` here, not `/usr/bin/cloudflared`; check with `which cloudflared` and
  `systemctl cat` the unit that already works on a healthy VM before writing a new one.
- A fresh Instabox VM may have **no cloudflared at all** (`which` empty, unit fails instantly).
  Install first: `curl -fsSL -o /tmp/cfd https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 &&
  install -m755 /tmp/cfd /usr/local/bin/cloudflared`, then start the unit.

## One tunnel per machine

Each VM keeps its own named tunnel (`vm-<name>`) so a dead machine or a bad ingress cannot take the
others down. When a VM is re-homed, delete the old tunnel instead of leaving an idle one — an empty
catch-all-only tunnel still shows as a connector and makes "berapa tunnel kita?" answers confusing.
