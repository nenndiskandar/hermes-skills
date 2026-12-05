---
name: USER-music-operations
description: Use when managing Iskan Music — build, deploy, PWA, push.
version: 1.0.0
author: USER
license: MIT
metadata:
  hermes:
    tags: [pwa, fastify, systemd, deploy]
    related_skills: [hermes-agent, omniroute-operations]
---

# Iskan Music operations

## When to use

Any task touching the Iskan Music app at /root/USER-music: rebuilding the web app, changing the player/PWA, restarting or debugging `USER-music.service`, or pushing to GitHub.

App: /root/USER-music (fork of github.com/USER/musike). Web app in `web/`, Fastify backend in `server/`, single repo. Service: `USER-music.service` on port 3009 (systemd, runs tsx against `server/src/index.ts`, `PORT=3009`, `MUSIKE_BIN_DIR=/root/USER-music/server/bin`). Public via CF tunnel: music.DOMAIN-NENDI-WEB-ID. Server cache under `server/cache/` (mp3 renders in `server/cache/mp3/`). PAT for push: PATH-TO-GITHUB-PAT (chmod 600). Git push (no stored remote creds — always inline the PAT): `PAT=$(cat PATH-TO-GITHUB-PAT) && git push https://USER:${PAT}@github.com/USER/musike main`.

## i18n workflow (web/src/i18n)

- Language source of truth: `web/src/i18n/en.ts` (type `Messages`). Derived files: `web/src/i18n/<lang>.ts` exporting `const <key>: Messages`. Registry: `web/src/i18n/index.ts` (`Lang`, `LANGUAGES`, `MESSAGES`, `isLang`, `readLang`, `setLang`).
- Adding a language: copy `en.ts` → `id.ts`, rename export to `id`, set `locale: "id-ID"`, update `MESSAGES`, `LANGUAGES`, `isLang`, `readLang` fallback in `index.ts`.
- **Language switch to Indonesian:** rename PT file → create new; when swapping a language to Indonesian, translate all string VALUES to Bahasa Indonesia while keeping keys/functions/`count` args IDENTICAL. Run `pnpm build` in `web/` — must pass. Commit + push `main` via PAT-inlined push URL.
- Default language: Indonesian (`id-ID`) unless user changes it in Settings.

## ffmpeg quirks (server-side MP3/audio render)

- `tools().ffmpeg` may resolve to the **nested-build folder** `server/bin/ffmpeg/` (martin-riedl layout), not a binary → spawn EACCES if spawned directly. Check `isDirectory()` on the resolved path before spawning.
- Bundled ffmpeg (martin-riedl build) fails `Error opening input: Input/output error` on http(s) URLs. System `/usr/bin/ffmpeg` (5.1, Debian) handles them fine. Prefer `/usr/bin/ffmpeg`.
- googlevideo URLs are IP-bound and expire; never pass them to ffmpeg as `-i` — fetch to a temp file first, then encode. Pattern: `fetch()→writeFile()→exec(ffmpeg, ['-i', localFile])`.
- ffmpeg output filename must have known extension — use `.part.mp3`, not `.part` (else "Unable to find a suitable output format").
- Do NOT Promise.all a stream-pipeline with the child 'close' promise: pipeline failure can reject child-exit unhandled → server crash (exit 1, systemd restart loop). Fetch-then-exec avoids this.
- `execFile` errors have `.stderr` — log it; bare `e.message` only shows the command line.

## Debug protocol

1. Reproduce the failing command manually in terminal first — separates ffmpeg/tool issues from Node spawn/env issues (a manual run that works while the service fails points at the service's env, binary resolution, or path context).
2. Add `console.error('[tag] ...')` at each step before assuming code didn't run — journald only shows what is logged; a missing log line means the code never executed, not that it failed silently.
3. tsx service picks up server/ source changes on restart; only web/ needs `pnpm build`.
4. Always test BOTH `http://localhost:3009` and the CF-tunnel URL — a 502 from the tunnel hostname with an empty service log means the request never reached this service, not that the endpoint failed.
5. `git push` over HTTPS with the PAT can exceed a 60s tool timeout; commit and push in separate calls, or give push its own timeout ≥90s.

## UI changes (web/)

- The Now Playing UI has THREE layouts: desktop SidePanel (≥1280px), tablet PanelDrawer (768–1279px), and mobile NowPlayingSheet (md:hidden, in NowPlaying.tsx). A control added to only one is invisible in the others — user tests on mobile first; check all three before reporting done.
- After web changes: `cd web && pnpm build`, restart service is NOT needed for web/, but the PWA needs a refresh to pick up new sw.js.
- User-visible strings go in web/src/i18n/en.ts AND pt.ts (en mirrors pt; a key missing in one is a TS error in the other's shape).