# PWA & install-flow pitfalls

## Install size on the install button

The build measures what a PWA install downloads (the service worker precache list) and bakes the number into the bundle as `__APP_SIZE__`, replaced by the `appSize()` plugin in `web/vite.config.ts` (consumed via `INSTALL_SIZE_MB` in `web/src/lib/pwa.ts`).

- **The plugin MUST run after VitePWA generates `sw.js`** — it reads the precache URLs out of `dist/sw.js`. Use `enforce: "post"` AND `closeBundle: { order: "post", sequential: true, handler() {...} }`. A plain `closeBundle()` runs before the workbox build and measures nothing, leaving the placeholder in the shipped bundle.
- Size = sum of files in the sw.js precache list (≈0.8 MB; code only — audio is streamed, never precached). Recomputed on every build; changes with bundle size.
- Quick verification after a build: `grep -l __APP_SIZE__ dist/assets/*.js` must find nothing, and `grep -o 'gv=`[^`]*`' dist/assets/index-*.js` should show the value (minified var differs between builds).

## beforeinstallprompt fires before the app bundle runs

Chrome fires `beforeinstallprompt` early — often before module code executes — and never re-fires it. A listener installed only in `src/lib/pwa.ts` misses it, so the custom install button silently never becomes installable.

Fix (in place, in `web/index.html`): a plain inline script catches the event first, `e.preventDefault()`s it, stashes it on `window.__iskanInstallEvent`, and re-announces with a custom `USER:install-available` event. The app module picks the stash up on startup and mirrors `appinstalled` too. Keep that inline script if editing index.html.

## Platform-specific install instructions

Never show a static iPhone/Android how-to to everyone — the dialog reads `installPlatform()` (`ios | android | other` via userAgent, iPad-on-MacIntel covered by maxTouchPoints) and shows only the matching line: iOS = Share → Add to Home Screen, Android = ⋮ menu → Install app, desktop = address-bar install icon. i18n keys are `installPwaHowIos/Android/Desktop` (en + pt). The address-bar icon does not reliably appear in desktop Chrome (dismissed before, insufficient engagement) — that is browser behavior, not a bug; the sidebar Install button triggers the same native prompt.

## Chrome installability checklist (verified clean for this app)

manifest.webmanifest with 192px + 512px + maskable-512 icons, standalone display, HTTPS, SW with fetch handling. Check with CDP `Page.getInstallabilityErrors` — empty array means fully installable.
## PWA updates stuck on the old app (sw.js cache)

Chrome checks for service worker updates **through the HTTP cache**. Two layers were keeping users on the old bundle after a deploy:

1. **Origin**: `@fastify/static` default `max-age` (and any custom one) applies to `sw.js` too. Fix in `server/src/app.ts`: pass `maxAge: "30d"` for hashed bundles plus a `setHeaders` callback that sends `cache-control: no-cache` for everything **outside** `dist/assets/` (sw.js, index.html, manifest, icons — all stable names must revalidate; hashed assets may cache forever).
2. **Cloudflare edge**: the zone's **Browser Cache TTL** setting (via cf-manager `PATCH /api/dns/domains/<domain>/settings` with `{"browser_cache_ttl": 0}`) was stamping `max-age=14400` over origin headers for all visitors. `0` = "Respect Existing Headers". cf-manager DB: `/root/cf-manager/data/cf-manager.db` (token is encrypted — use the cf-manager HTTP API with its Bearer secret; the raw token cannot call the CF rulesets API).

Verification: `curl -sI https://music.DOMAIN-NENDI-WEB-ID/sw.js` → `cache-control: no-cache`; `/assets/index-*.js` → long max-age; `/` and `/manifest.webmanifest` → `no-cache`.
