---
name: USER-portal-operations
description: Use when fixing or extending USER-portal.
---

# Iskan Portal Operations

## Project layout
- `/root/USER-portal` — Express `server.js` + `public/index.html` (single-page, Tailwind CDN, Chart.js)
- Inline CSS/JS in `index.html` (~2600 lines); no build step. Restart after edit: `systemctl restart USER-portal`
- Sidebar nav driven by `data-view-tab` / `applyView(tab)` — overview, tasks, services, terminal, kuota, embeds
- **User workflow preference**: Setelah edit kode portal, simpan file saja dan restart service jika perlu — jangan uji/verifikasi sendiri di UI/browser, user yang cek sendiri.

## View mode (Simple vs Detail)
- Header buttons `#btn-view-simple` / `#btn-view-detail` toggle Simple/Detail via `applyView(mode)` in the IIFE at ~line 2073
- `applyView` sets `data-view` on `#tm-section`, `body`, AND `#overview-section`; CSS hides per-scope: `[data-view="simple"] .svc-detail` and `#overview-section[data-view="simple"] .ov-detail` / `[data-view="detail"] .ov-simple-only`
- TM grids: `#tm-detail-grid` / `#tm-simple-grid` toggled via `.hidden`
- Overview Simple = compact angka bar `#overview-simple-bar` (`.ov-simple-only`) with spans `#ov-s-cpu`/`#ov-s-mem`/`#ov-s-disk`/`#ov-s-uptime`/`#ov-s-temp`/`#ov-s-load` synced by `syncOverviewSimple()` polling every 1.5s; Detail = full 6-card grid (`.ov-detail`). Do NOT implement Simple as "hide cards" — user expects angka ringkas.
- Persisted in `localStorage` key `iskan_portal_view`; `window.setPortalView` / `window.getPortalView` are the public API

## Adding / removing a service in the portal

- Source of truth is the `SERVICES` array in `server.js` (const ~line 175): one entry per service with `unit`, `name`, `kind`, `port`, `desc`, `path`, `tech`, `externalUrl`, `dashboardPath`. The Services tab renders exactly this array via `svcNode(data)` — no filtering except the `kind` GROUP headings. `noCheck: true` + `target` = tunnel/LAN-external health via curl only, no systemctl.
- **Removing a service / dashboard embed**:
  1. In `server.js`: delete the service object from `SERVICES` array.
  2. In `public/index.html`:
     - Delete sidebar button `<button data-view-tab="<id>">`
     - Delete `<section id="<id>-section">`
     - Delete loader helper `load<Id>()` inside the view manager script
     - Delete `wireDash('<id>', ...)` and remove `['<id>-iframe', '<id>-frame-wrap']` from the fullscreen `pairs` array.
  3. Run `systemctl restart USER-portal.service`.
- Many apps the user may ask to "add" are ALREADY wired end-to-end (systemd unit + SERVICES entry + sidebar tab + iframe loader). Check before building anything: `systemctl cat <unit>.service` and `grep -n '<name>' public/index.html` — if a tab exists it was installed with an iframe loader in `applyView` (`loadX()` + tab handler). Do not duplicate — just verify and report.
- Pushing: remote is `https://github.com/USER/USER-portal.git`, PAT at `PATH-TO-GITHUB-PAT`, commit as `USER <USER-EMAIL>`.

## Interactive badges / service control

- `/api/service/:unit/:op` handles `start|stop|restart` (CTRL_OPS) and `enable|disable` (BOOT_OPS) in one route. `enable/disable` maps to `systemctl enable|disable` (that IS the auto-boot flag); `svc.user` units need `systemctl --user` + `USER_ENV`, `svc.docker` units have no systemctl auto-boot (restart policy) so return 400, `svc.noCheck` returns 400. Portal itself may be enabled but never `disable`d / `stop`ped.

