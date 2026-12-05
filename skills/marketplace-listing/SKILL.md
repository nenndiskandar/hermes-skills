---
name: marketplace-listing
description: "Use when building marketplace or listing pages."
allowed-tools: Read Write Edit Glob Grep
---
# marketplace-listing

> Marketplace / campaign discovery UIs that proxy a paginated upstream API (e.g. TernakKlip `api.ternakklip.com`). Pairs with antislop core + antislop-ui + antislop-layoutmobile when the work is visual.

## When to use

- Page listing campaigns/products/jobs from an upstream paginated API as cards with search, chips, sort, pagination.
- Adding or refactoring a `GET /api/*-campaigns` proxy plus its frontend, whether upstream is a JSON API or SSR HTML with no API.

## Procedure

### 1. Probe upstream live before coding

- First classify upstream kind: JSON API (fetch returns JSON with `data`/`meta`) vs SSR HTML (fetch returns Next.js HTML with campaign cards, no `__NEXT_DATA__`, data inside `self.__next_f` flight payload). Check `robots.txt` for `Disallow: /api` and try `/sitemap.xml` to confirm crawlable listing routes.
- JSON API: hit upstream directly with `http.client` / `curl` and try each candidate param separately: `search=`, `q=`, `title=`, `platform=`, `sort=`, `category=`.
- Record which params actually change `meta.total_data` / `data` length. Only forward params that move the server. In `api.ternakklip.com` only `search` and `category` work; `q`, `title`, `platform`, `sort` are ignored.
- SSR HTML: try `?search=` once and compare slug sets. If identical, search is server-ignored and must be client-side. Confirm detail pages carry escaped JSON (`briefDetail`, `materi`, `cpmTiktok`, `minViews`) plus `og:title`/`og:image` fallback.
- See `references/upstream-probing.md` for both probe tables.

### 2. Implement server proxy with correct forwarding

- Parse `page`, `limit` (clamp 1-100), `search` (trim, slice 0-80, encode), `category` (trim, slice 0-20).
- Build `upstreamPath = /api/v1/public/campaigns?limit=${limit}&page=${page}` and append `&search=` / `&category=` only when present.
- Forward with `https.request` to the upstream hostname, parse JSON, and return normalized `{status:'success', data, meta:{page, limit, total: meta.total_data, total_pages}}`.
- Verify with `curl -s http://localhost:3000/api/xxx?page=1&limit=6`, `?search=Labore`, `?search=DBS`, and page 5 edge. Search must shrink total. Node `--check` the server file.

### 2b. Implement SSR HTML scrape proxy when no API exists

- Fetch listing HTML server-side with browser UA, extract `<a href="/campaigns/[slug]">` blocks, dedup by slug keeping the longest block (desktop+mobile double render duplicates every card).
- Strip tags to `brand | type | title | RpCPM | category | participants | Budget Tersisa %`, then dedup consecutive tokens before indexing fields — the same card renders twice in one anchor and naive indexing reads brand as title.
- Decode covers from Next.js `srcSet` via the `url=` param (`urllib.parse.unquote`), not the `/_next/image` wrapper; avatars are the `.../avatars/...` URL in the same card.
- Read platforms from inline `aria-label="TikTok|Instagram|YouTube|Threads"` counts, budget from `Budget Tersisa | NN`, exclusivity from the `Exclusive` token.
- Fetch each detail page once and unescape the flight payload (`\\"` to `"`) before regex: `briefDetail.materi[] {url,title}`, `hashtags[]`, `durasiMin/Max`, `cpmTiktok/cpmInstagram/cpmYoutube`, `minViews/maxViews`, plus `og:description` and `og:image` as description/thumbnail fallback.
- Treat the brief subpage as login-gated until proven otherwise — verify stripped text length first; empty shell means skip it and use detail JSON only.
- Normalize the scraped record to the existing JSON-API card schema server-side (`public_id/title/client_name/thumbnail_url/current_prize/total_participants/platform/source_links`) so one renderer, one filter/sort, and one detail modal serve both sources; the only client branch is the source id prefix (`tk_` vs `kt_`).
- Cache listing HTML + parsed JSON on disk with short TTL (listing 10 min, detail 60 min) and serve from cache on proxy hit — SSR pages are 500-800KB each and refetching per card stalls the grid.

### 3. Split search vs filter on the client

