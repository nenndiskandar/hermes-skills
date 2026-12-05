---
name: cache-first-views
description: "Use when views render quota-limited upstream APIs."
version: 1.1.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [cache, proxy, dashboard, rate-limit, frontend]
    related_skills: [blocked-page-recovery, systematic-debugging]
---

# Cache-First Views

Serve quota-window upstream data from a stored copy; hit upstream only on explicit Refresh.

## When to use

- The upstream API limits checks per key per window and answers over-limit inside an HTTP 200 body, so status codes alone miss it.
- A dashboard tab opens often but fresh data is only needed on demand.
- Secrets must stay server-side while the browser renders the result.
- Upstream uses per-request derived headers (hash/nonce/uid) or OTP re-auth — recomputation and session split are required.

## Procedure

1. Proxy upstream through your own server so keys, cookies, and tokens never reach the browser; keep the fetch timeout short and abortable. When an SPA API 401s despite valid cookies, replay the exact browser header set from a DevTools fetch export — cookies alone are often not enough (recipe: references/spa-header-replay.md). When headers are derived per-request (hash/nonce/uid), recompute them server-side on every fetch instead of replaying a static block (recipe: references/bima-tri.md). For Telkomsel MyTelkomsel use native CIAM OTP + TDW with no binary bridge (recipe: references/telkomsel-ciam.md).
2. Persist each successful upstream body: one file per key (`data/sidompul/<id>.json` holding `fetchedAt`, key, and body) for multi-key upstreams like XL/Axis, or `data/telkomsel/cache.json` / `data/tri/cache.json` holding `fetchedAt` plus each merged sub-response and its status for single-account upstreams; gitignore `data/` and chmod 600 any `auth.json`/`session.json`. For OTP-based providers (Tri, Telkomsel), split persisted state into `data/<provider>/session.json` (authToken/accessAuth, deviceId/xDevice, cookies, extra), `data/<provider>/otp_pending.json` (transId + msisdn to prevent duplicate sends), and `data/<provider>/auth.json` compat — never store OTP or tokens in browser storage; keep the cloned provider source in `/tmp` until the OTP prime-cache succeeds so a re-audit is possible.
3. Expose endpoints: a cache endpoint that returns the stored file (404 with a next action when empty), a fetch endpoint that saves only verified successes back to the same file, and for OTP providers a `status` endpoint plus `login` (send) and `verify` (validate + prime cache) that reuse the same recomputed-header path.
4. Render cache on view open with a stored-at timestamp plus a refresh hint; render fetch results with an updated-at timestamp; seed the cache once so first open is never empty. Render OTP login inline in the same card as the cached data so re-auth is one tap, not a manual file edit. Map every provider payload into the same visual model (per-package bar + cards: Internet #ef4444, Aplikasi #3b82f6, Telepon #22c55e, SMS #d97706 with border tint + gradient + dot, no donut indicator, no raw JSON <pre>/details in cards) so XL/Axis, Telkomsel, and Tri read as one product despite different upstream shapes; cache and fetch endpoints must return the same shape and render through the same render() path.
5. Verify with a headless pass that asserts open reads cache only (zero upstream calls), Refresh fires exactly one upstream call, and revisit does not refetch; ignore unrelated third-party CDN script errors and assert DOM wiring plus call counts instead. For derived-header upstreams, also assert that two consecutive fetches produce different hash/uid but the same oauth when the body is identical.

## Pitfalls

- Treat boolean `false` as a real value while parsing upstream bodies — presence helpers built on `||` erase a meaningful false, so test for null/empty explicitly.
- Guard one-time tab wiring and boot init behind a module flag — boot paths that run both immediately and on DOMContentLoaded execute twice, causing duplicate fetches and duplicate listeners.
- Treat quota-notice bodies as limits even under HTTP 200 — keep serving the stored copy and surface the notice instead of overwriting good cache with a limit message.
- Label stored vs fresh age in the view — without the timestamp the user cannot tell whether they are seeing cache or live data.
- Expect short-lived session cookies and tokens — surface an upstream 401 as a send-a-fresh-cookie-export action, not a generic error, so re-auth stays one step.
- Replaying a static fetch block for time-derived headers fails after seconds — recompute oauth/hash/uid per request from the live token and wall-clock; a captured `x-imi-hash` is valid for one `x-imi-uid` only.
- Never overwrite good cache with an auth-failed body (`status:"1"` / `10001` / `Authentication failed`) — treat 200-with-error as transient auth failure and keep the last `status:"0"` cache until OTP succeeds.
- Chat preview truncates long tokens (e.g. 604-char JWT shown as `eyJ...5ilQ`) — check length on disk before declaring the token incomplete and re-exporting.
- Analytics cookies (GA/WZRK) are not auth cookies — a request can carry correct analytics cookies yet still 200 with `10001` when the server invalidated the token before `exp`.
- Renaming a default sidompul number requires three coordinated writes — HTML `data-kq-card`/`data-kq-refresh`/`data-kq-bodybox` attributes (3 occurrences via `replace_all`), cache file `data/sidompul/<old>.json` → `<new>.json`, and the `msisdn` field inside the JSON — patch them together, then restart and grep `old` returns 0 and `new` returns 3.
- Local phone validation (`normalizePhone` strips non-digits then `clean.startsWith('8') && 9<=len<=13`) fails before any upstream call — surface "Nomor tidak valid" locally instead of hitting `apigw.kmsp-store.com` and burning a quota window on `5x/3h` XL/Axis limits.
- Keep visual model identical across providers even when payload shapes differ — map XL/Axis (benefits array), Telkomsel (bonuses object), and Tri (packdata.packageslist/Quotas) into the same per-package bar + cards (red/blue/green/orange with gradient and dot, no donut, no raw JSON) instead of shipping per-provider layouts; the user sees one quota product, not three.
- Ensure `data-kq-card`/`data-kq-refresh` msisdn and the visible national label stay in sync via the same `normalize`/`display` path — a `replace_all` that changes only the attribute leaves a mismatched label (e.g. 0877873153598 vs 087873153598) that survives until hard refresh.
- Render provider profile + quota as `flex-col` stacked on mobile and `lg:flex-row` side-by-side on desktop (left profile `w-full lg:w-60 lg:shrink-0 p-1`, right quota `flex-1 min-w-0`) — a fixed 130px grid inside a 1/3-width column crushes to ~130px and reads as acak-acakan, while a flex row with a 13rem fixed rail keeps the profile readable and lets quota grids expand (`XL xl:grid-cols-2`, `Tsel sm:grid-cols-2`, `Tri sm:grid-cols-2 xl:grid-cols-3`); keep outer provider gap at `gap-1` and card padding at `p-1` for satu-layar density with mobile lists `grid-cols-1 sm:grid-cols-2`.
- When the user asks to strip repeated info (legends under donuts, `Sisa kuota`, `Menampilkan data terakhir…`, per-number header `087… Refresh`), delete the exact literal via Python `t.replace` and verify `t.count` before/after plus `grep -n` for the literal — broad regex risks dropping package data.
- Differentiate donut rings and card dots per package by index (`xlPalette` + `xlColorByIdx(i)`) rather than by name substring — name-matching collapses distinct packages that share a keyword (e.g. `Youtube IG FB WA LINE BBM` vs `01-06 di 2G3G4G` both containing `DATA`) into one color.
- Deduplicate repeated package headers by comparing both `name` and formatted `expDate` before rendering — emit an empty header string for the second identical package instead of removing the card, so spacing stays intact.
- Guard `ensureCard` JS string templates against a leading newline (`card.innerHTML='\n<div…'` injects a stray text node and can leave `Memuat data tersimpan…` visible when the subsequent `querySelector('[data-kq-bodybox]')` misses) — start the literal directly with `'<div…'` and verify both `data-kq-card` and `data-kq-bodybox` counts after patch.
- A Tri `10005 Mobile Number is not valid` upstream response does not mean local `normalizePhone` failed — local `isValid` only checks prefix/length (`0896` + 9-13 digits), HLR validates allocation/active/porting; surface the upstream `code`/`transid` and distinguish `10005` (HLR not found, check active/registrasi/porting) from `10001 Authentication failed` (token) and `10011` (rate-limit on `action:login`). A `token/guest` that 200s with `10001` means the per-request `x-imi-oauth/hash/uid` derivation or token is stale, not that the MSISDN is wrong — guest must return `status:"0"` before `otp/send/v1` is meaningful.
- When porting Enquota Tri, extract spec to JSON first (`normalizePhone`, Enquota defaults, header list, `packdata.packageslist` → `QuotaItem` parsing) and let backend constants/headers/request/`cek`/cache plus frontend parser/render workers share that file — parallel patches without a shared spec drift.
- Keep Enquota Tri constants 1:1 (`deviceId 56826f1045584651bc499d268febea91`, `deviceName EnQuota Terminal (Linux)`, `serviceKey FPi7ZP3Jy8Uv3KBd4QeG`, `authorization 642d1cc69d90666962726e`) and parse quota as `packdata.packageslist[]` → `Quotas[]` with `rem = remainingQuota ?? rawRemainingQuota`, `tot = quota ?? initialQuota ?? rawInitialQuota ?? rem`, emit when `rem>0 || tot>0` and flag `exhausted = !(rem>0)` — filtering only `rem>0` hides valid exhausted packages the user expects to see; render exhausted as dimmed `opacity-60` + ` (habis)` suffix, format `SMS` as `SMS`, `MIN`/`VOICE` as `min`, otherwise `MB/DATA` to `GB/MB` — custom device strings and benefit-name color matching collapse distinct packages.
- Keep Telkomsel on native CIAM OTP + TDW (`getprofile` + `loyalty-info` + `profile-balance` + `POST /api/subscriber/v5/bonuses`) — the legacy Halo cookie `profile` + `active-bonuses` path is fallback only, never mix its shape with the native `items` shape in one render().
- When Node fetch gets `432 Request Rejected` but curl with the full browser header set gets `200 + authId`, replay the complete header set (`Origin`, `Referer`, `Sec-Ch-Ua*`, `Sec-Fetch-*`, `Accept-Language`, `Priority`, provider `Am-*`) — minimal headers trip the WAF TLS/fingerprint gate even with a correct phone/clientId.
- When the user asks for padat satu layar with no timestamps, empty `tsLine(ts,fresh){return ''}` for every provider instead of deleting callers — the layout stays intact and the timestamp disappears in one place.
- Never spawn a binary bridge (`telbot --mcp`) for a provider you can port natively — the bridge dies with the binary and takes the provider down; port the auth/crypto/request path into the same language as the caller so `tsc` + `detect` verify it.
- After stripping a provider helper (e.g. VoLTE `volte()`/`scanVolte()`), verify no orphaned body lines remain inside the kuota IIFE — an incomplete deletion leaves `Memuat data tersimpan...` stuck with no console error visible to the user; probe with per-block `node --check` and `grep -c 'if(s.indexOf'` expecting 0, plus `grep -c 'volte' 0`, before bumping SW cache.
- Decode provider JWTs server-side on status calls (`exp`/`iat` → `expiresAt`/`remainingSec`/`ttlDays`) and render a live `aktif s/d DD-MM HH:MM · sisa Xh Yj (dari Nd hari)` countdown in `session-info` with a 60s `setInterval` repaint cleared on logout — without expiry the label reads as indefinite and the user cannot tell when re-OTP is due.
- When rendering Telkomsel quota, parse `quota.groups[].total` GB/MB (`total`/`remainingFormatted` may be `GB` or `MB`) to compute `pct` for `bar(pct,col)`, include empty groups (`VOICE`/`SMS`/`MONETARY`) dimmed at 0%, and map `zoom`/`entertain`/`music`/`game` to `application` (`#3b82f6`) so cards do not collapse to internet red.
- Render masa aktif / masa tenggang and paket expiry with a calendar-aware sisa string — `parseTgl(v)` handles YYYY-MM-DD, DD-MM-YYYY, epoch seconds/ms, and ISO inputs, `fmtSisa(v)` diffs by calendar year/month/day (borrowing days from month length, not 365-day division) and returns `berlaku X tahun Y bulan Z hari lagi` or `berakhir ... lalu` (`berlaku/berakhir hari ini` when zero) — inject as `dateOnly(raw)+" · "+fmtSisa(raw)` for XL `active_period`/`grace_period` and for every package `expDate`/`expiry`/`validUntil`/`EndDate`/`expireddate`/`cardactiveuntil`, using the same helper in XL, Tsel, and Tri IIFEs so multi-year grace periods like `2030-11-10 → berlaku 4 tahun 1 bulan 2 hari lagi` read correctly.

## References

- `references/spa-header-replay.md` — exact header replay when cookies alone 401.
- `references/bima-tri.md` — Tri bimatri `x-imi-hash/oauth/uid` derivation and OTP flow (`token/guest` → `otp/send/v1` → `otp/validate/v1`).
- `references/telkomsel-ciam.md` — Telkomsel MyTelkomsel CIAM OTP + TDW native flow (no binary).
