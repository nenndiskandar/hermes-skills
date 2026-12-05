# Self-hosted YouTube Music app (Musike / "Iskan Music")

Stack at `/root/USER-music`, port 3009, unit `USER-music.service`, public host `music.DOMAIN-NENDI-WEB-ID`,
repo `github.com/USER/musike` (pnpm workspace: `server/`, `web/`, `desktop/`, `mobile/`).
The fork it replaced (ytify) lives at `/root/USER-music.bak.*` — keep it, do not merge the two.

## How it works (answer first, dig second)

- **Server** = Fastify + `youtubei.js` (Innertube, one session per language) for search/browse/genre/artist/album/radio,
  plus `yt-dlp` for stream resolution. `Deno` is required by current YouTube decipher/challenge paths.
- **Web** = React + Vite + Tailwind PWA, built to `web/dist`, served by the same server (`@fastify/static`).
- **Playback path:** client asks `/api/prepare/:id` → server resolves googlevideo URLs → client plays `/api/stream/:id/audio`,
  which **proxies** the bytes server→browser forwarding `Range` so seeking works. A 403/410 re-resolves once, then gives up.
- **Why the proxy exists:** googlevideo URLs are bound to the resolving IP, so a browser on another IP gets 403.
- **Library** = JSON on the server (`server/data/`), export/import as a portable backup file. Video HD path downloads and
  caches a 720p MP4 in `server/cache/` (cap `MUSIKE_CACHE_MAX_BYTES`, default 2 GB); audio is never disk-cached.
- **Config knobs are env vars** (`MUSIKE_DATA_DIR`, `MUSIKE_CACHE_DIR`, `MUSIKE_CACHE_MAX_MB`, `MUSIKE_BIN_DIR`,
  `MUSIKE_WEB_DIST`, `MUSIKE_LANG`, `MUSIKE_LOCATION`) read in `server/src/config.ts`. `PORT` is honoured by this app.

## Bandwidth shape (the host pays for it)

On a metered connection this matters more than any feature:

- Every play costs the host **download from YouTube + upload to the client**. Audio-only is ~1 MB/min (m4a/AAC ~128 kbps);
  a 1-hour mix is ~60 MB per play.
- Same-LAN playback makes only the YouTube leg cost internet quota (the serve leg stays on the LAN); remote playback
  through the tunnel pays **both** legs.
- Mode "video" is 50–100× audio and downloads a 720p file first — the single biggest quota consumer.
- No audio disk cache: replaying the same track re-downloads it. Lower bitrate selection (`pickAudio` currently prefers the
  highest) is the cheapest lever if the user asks to cut usage.
- **Client-direct playback is the architectural escape hatch** (`server/src/directAudio.ts`): some YouTube clients
  (e.g. `VISIONOS`) return URLs needing no proof-of-origin token, which is how the Android build plays without a proxy.
  Exposing those URLs so the browser fetches googlevideo directly removes the server from the byte path — but only works
  when the client's IP is acceptable to YouTube, so a proxy fallback is mandatory. Quote the trade-off to the user before
  building it; do not silently switch an audio path they believe is unchanged.

## Build / deploy

```bash
# deps (pnpm workspace, not bun/npm)
cd /root/USER-music && pnpm install
# frontend bundle — MUST be rebuilt for any web/src change; the server serves web/dist
cd /root/USER-music/web && pnpm build          # vite build → dist (+ PWA sw)
systemctl restart USER-music.service
# verify
curl -s -o /dev/null -w '%{http_code}\n' http://localhost:3009/
curl -s -o /dev/null -w '%{http_code}\n' https://music.DOMAIN-NENDI-WEB-ID/ --max-time 15
curl -s 'http://localhost:3009/api/search?q=dangdut' | head -c 200      # real API probe
```

Unit shape (pin the node path, and point ExecStart at the JS, not the shell wrapper):

```ini
[Service]
WorkingDirectory=/root/USER-music/server
Environment=PORT=3009
Environment=MUSIKE_BIN_DIR=/root/USER-music/server/bin
Environment=PATH=/usr/local/bin:/usr/bin:/bin
ExecStart=/root/.local/node/bin/node node_modules/tsx/dist/cli.mjs src/index.ts
Restart=on-failure
RestartSec=5
```

- `server/bin/` holds local `deno` + `yt-dlp` copies (copy `deno` from `/root/auto-clipper-v2/bin/deno`); it is
  ~150 MB of binaries, so add it to `.gitignore` rather than committing it.
- Startup log prints the resolved `yt-dlp`/`Deno`/`FFmpeg` paths — read it via `journalctl -u USER-music -n 20` before
  blaming playback: `NOT FOUND` there explains every stream failure.

## Rebrand / theming state

- Frontend display strings are "Iskan Music"; the source package name stays `musike` and internal keys (`musike:*`
  localStorage, `x-musike-lang`, `MUSIKE_*` env, native plugin names) are untouched on purpose.
