# Auto-Clipper Stack — venv, models, and dependencies API

## Python venv (`/root/auto-clipper-v2/venv`)

- Create: `python3 -m venv /root/auto-clipper-v2/venv` (python 3.11 on this host).
- `CLIPPER_PY` env override wins; otherwise `resolvePy()` is venv-first: `venv/.venv/bin/python{,3}` → `sys.version >=3.8` check, then system candidates `/usr/bin/python3`, `/usr/local/bin/python3`, `python3`, `python` preferring `import cv2, yt_dlp` (full deps) with fallback to plain `>=3.8`; on Debian the system python is empty so venv must win, on Ubuntu a system install with deps may win.
- Staged install to avoid 420s timeout/OOM: batch 1 light (`openai requests yt-dlp python-telegram-bot telethon`), batch 2 heavy (`opencv-python mediapipe numpy Pillow`) with `--no-cache-dir`.
- Verify: `/root/auto-clipper-v2/venv/bin/python -c "import yt_dlp, cv2, mediapipe; print(yt_dlp.version.__version__, cv2.__version__, mediapipe.__version__)"`.

## System deps

- `apt install -y python3-pip python3-venv ffmpeg docker.io` then `systemctl enable --now docker`.
- Bundled ffmpeg at `/root/auto-clipper-v2/ffmpeg/ffmpeg` first; then explicit `/usr/bin/ffmpeg`, `/usr/local/bin/ffmpeg`, `/bin/ffmpeg`, `/snap/bin/ffmpeg` (covers Debian vs Ubuntu layout + snap), then `PATH`. All `df`/`ffmpeg -version` probes use `LC_ALL=C` or Indonesian `Sistem Berkas` header yields `total:0`.

## Config & dirs

- `cp config.example.json config.json` (contains `telegram_bot_token`) and `mkdir -p output/sessions`.
- `requirements.txt`: `openai opencv-python numpy Pillow mediapipe requests yt-dlp curl-cffi faster-whisper silero-vad onnxruntime google-api-python-client python-telegram-bot telethon`.

## Models

- Faster-Whisper: `Systran/faster-whisper-{tiny,base,small,medium,large-v3}` stored under `faster_whisper_models/<size>/` — `model.bin` + `config.json` required for `installed:true`. Download via `utils/dependency_manager.py:setup_faster_whisper_model` or `/api/dependencies/install` target `whisper-*`.
- Seed models from another install by copying the FULL per-size dir (`model.bin` + `config.json` + `tokenizer.json` + `vocabulary.txt`), never `model.bin` alone — `model.bin` alone still reports `installed:false` because the check requires `config.json` too. Same trip: `cp bin/deno` + `chmod +x`.
- Prefer `medium` as the practical default (best accuracy/RAM tradeoff on home-lab hosts); `large-v3` (~3 GB) stalls on metered links leaving only meta files + `.cache/...incomplete` with no `model.bin`. After any download verify `model.bin` exists; on failure `rm -rf` the `.cache` dir and partial files, drop the size, and fall back to medium. When changing the default, align all three places: runtime `config.json`, `config.example.json`, and the `config_manager.py` built-in default.
- MediaPipe: `bin/face_landmarker.task` (~10 MB) via `setup_mediapipe_model` or target `mediapipe_model`.

## WebJS auth

- `webjs/server.js:54` `ADMIN_PASS=process.env.CLIPPER_PASS`; `isLocalRequest` (`127.0.0.1/::1/::ffff:127.0.0.1`) bypasses auth. Must set `Environment=CLIPPER_PASS=<pass>` in `autoclipper-webjs.service`.
- Test: `curl -s -X POST http://localhost:3000/api/auth/login -H 'Content-Type: application/json' -d '{"password":"<pass>"}'` and with `-H 'X-Forwarded-For: 1.2.3.4'` for external path.

## Dependencies manager API (added to `webjs/server.js`)

- `GET /api/binaries` lightweight compat (ffmpeg/ffprobe/deno/yt-dlp/python/node/mediapipe with versions) + `GET /api/python/packages`, `GET /api/whisper/models`, `GET /api/system` — mediapipe `PYCHK` must include `sys.path.insert(0, ROOT)` or `ModuleNotFoundError: utils` from `webjs/` cwd keeps `mediapipe` `ok:false` despite `bin/face_landmarker.task` existing.
- `POST /api/dependencies/install {target}` unified: `ffmpeg`/`deno`/`mediapipe`/`yt-dlp`/`whisper:tiny..large-v3`/`pip:<pkg>` — Download if `ok:false`, Update (`setup_*` re-download or `pip --upgrade`) if `ok:true`; each spawns `DEP_JOBS` entry (`output/dep_<target>.log`, `cwd: ROOT`, `PYTHONIOENCODING=utf-8`) — without `cwd: ROOT` the `from utils.dependency_manager import …` spawn fails (`ModuleNotFoundError: No module named 'utils'`).
- `GET /api/dependencies/status?target=` + `GET /api/dependencies/log?target=` (disk fallback when not in RAM; whisper legacy `whisper_download_<size>.log` also checked) — `dependencies.html` `Action` column shows `Download`/`Update`/`Running…`, `DEP_POLL` every 2.5s, per-target log panel `depLogWrap` auto-opens and tails. Legacy `POST /api/whisper/download` still works.
- Page: `webjs/public/dependencies.html` — 3 tables with `Action` column (binaries 5 col, packages 4 col, whisper 5 col); per-target log cards with `Refresh`/`close`; sidebar link `📦 Dependencies` in all `public/*.html`.