## Task Manager cards (/api/metrics)
- `/api/metrics` is the single live feed (polled 1s by `pollMetrics` → `updateCharts(m)`). New TM cards = add markup inside `#tm-detail-grid`, a compact tile in `#tm-simple-grid`, then render from `updateCharts`; keep null-guards on every `getElementById` because simple/detail DOM both exist.
- CPU% per process comes from delta of `/proc/<pid>/stat` utime+stime (`ticks / CLK_TCK / dt`, CLK_TCK from `getconf`) between successive `/api/metrics` calls — self-differencing, no `ps`/`top` spawn, no extra polling loop. RSS field index is 21 after the `comm` parens; multiply by 4096. First call after restart returns all-zero CPU (no baseline) — render a "menunggu sample" state rather than 0.0%.
- `topProcs` is capped (limit 8) and carries both `cpu` (instant) and `avg` (mean of a 60s rolling per-pid sample window in `procHist`), plus `avgRss/avgRssFmt` and `n`/`win`. Sort server-side by `avg` so the row order stops jumping every second.
- Render cadence: charts and the process card both run at **1s** (`PROC_RENDER_MS = 1000`, `renderTopProcs(list, force)`, toggle passes `force=true`). Do not slow this card down on your own — the standing answer to jitter is the avg column, not a slower refresh; user walked it 5s → 2s → 1s and settled on matching the charts.
- Keep the plaintext-login escape hatch: password hash lives in `/root/USER-portal/.portal_auth` as `salt:hash` (scrypt, `n=16384 r=8 p=1 dklen=64`), so a candidate can be confirmed without logging in: `hashlib.scrypt(cand.encode(), salt=salt.encode(), n=16384, r=8, p=1, dklen=64).hex() == hash`. `DEFAULT_PASS` in `server.js` is only the seed value — always verify against the file before telling the user the password.

## Hostnames live in code (domain migration)

When the zone changes (`*.DOMAIN-NENDI-WEB-ID` → `*.DOMAIN-MY-AI-MY-ID` and similar), the service keeps running but every link inside the portal dies. Two files hold **all** hostnames, no config indirection:

1. `server.js` `SERVICES[]` → `externalUrl` per service (also `desc` prose and `USER-portfolio`'s apex link).
2. `public/index.html` → the per-app **Open ↗** anchors, the hostname label in each tab header, and the iframe loaders at the bottom (`loadCf()`, `loadAlist()`, `loadHermes()`, `loadMetacubex()`, `loadAndromodem()`, `loadSshowrt()` → `loadFrame(id, 'https://<host>'…)`).

Procedure: `grep -rln '<old-zone>' . --exclude-dir=.git --exclude-dir=node_modules` (stray `public/index.html.bak.*` copies will match — leave them), `sed -i 's/<old-zone>/<new-zone>/g'` on `server.js` + `public/index.html`, bump the SW cache, restart, then prove it: log in and `curl -b <cookies> http://127.0.0.1:3005/ | grep -c '<old-zone>'` must be 0.

Two entries need judgement, not sed:
- **Apex links**: if a service used the bare apex (`https://DOMAIN-NENDI-WEB-ID`) and the new apex now serves a *different* app (OmniRoute), set `externalUrl: null` — the UI then hides the Public button. A silently wrong link is worse than no link.
- **Hosts missing from the new tunnel**: a renamed hostname with no DNS/ingress serves `000`, not `404`. Create the CNAME + ingress rule (see `cf-manager-operations`) rather than pointing the tab at a neighbouring host — different port, wrong app.

Sanity-check the rename with `grep -c 'nendi' server.js public/index.html` (must be 0) and by parsing every inline `<script>` block with `node --check` — the file has ~9 of them and a broken one fails silently.

## Pitfalls
- Bumping PWA assets: the SW pre-caches the shell, so after changing `index.html` bump `const CACHE = 'USER-portal-vNN'` in `public/sw.js` or the user keeps seeing the old page. Navigations are network-first, so a hard reload still fetches fresh HTML, but the shell cache version is what clears stale entries.
- Stray `node server.js` processes can hold `:3005` while `systemctl` also thinks it owns the service — check `readlink /proc/<pid>/cwd` before killing anything.
