---
name: domain-availability-and-registration
description: Use when checking or getting a free .my.id/.id domain.
version: 1.0.0
author: USER
license: MIT
metadata:
  hermes:
    tags: [domain, whois, pandi, my.id, registrar]
    related_skills: [cf-manager-operations, vps-service-deployment]
---

# Domain availability & registration (.id family)

## When to Use

- User asks whether a domain is free (`cek domain`, `masih kosong nggak`).
- User wants a free or cheap `.my.id` / `.web.id` / `.biz.id` / `.id` domain.
- User wants N-letter name ideas checked against a registry at scale.

## Availability: registry whois only

`whois` against the registry is authoritative. RDAP is not.

```bash
whois neoq.my.id
```

Classify on exactly two strings:

- `The queried object does not exist: DOMAIN NOT FOUND` → **FREE**
- `Domain Name:` present → **TAKEN**
- anything else (rate limit, network, empty) → **RETRY**, never "taken"

Pitfall: `curl` against `https://rdap.pandi.id/domain/<name>` answers **404 for registered names too** once it starts throttling, so a bulk RDAP sweep reports almost everything as free — and it also 404s a genuinely free name, so the two are indistinguishable. Never build a candidate list on RDAP. Same trap for public "domain checker" JSON endpoints (`/api/domain/search`, `order.<registrar>/api/...`): they 404 or want auth and silently return nothing useful.

## Bulk checking

Parallelism above ~4 per batch degrades into connect failures that look like "taken". Use `-P 4` and a classifier script that retries unknowns:

```bash
cat > check.sh <<'EOF'
#!/bin/bash
n=$1
for i in 1 2 3; do
  o=$(timeout 12 whois "$n.my.id" 2>/dev/null)
  if echo "$o" | grep -qi "DOMAIN NOT FOUND"; then echo "$n FREE"; exit; fi
  if echo "$o" | grep -q "Domain Name:"; then echo "$n TAKEN"; exit; fi
  sleep 1
done
echo "$n RETRY"
EOF
chmod +x check.sh
cat c.txt | xargs -P 4 -I{} ./check.sh {} | sort
```

Budget: ~1–2 s per name, so ~100 names = 1–3 min. For more than ~60 names, background it with `notify_on_complete` and state the estimate up front instead of going silent. When the user says it is taking too long, switch path immediately — do not keep waiting on the same sweep.

Ready-made checker: `scripts/check-domain.sh neoq wisp vynt` or `scripts/check-domain.sh -f candidates.txt` (prints FREE / TAKEN / RETRY per name). Invoke it as `bash check-domain.sh …` or copy it into the scratch dir and `chmod +x` first — running it straight from the skill dir can fail with a permission error.

Pitfall: do not drive per-domain checks through `execute_code` loops calling `terminal()` — the 50-call cap kills the run halfway and leaves a half-built list.

## Name generation

Short 4-letter `.my.id` names are mostly registered; expect ~10–25% hit rate. Generate several hundred CVCC/CCVC pronounceables (e.g. `neoq`, `wisp`, `vynt`, `grym`) plus Indonesian-rooted words, then check in batches. Re-verify the shortlist individually with plain `whois` before presenting it — a name that came out of a degraded sweep must not be offered as free.

### Themed batches ("cari nama kimia", "nama fisika", "yang ada arti X")

When the user picks a theme, build the list from four vocabularies before checking — the obscure ones hit far more often than dictionary words:

- English/Indonesian field terms (`acid`, `asam`, `agar`, `urea`, `labu`, `kisi`, `cair`)
- element names and roots (`brom`, `klor`, `alum`, `iodo`, `zinc`, `neon`)
- compounds/groups and units (`diol`, `etil`, `heks`, `keto`, `heme`, `torr`, `mols`, `amps`)
- eponyms (scientists, particles, constants: `bohr`, `fermi`, `muon`, `kaon`, `fusi`)

Check 30–40 at a time with `-P 4`, then re-verify the keepers individually. Report grouped by vibe (paling keren / Indonesia / lab), list the ones that are already gone as a one-liner so the user stops asking for them, and end with your top 2–3 picks. Expect the user to answer "yang lain" — keep a second and third batch of theme vocabulary ready rather than re-checking the same names.

## Free / cheap registration channels

See `references/myid-free-channels.md` for the channel list, quota rules and coupon mechanics. Core facts that always hold:

- Free `.my.id` / `.biz.id` offers are **first year only**; renewal is paid (roughly Rp20–50k/yr depending on registrar), so say so in the same breath as "gratis".
- Free programs either require account signup on that registrar or run on a limited quota/period; the agent cannot complete registration alone — the user needs an account. Present picks and let them choose.
- Cheap fallbacks (Rp1.000–11.000 first year) are more reliable than hunting a free quota; a promo at Rp5.000 with Rp20.000 renewal beats a "free" program that never picks you.

### Verify every channel before quoting it

Open the registrar's own promo/domain page and confirm the program is still listed. Blog listicles and coupon round-ups keep advertising programs that were shut down, and free-domain programs are the first thing registrars retire. Present a channel only after you saw it live in this session, and say which ones you checked and found dead.

Also compare a coupon's stated period against today's date before quoting it. A code the user has seen in a group or an older post is usually expired; lead with "sudah lewat" plus the end date, then pivot to the cheapest live route in the same message instead of letting them discover it at checkout. When the only free route is a coupon-rotation program, offer once to watch its social posts on a schedule so the user does not have to refresh by hand.

### Short names and "premium"

4-letter and dictionary names are frequently classed as **premium** by Indonesian registrars, and the promo price silently disappears at checkout. Always caveat this and tell the user to confirm the total before paying. Also check minimum-length conditions: some promos require 5+ characters, which quietly excludes every 4-letter name.

## Reporting format (this user)

Answer in Indonesian, informal, no emoji spam. Structure it as:

1. Which names are free, grouped by vibe (techy / brandable / unik), in inline code.
2. The free channels as a short bullet list with links.
3. One caveat line: first year only + renewal price.
4. One closing question offering the next action (pick a name, or generate more variants rooted in a meaning).

Do not dump the whole candidate table — only names verified free.

If the domain is meant to host services behind Cloudflare (tunnels, ingress), also say so in the pick list: registration is only step one — the zone must be added to the Cloudflare account (or its NS pointed there) before CNAMEs/ingress work, and the free-plan record blocks documented in `cf-manager-operations` apply to the new zone too. Verify a fresh zone actually publishes records (one control CNAME + `dig @<zone-ns>`) before promising hostnames on it.

When the user asks for promo/price info ("kasih info promo", "jangan setengah-setengah"), give the full term sheet instead of a channel name. This user rejects half-answers and will call it out. Per channel, include: harga tahun pertama, periode promo, kode kupon (or "tanpa kode"), kuota/batas per akun, syarat nama (min. panjang, non-premium), and harga renewal. Group the output as **MASIH GRATIS** / **MASIH MURAH** / **sudah mati, jangan diandalkan**, and name the one or two routes you would actually take. Never invent a coupon or a period — quote only what the page said, and if a program's own page no longer lists it, report it as dead rather than repeating an old code.

### Coupon codes the user brings in

A code handed over from a group/channel (e.g. `w3Host-DOM11`) is unverified until the registrar behind it exists. Check the registrar's domain actually resolves (`whois` + a real HTTP fetch of its promo/order page); if the hostname does not resolve at all, say the code is unverifiable instead of punching it into a checkout and hoping. Give the safe test: apply it on the registrar's own panel, and never pay unless the first-year total actually drops to the promised number. Then pivot to the cheapest code you verified yourself in the same reply.
