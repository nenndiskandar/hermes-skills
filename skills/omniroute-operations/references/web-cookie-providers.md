# Web Cookie Providers (9router / OmniRoute)

## What the dashboard category actually means

The dashboard's **Web Cookie Providers** grid is a *UI category label*, not a guarantee that every card has a working cookie implementation. Many cards are catalog entries with no in-repo transport. Answer "which are free / which models do I get" from the code, not the card list.

## Ground truth: the registry, not the page

Cookie support is declared per provider in the registry entries:

```
/root/9router-mibp-version/open-sse/providers/registry/*.js
```

Find the ones with a real implementation:

```bash
cd /root/9router-mibp-version/open-sse/providers/registry
grep -l 'category: "webCookie"' *.js | sort
grep -h 'category:' *.js | sed 's/.*category: *"\([^"]*\)".*/\1/' | sort | uniq -c | sort -rn
```

Each entry carries the fields that answer the user's question directly:
`authType: "cookie"`, `authHint` (which cookie to paste), `transport.baseUrl` (the upstream web endpoint), and `models: [{id, name}]`.

**Pitfall — grep before you claim.** The registry builds its catalog via `byCategory(...)` in
`src/shared/constants/providers.js`, so a provider can appear in the dashboard while the word
`webCookie` exists nowhere else. Conversely `WEB_COOKIE_PROVIDERS` is rendered from a **commented-out
JSX block** in `src/app/(dashboard)/dashboard/providers/page.js` — the visible list comes from a
newer/different page build. Never infer free-tier status from the rendered list alone.

**Pitfall — don't grep the whole repo for a provider id.** `grep -rn kimi-web . --exclude-dir=node_modules`
on this tree walks `.next/` and multi-MB bundles and times out. Scope every grep to
`src/`, `open-sse/`, or the registry dir explicitly, and pass `--include="*.js"`.

## Answering "is this free, and what models do I get"

Three distinct buckets; say which bucket a provider is in rather than a flat yes/no:

1. **Cookie is the auth, upstream is free** — real value, register an account and paste the cookie.
2. **Cookie is the auth, upstream needs a paid plan** — the cookie only piggybacks an existing
   subscription; models open up only if that account pays. The registry `display.name` often says it:
   `(Subscription)`, `(Pro/Max)`. Treat the suffix as the flag.
3. **Catalog-only** — card exists, no `category: "webCookie"` entry, no cookie transport. Not usable.

Quote the `models:` array from the registry entry when the user asks "dapet model apa" — that list is
the actual routable set, and it differs per provider (e.g. a web provider may expose a passthrough
model id plus fixed aliases).

## Connecting one

No OAuth flow. A cookie provider connection is a normal provider connection with `auth_type` = cookie
and the pasted cookie in `api_key` (or `provider_specific_data`):

- Live state lives in `PATH-TO-OMNIROUTE-SQLITE` → table `provider_connections`
  (`provider`, `auth_type`, `api_key`, `provider_specific_data`, `is_active`).
- Read what's already connected before adding: `SELECT provider, name, auth_type FROM provider_connections ORDER BY provider;`
- There is **no** `cookie_providers` table — do not look for one.
- `GET /api/providers` on both `:20127` and `:20128` returns `AUTH_001 / Authentication required`
  without a session; query the sqlite DB directly instead of fighting the auth wall.
- Use `scripts/add-provider-key.py` for the write path rather than hand-rolled SQL.

## Reporting style

Group by the three buckets above, one line per provider, name the models from the registry `models:`
array. Don't paste the dashboard card dump back at the user — they already have it.