- **Server search:** `input#search` drives the fetch URL `?search=`. Debounce 400-500ms, Enter triggers immediate, Esc clears, clear button toggles. Changing search resets to page 1 and replaces data (`TERNK_DATA = j.data`), never `concat`. Show `Live ${total}` and `total_pages` from meta, not local length.
- **Local filters:** chips (All/Accumulation/Single/UMKM/Special/Bookmarked), sort (newest/prize/participants/title), and bookmarks filter the already-loaded page instantly with no fetch. Sort applies after chip filter. Chips toggle `active` class; bookmark persists to `localStorage`.

### 4. Build hierarchy, not identical cards

- Card holds only the decision fields: title + client/brand, prize number, participant count, one type badge (Akumulasi emerald vs Single sky). Everything else (per-provider reward chips, UMKM/Special badges, per-view estimates, avatars, dates, double Hadiah/Peserta boxes) moves to the detail modal — a card carrying them all reads cluttered and the next turn is a removal request.
- Featured state for max prize in current view: accent border + `accent-bg-subtle` + `Top Hadiah` badge.
- Keep card count honest: stats derive from filtered visible set; server total vs visible count shown separately.

### 5. Layout that reflows

- Main 1-2-3 col grid collapsing to single col, plus a persisted Grid/List toggle (`localStorage tk_view`). List = 200-240px thumb + flex content; never fixed px that leaks.
- Sidebar sticky only at xl: `xl:sticky xl:top-4 xl:self-start xl:max-h-[calc(100vh-1rem)] xl:overflow-y-auto`; stacks naturally below xl.
- Verify no horizontal leak at 360, 768, 1024, 1280 (R-03, R-35).

### 6. States, a11y, delivery

- Loading: shimmer skeletons with `tk-skeleton` gradient. Empty: card-panel with CTA to clear filters/search. Error: rose border with retry button. All three required (R-27).
- Focus-visible outline, modal Esc + click-outside, min 36-44px tap targets, pagination with first/prev/next/last + ellipsis.
- Ban `—` (replace with `-`), ban generic CTAs (`Get Started`), ban buzzwords, verify `node --check server.js` and `grep -c "—"` is 0 before restart. Restart service and `curl -s http://localhost:3000/ternaklip.html` should be 200 and correct size.

## Pitfalls

- Probe the upstream param name live before writing the proxy — `q` and `title` silently return 174 rows unchanged while `search` returns 2, so forwarding the wrong name makes search appear broken with no error.
- Replace page data on search, do not concat — concatenating `TERNK_DATA.concat(j.data)` doubles the grid and stats on page 2 and breaks last-page counts.
- Keep server total and visible count separate — computing `total_pages` from `data.length` hides the real 174 and collapses pagination.
- Limit search string to 80 chars and trim before encoding — an untrimmed long query can exceed upstream limits and 500 the proxy.
- Persist view and bookmarks in localStorage under stable keys (`tk_view`, `tk_bookmarks`) — regenerating keys per session loses user state on refresh.
- Keep the card to one type badge — even paid per-provider chips (3 at once), UMKM/Special badges, and per-view estimates clutter the tile; move them to the detail modal and render provider chips there only when paid.
- Dedup consecutive text tokens after tag-stripping SSR cards — desktop+mobile markup duplicates every token in one anchor, so title/brand/budget parsing shifts by one without it.
- Unescape Next.js flight payload before JSON regex — detail data arrives as `\\"key\\":` and direct `"key":` patterns match zero until `\\"` becomes `"`.
- Decode Next.js covers from the `url=` query param — using the `/_next/image?...` wrapper as thumbnail breaks on resize and leaks CDN signer params.
- Never forward a search param the upstream ignores — fetching `?search=` on an SSR listing that returns the same slugs wastes a full page fetch; do client-side filtering instead and note it in the probe table.

## Verification checklist

- [ ] `curl` with `?search=Labore` returns total 2 and 2 items, `?search=DBS` returns 2, no-search returns 174
- [ ] Page 5 with limit 36 returns 30 items, not 0
- [ ] Search debounce resets to page 1, replaces data, updates Live badge and pagination
- [ ] Chips and sort filter instantly without fetch; bookmark toggle updates chip count
- [ ] Grid and List both reflow with no horizontal scroll at narrow width
- [ ] Skeleton, empty, and error states all reachable
- [ ] `node --check server.js` passes, no em dash, no generic CTA

## References

- `references/upstream-probing.md` — live probe table for `api.ternakklip.com` and copy-paste `https.request` proxy snippet.
