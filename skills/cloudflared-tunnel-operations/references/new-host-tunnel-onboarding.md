# Onboarding a new host: tunnel + hostname + identity page

Order: tunnel → ingress → connector → DNS → page → verify. Doing DNS first makes a hostname that
resolves to nothing while you debug the connector.

## 1. Create the tunnel

```python
POST cf-manager http://127.0.0.1:3010/api/tunnels/accounts/1/tunnels  {"name": "vm-<slug>"}
# → data.id (uuid), data.token (240-char JWT)
```

Name it after the machine, one tunnel per machine — shared tunnels make a single dead host look like a
zone-wide outage and make connector hygiene impossible to reason about.

## 2. Ingress config (order matters)

```python
GET  .../accounts/1/tunnels/{id}/config      # data is the ingress list (or data.config.ingress)
PUT  .../accounts/1/tunnels/{id}/config      {"ingress": [...]}
```

Insert hostname rules **before** the `{"service": "http_status:404"}` catch-all. A rule appended after
the catch-all is stored but dead — requests hit the 404 first.

## 3. Connector on the host

Check the binary path before writing the unit — VMs ship it at `/usr/local/bin/cloudflared`, so a unit
hardcoding `/usr/bin/cloudflared` fails immediately with `status=203/EXEC` (systemd: exec target
missing), which reads like a token/config problem but is not.

```bash
which cloudflared   # empty → install:
curl -fsSL -o /tmp/cfd https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 \
  && sudo mv /tmp/cfd /usr/local/bin/cloudflared && sudo chmod +x /usr/local/bin/cloudflared
```

Token transport: the JWT is ~240 chars and the tool output renders it truncated (`eyJhIj...0ifQ==`),
which looks like the API returned a broken token. It did not — write it to a file and move it as base64,
never inline in a shell command:

```bash
# local: base64 -w0 of the token → /tmp/tok.b64 ; scp to host
base64 -d /tmp/tok.b64 | sudo tee /etc/cloudflared/<slug>-token >/dev/null && sudo chmod 600 /etc/cloudflared/<slug>-token
```

Unit shape that works: `cloudflared-<slug>.service`, `Type=notify`,
`ExecStart=/usr/local/bin/cloudflared tunnel --protocol quic --retries 10 --grace-period 30s run --token-file /etc/cloudflared/<slug>-token`,
`Restart=always`, `RestartSec=5`. Then `daemon-reload; enable --now`, verify `systemctl is-active`
**and** the tunnel shows 4 conns / 1 client_id within ~15s.

Multiple tunnels on one host is fine and expected (each unit keeps its own token file) — do not overwrite
an existing token when adding a second one.

## 4. DNS

```python
POST https://api.cloudflare.com/client/v4/zones/{zone_id}/dns_records
{"type": "CNAME", "name": "<fqdn>", "content": "<tunnel-id>.cfargotunnel.com", "proxied": True, "ttl": 1}
```

Verify against the zone's own nameservers (`dig +short <fqdn> @NS-AJAY`), never a public
resolver — a public resolver returns cached NXDOMAIN for up to the SOA TTL and makes a good record look
broken.

Apex caveat: in some zones an apex CNAME (and even an apex A) is accepted by the API and then never
served — authoritative answers NXDOMAIN forever while every subdomain works. Do not burn time on
retries or record-type changes; move the hostname to a subdomain and say so.

Name choice: use `ping.<domain>` for the identity page. `info` and `bansos` are blocked in several
zones (see the vm-credentials skill for the per-zone table).

## 5. Identity page + verification

Deploy the `vm-info` page (port 17080) with the deploy script from the `vm-credentials` skill, then:

```bash
curl -s --resolve <fqdn>:443:<ip> https://<fqdn>/ | grep -o '<h1>[^<]*</h1>'
```

`--resolve` hits the resolved edge IP directly and skips resolver caching, so a pass here means the
whole chain (DNS → tunnel → ingress → service) is live.