## Engine Status bar

- Sidebar widget polls `GET /api/binaries` + `GET /api/config` via `engine_status.js` every 15s. `resolvePy()` venv-first + `FFMPEG` explicit paths ensures cross-distro (Debian empty system vs Ubuntu populated) both report green; mediapipe `PYCHK` needs `sys.path.insert(0, ROOT)` or stays `ok:false` despite `bin/face_landmarker.task`; disk widget needs `getDiskStats` with `LC_ALL=C` or `Sistem Berkas` locale breaks `total`. `/api/binaries` is compat; unified `POST /api/dependencies/install` is authoritative for Download/Update.

## TernakKlip Campaigns (`webjs/public/ternaklip.html` + `webjs/server.js`)

- Upstream `api.ternakklip.com/api/v1/public/campaigns` supports `?limit=&page=&search=&category=` — proxy must forward `search` as `&search=` (not `q`/`title`/`platform`), clamped `page>=1, limit 1-100`; response `meta:{total_data,total_pages}` mapped to `{total,total_pages}` for frontend. Verify `search=Labore` yields `total:2` not `174`.
- Pagination pitfall: hardcoding `limit=100&page=1` then `slice(offset)` truncates at 100 — `page 5/36 offset 144` returns 0; client `TERNK_DATA.concat` doubles grid on page 2 — fix server to passthrough `limit/page/search/category` to upstream and client to `TERNK_DATA=j.data` replace; debounced search 450ms server-driven, chip/sort/bookmark filters are local on current page only.
- Per-page `Modal` pitfall: `Modal` defined in `index.html`/`tasks.html` is not global — `ternaklip.html` calling `Modal.hide('tkDetailModal')` throws `ReferenceError`; define `const Modal={show(id),hide(id)}` standalone plus `closeTkModal()` wrapper for header X, footer Nanti, `Esc`, and backdrop click; bulk-replacing must keep `function closeTkModal(){Modal.hide('tkDetailModal')}` not `closeTkModal()` self-recursion.
- Rekomendasi Clip: scoring `prize/participants * (is_accumulation?1.18:1) * coinBoost` with tabs Paling Cuan (score sort), Paling Sepi (participants asc), Akumulasi (filter+prize sort); page-local by default, global scan fetches `ceil(total/36)` pages (max 8) via loop `fetch /api/ternakklip-campaigns?page=p`; wire `renderReco()` after every `renderTop()`/`updateStats()`/`setChip()`/`setView()`/`sort`/`bookmark` and on both success and error branches of `loadTernakKlip`.
- Antislop pattern for this page: single focal header (accent bar + title), sticky right rail (Ringkasan/Top Hadiah/Rekomendasi), `tk-card` with `featured` variant for max prize, `chip` filter row, no em dash (`grep — 0`), no generic CTA.

## Auto-Clipper v3 (5-tab pipeline, :3006)

- Tabs `Sesi/Campaign/Task/Dependencies/Settings` mirror the portal pattern: sidebar `<button data-view-tab>` + `<section id="*-section">` + `initClipperTabs()` with `_clipperTabsWired` guard, `localStorage clipperViewTab`, hash deep-link, lazy `refreshTasks/refreshDeps/loadSettings` on switch.
- AI base is 9router `:20127` (`model opencos`, no-auth `/v1/models` lists it; `:20128` omniroute returns 401 without a scoped key) — set every chat provider + `caption_maker`/`hook_maker` `base_url` to `http://localhost:20127/v1` and probe with `POST /v1/chat/completions {model: opencos}` expecting HTTP 200.
- Hemat venv: `python3 -m venv venv --without-pip`, then replace `site-packages` with a symlink to the v2 venv's `site-packages` (~52K vs 1.2GB, zero downloads); keep `venv/` git-ignored and never commit the old symlink blob (`git rm --cached venv` if tracked).
- `POST /api/campaigns {brief, sources[]}` must exist before the Campaign tab ships: create `output/sessions/sess_<ts>/` with `campaign_brief.json` + `session_data.json` (`highlights: []`, `v3_campaign: true`), then `invalidateSessions()` so `GET /api/sessions` picks it up.