- Backup format was renamed to `USER-music-backup` — **both** the writer (`web/src/lib/backup.ts`) and the reader
  (`server/src/app.ts` import route) must agree, or restore silently rejects every file.
- Visible branding spots to sweep on any rebrand: `web/index.html` title + apple-mobile-web-app-title, the PWA manifest
  in `web/vite.config.ts`, `web/src/components/Brand.tsx` + `TitleBar.tsx`, `web/public/favicon.svg` and the generated
  PNG icons, i18n `en.ts`/`pt.ts`, plus the server's console banner and `i18n.ts` messages.
- Leave internal keys alone on a rebrand: `musike:*` localStorage, `x-musike-lang`, `MUSIKE_*` env, native plugin names.
  Renaming them silently resets every user's theme/language/backup compatibility.

## Theme + radius tokens (accent swap, radius cut)

The palette lives in two places that must move together, otherwise the toggle themes disagree:

- `web/src/lib/accent.ts` → `DEFAULT_ACCENT` (the value used when nothing is stored) and the `ACCENTS` preset list.
- `web/src/styles.css` → `:root,[data-theme="dark"]` **and** `[data-theme="light"]` blocks: `--accent`, `--accent-ink`,
  `--accent-text`, `--accent-soft`. `--accent-text` is the readable-on-surface variant and differs per theme (dark uses the
  accent itself, light needs it darkened); `--accent-ink` is the label colour on a filled accent button.
- `web/public/favicon.svg` + `icon-192/512.png`, `icon-maskable-512.png`, `apple-touch-icon.png` (regenerate with PIL from
  the same bar geometry, or the installed icon keeps the old colour).
- Radius scale is `@theme` tokens in `styles.css`: `--radius-panel`, `--radius-tile`, `--radius-art`. Cut those first, then
  sweep the TSX utilities (`rounded-2xl`/`rounded-xl` → `rounded-lg`; text-bearing pills `rounded-full` + `px-*` →
  `rounded-lg`). Keep `rounded-full` for genuinely circular things: icon buttons, status dots, switches, sliders, progress.

Verify contrast numerically before shipping (WCAG AA 4.5:1 for text): compute with a small luminance function rather than
by eye — `--accent-text` vs each theme's `--surface-2`, and `--accent-ink` vs `--accent`.

**Pitfall — a default-accent change does not reach existing users.** The chosen accent is persisted per browser
(`musike:appearance` plus the pre-rendered `musike:accent-css` injected by `index.html`), so anyone who opened the app
before keeps the old palette and reports "masih hijau". Test changes in a fresh profile or clear both keys. To force it
for everyone, the bootstrap would have to ignore/rewrite the stored accent — ask before doing that, since it wipes a custom
pick the user may have made on purpose.

**Pitfall — renaming a preset id breaks the typecheck.** `ACCENTS[].id` doubles as the i18n key (`t.customize.colors[id]`),
so renaming a preset id (e.g. `volt` → `azure`) requires the same rename in `i18n/en.ts` and `i18n/pt.ts`; otherwise
`pnpm build` fails with `TS7053 ... can't be used to index type '{ volt: string; ... }'`.

## PWA install surface

- `web/src/lib/pwa.ts` — captures `beforeinstallprompt`, exposes `isStandalone()` / `canInstall()` / `promptInstall()` and
  `INSTALL_SIZE_MB`; `web/src/components/PwaInstall.tsx` is the dialog (native prompt on Android/Chrome, share-sheet steps
  on iOS, "already installed" when standalone).
- Entry points: phone header next to Settings (`web/src/components/Page.tsx`) and the desktop rail footer
  (`web/src/components/Rail.tsx`), both hidden when `isStandalone()`.
- One-time offer fires from `App.tsx` after ~6 s, flagged in `localStorage` as `musike:pwa-offer` — so it will not reappear
  for the user's own browser once seen; test it in a private window after clearing the key.
- Install size is injected at build time by the `appSize` plugin in `web/vite.config.ts`, summing the precache entries in
  `web/dist/sw.js` (app shell only, ~0.8 MB; audio is never precached). The plugin must stay `enforce: "post"` with a
  postponed `closeBundle`, or it reads a `sw.js` the build already emptied and silently injects nothing.

## Verification checklist

- `systemctl status USER-music --no-pager` → `active (running)`, and `ss -tlnp | grep 3009` shows the node PID.
- Local `200` **and** public `200` — a tunnel 502 with a healthy local 200 means the ingress, not the app.
- After any web edit: the hash-named bundle under `web/dist/assets/` changed and the public URL serves the new one
  (`curl -s https://music.DOMAIN-NENDI-WEB-ID/assets/<new>.js -o /dev/null -w '%{http_code}'`).
