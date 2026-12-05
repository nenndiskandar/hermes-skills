# Domain ↔ VM mapping and DNS verification

## Assignment rule

- "Tiap VM punya domain masing-masing beda domain" means **one whole domain per VM/host**: apex + subdomains all resolve to that VM's tunnel. It does NOT mean `vm.<shared-domain>` subdomains. If `om.<d>` goes to tunnel A but the apex of `<d>` goes to tunnel B, the split is wrong.
- Do not invent or add apex (root domain) records. **Apex stays empty until the user explicitly orders it** — they often want subdomains only. Every apex CNAME added speculatively is rework.
- Never delete or repoint an apex record the user already had (e.g. an `A` record serving a live site). List it explicitly and ask.
- Before any rename/migration, write down the current hostname → tunnel → service table so the after-state can be diffed.

## Enumerating "domain ini dipakai tunnel mana"

1. Zones: `GET /zones?per_page=50` → name, status, name_servers.
2. Records: `GET /zones/{zone_id}/dns_records?per_page=200` → type, name, content, proxied.
3. Tunnels: `GET /accounts/{acc}/cfd_tunnel?name=&is_deleted=false` → id, status, connections.
4. Ingress: cf-manager `GET /api/tunnels/accounts/1/tunnels/{id}/config` → hostname → service.

Cross-check all four. A hostname can exist in DNS but be missing from ingress (edge returns 404), or exist in ingress with no DNS record (dead config). Answering from only one source produces wrong answers.

## Pitfall: API 200 ≠ published DNS

A record can be created successfully (200, visible in the API list) yet never appear on the zone's authoritative nameserver. Verify against the zone's own NS, not the API:

```
dig +noall +comments +answer <name> @<zone-ns>
```

- `status: NXDOMAIN` → the name is not served at all.
- `status: NOERROR` with `ANSWER: 0` → name exists but no data (typical for apex CNAME that is not being flattened).

Isolate name-specific vs zone-wide: create a throwaway label (`zzz.<zone>`) on the same tunnel and re-query after ~15s. If the throwaway publishes, the failing label is suppressed on Cloudflare's side, not a config error.

- Do NOT loop delete/recreate on the same name — it stays suppressed.
- `PATCH {proxied:false}` then `true` does not force publication.
- Use a different label for that hostname instead of fighting it.

Observed: social-aid / brand-scam-flavoured labels (e.g. `bansos.`) failed to publish while siblings on the identical tunnel target resolved; apex CNAME in a freshly-cleaned zone also failed while the same apex pattern worked in another zone.

## Ingress edit shape

```
GET  /api/tunnels/accounts/1/tunnels/{id}/config   -> list
PUT  {"ingress": [...]}                            -> version increments
```

The catch-all entry (`{"service":"http_status:404"}`) must remain last. Insert hostname entries before it.

## Verify after every change

```
sleep 20-45; curl -s -o /dev/null -w '%{http_code}' --max-time 15 https://<host>/
```

- `000` → not resolving / edge refused (DNS not published yet).
- `502` → origin unreachable **or ingress points at the wrong port**. Compare the ingress `service` against `curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:<port>/`. A hostname rename migration can leave an entry pointing at the old default port (e.g. `localhost:80` instead of `:20128`).
- `200/302/307/404` → edge and origin are talking; 404 means ingress has no matching hostname.

Batch this check in one shell loop, not one call per host.
