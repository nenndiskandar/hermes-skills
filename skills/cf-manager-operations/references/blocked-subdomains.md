# Subdomain names Cloudflare silently refuses to publish

Some hostnames can be suppressed at the zone level: the API returns `200 success`, the record shows in
`GET /zones/{zone}/dns_records`, and the name still returns **NXDOMAIN** from the zone's own
authoritative nameserver. It is rare and per-zone — do not assume it. `bansos` and `freepi` CNAMEs
publish normally in `DOMAIN-NENDI-WEB-ID`, `DOMAIN-NENDI-MY-ID` and `DOMAIN-ISKAN-MY-ID`; if a fresh protest returns `000`,
check the authoritative NS before concluding anything. The block can also appear later: `bansos.DOMAIN-ZEON-MY-ID`
and `freepi.DOMAIN-ZEON-MY-ID` published when created, then stopped resolving after recreation (delete + recreate
did not restore them) — so "it worked before" does not rule out a name block.
Symptom set when the block is real:

- Fails as `CNAME`, and equally as a plain proxied `A` record.
- Delete + recreate does not help; toggling `proxied` off/on does not help.
- Other names in the same zone with identical params publish within ~15s.
- Same name publishes fine in *some* zones (`info.DOMAIN-ISKAN-MY-ID`, `info.DOMAIN-NENDI-MY-ID` work) — so the
  block is per-zone on the account, not global to the name.

## Diagnose in three commands

```bash
dig +noall +comments +answer <name> @<zone-ns>     # NXDOMAIN = never served
```

Then create a throwaway control name in the same zone with the same target (`zzz-<rand>`) and dig it.
Control publishes but target does not => name block, stop debugging DNS credentials, tunnels, or ingress.

## Whole zone refuses new records (control name also NXDOMAIN) — rare, do not assume

A stricter failure: the zone serves its **old** records fine (`vm.`, `ping.`, apex still answer), but every
**newly created** record — including the random control name — stays NXDOMAIN at both authoritative NS for
minutes, while the API lists it with `proxied=true` and a fresh `modified_on`. This is rare; confirm it,
do not assume it from one failed hostname. A suspected case (`DOMAIN-ZEON-MY-ID`) turned out on re-test to be
the **tunnel-specific** variant below: plain CNAMEs and control names pointing at another tunnel published
normally in the same zone.

Rule: run the control-name test **before** debugging further. If the control also fails, stop — this is not an
naming block, not a token problem, not an ingress problem, and more retries do not help. A tunnel is
zone-agnostic, so serve the host from a zone that does publish: create the CNAME in the working zone pointing
at the same `{tunnel-id}.cfargotunnel.com`, and add the new hostname to that tunnel's ingress. Note the
substitution for the user; that is a naming change, see Fallback.

A third variant mimics the zone-level block but is **tunnel-specific**: same zone, random control names pointing
at tunnel A publish while control names (and the requested name) pointing at tunnel B stay NXDOMAIN, and a
non-proxied CNAME to tunnel B publishes normally. When only the target tunnel fails the control test, stop
deleting/recreating records — create a fresh tunnel for that VM and point the CNAMEs at the new ID.
When the fresh tunnel IS the fix, also migrate the tunnel's existing hostnames to it (ingress + CNAME per
hostname), retire the old connector (`systemctl disable --now <old-unit>`), then delete the old tunnel
(`DELETE /accounts/{acc}/cfd_tunnel/{old}/connections` first, then the tunnel itself). Doing the delete in
the wrong order leaves every hostname 530 with no way back but a new tunnel.

## Resolver negative cache does lie for 30 minutes

The zone SOA minimum is `1800`. A name you curl'ed *before* creating the record is cached as
NXDOMAIN at `1.1.1.1` for up to half an hour even after the record goes live. Always verify at the
authoritative NS (`@NS-AJAY` / `@NS-AMBER`), never at `1.1.1.1`, or you
will re-create healthy records chasing a phantom bug.

## Bypass first: wildcard DNS keeps the requested name

The block applies to the individual record name; a **wildcard is not blocked**. Add `*.{zone}` CNAME →
the same `{tunnel-id}.cfargotunnel.com` (proxied) and the blocked name resolves through the wildcard,
while tunnel ingress still matches the exact hostname (`info.{zone}` entry stays as-is). Caveat: this
account's wildcard workaround was removed by user decision after it made every stray subdomain of the
zone resolve to the tunnel catch-all (404) — offer it, but expect `ping.<name>`-style explicit records
to be the accepted default instead.
State the side effect when you do it: unknown subdomains of that zone now resolve and hit the tunnel
catch-all (404) instead of NXDOMAIN.

## Apex-only block

Apex names can be suppressed the same way while every subdomain publishes: a zone apex returned
NXDOMAIN at the authoritative NS as a proxied CNAME *and* as a proxied A, while subdomains on the
same tunnel served normally, and another zone's apex published fine from identical API
calls. Wildcards do not cover the apex, so there is no bypass — serve the VM on subdomain names and
tell the user the apex will not publish instead of retrying delete+recreate.

## Fallback

Only when neither the exact name nor a wildcard works: pick a synonym that publishes (`who.`, `node.`, `vm.`, `me.`)
or a suffixed variant (`-a`, `-nd`), and **ask the user before using it** — never swap the requested hostname
on your own initiative. A suffix is still a rename: the user asked for `bansos.<domain>` and will read
`bansos-nd.<domain>` as a mistake unless you say why. Keep the blocked name documented here so the next
session does not re-test it.
