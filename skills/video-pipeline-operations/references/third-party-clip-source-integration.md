# Third-Party Clip Source Integration Patterns

## Overview

Auto-clipper supports multiple clip sources: YouTube, Google Drive, TikTok, Facebook/Instagram, and now 2short.ai. Each source has different auth, quota, and API patterns. This reference documents reusable patterns for adding new sources.

## Cookie Management Pattern

- **Live cookies**: `config/<source>_cookies.txt` — actively used by the server
- **Backup cookies**: `config/<source>_cookies.cadangan.txt` — user-provided backup, chmod 600
- **Secure copy**: `.hermes/secure/cookies_<source>.txt` — vault backup
- **Active pointer**: `config/.<source>_active` file stores basename of active set (e.g., `2short_cookies.txt`)
- **Switch endpoint**: `POST /api/<source>/switch {name}` validates `g_csrf_token` presence, writes `.2short_active`, returns `{ok, active}`
- **Upload endpoint**: `POST /api/<source>/upload {name?, content}` saves as `<source>_<name>.txt`, validates required tokens
- **Status endpoint**: `GET /api/<source>/status` returns `{authenticated, quota, plan, active, sets[]}` where each set has `{name, active, cookies: count, hasCsrf}`

## Quota Fetching Pattern

1. Try primary API endpoint (e.g., `/subscription`, `/usage`)
2. If 404/empty, reverse-engineer the web app:
   - Fetch JS bundle (`/js/app.*.js` or `/js/account.*.js`)
   - Search for `usage`, `quota`, `credits`, `remaining`, `plan`, `tier`
   - Find the fetch call pattern (e.g., `GET /auth` → `account._id` → `GET /accounts/<id>/usage`)
3. Implement chained fetch: auth first (get accountId + tier), then usage (get used/quota seconds)
4. Format quota as human-readable: `"X menit / Y jam"` from seconds
5. Fallback gracefully: if auth fails (session cookies only, no account), show `"cookies OK"` not error

## UI Pattern (Tab in index.html)

- Section: `<section id="<source>-section" class="hidden space-y-1">`
- Badge: `<span id="<source>Badge" class="ml-auto ... hidden"></span>` shows active set + quota
- Content area: shows spinner → connected status + quota + active filename
- Sets panel: `<div id="<source>Sets" class="mb-3 hidden space-y-1.5"></div>` rendered from `sets[]`
- Buttons: active set highlighted (accent), inactive clickable (switch), requires `hasCsrf`
- Upload form: name input + textarea (Netscape format) + Upload button → calls upload endpoint, then reloads
- Auto-load on tab activate: `if (isSource && typeof window.load<Source> === 'function') { try { window.load<Source>(); } catch(e) {} }`
- Guard against double-load on reload: inline script at end of function definition checks `window._clipperView === '<source>' || location.hash === '#<source>'` and calls `load<Source>()`

## Edit / Export / Clip Token Flow

- `GET /shorts/<id>` returns `{short, clipRequestToken, exportRequestToken}`. The `short` object only has metadata (`youtubeVideoId`, `start`, `duration`, `text`, `title`). The actual trimmed clip is produced server-side, not in this response.
- **Clip preview stream**: `clipRequestToken` is a JWT used with `EventSource` against `https://clips.api.2short.ai?token=<clipRequestToken>`. Events drive the edit-page loader: `video-trimming-started`, `video-trimming-progress`, `merging-started`, `clip-uploading-started`, `clip-url` (gives `clipUrl`, assign to `clipSourceUrl`), `face-detection-presigned-post`, `face-detection-url`, then `initEditor()`.
- **Export**: `exportRequestToken` (often `None` until the short is exportable/logged in) is used with `wss://quaternary.exports.api.2short.ai?token=<exportRequestToken>`; client sends `{event:"export-clip", options: getOptions()}` and waits for a final clip URL event. Auto-crop uses `wss://autocrop.api.2short.ai`.
- API base URLs from the webpack module: `https://api.2short.ai` (primary), `https://secondary.api.2short.ai` (secondary), `https://clips.api.2short.ai`, `wss://quaternary.exports.api.2short.ai`, `wss://autocrop.api.2short.ai`.
- Short IDs on the edit route come from `route.params.shortId`; `fetchShort(shortId)` populates `exportRequestToken`/`clipRequestToken` and drives the EventSource.

## Common Pitfalls

- **Double `<script>` tag** — `<script> <script>` prevents function registration; grep for `</script>
<script> <script>` in index.html
- **Session cookies ≠ account cookies** — 2short session cookies (csrf + g_state) give 401 on `/auth`; quota needs logged-in account cookies
- **Different domains for API vs app** — 2short uses `secondary.api.2short.ai` for API, `app.2short.ai` for web; cookies work on both but endpoints differ
- **CORS/Origin/Referer required** — all 2short API calls need `Origin: https://app.2short.ai`, `Referer: https://app.2short.ai/search`
- **CSRF token in header** — `x-csrf-token` header required, extracted from `g_csrf_token` cookie
- **`/shorts/<id>` is metadata only** — do not expect a `clipUrl`/`.mp4` in it. Use `clipRequestToken` with the clips EventSource to populate `clipSourceUrl`, and `exportRequestToken` with the export websocket to produce the final rendered clip.
- **Verify with both cookie sets** — live and backup may have different session state (different `g_csrf_token`, different `g_state`)

## Debugging Checklist

1. `curl /api/<source>/status` → check `authenticated`, `sets[]`, `accountId`
2. Test each cookie set manually: extract cookies → `curl /auth` → check 200 + account._id
3. If 401: cookies are session-only, no account login; quota will show `cookies OK`
4. Check browser Network tab on app.2short.ai/account → find real API calls
5. Fetch JS bundles → grep for quota/usage field names
6. Test switch: `curl -X POST /api/<source>/switch -d '{"name":"<source>_cookies.cadangan.txt"}'`

## Files Touched

- `webjs/server.v3.js` — backend endpoints
- `webjs/public/index.html` — UI section, load function, badge, sets panel, upload form
- `config/<source>_cookies.txt` — live cookies
- `config/<source>_cookies.cadangan.txt` — backup
- `config/.<source>_active` — active pointer

## Example: 2short.ai (this session)\n\n- Endpoints: `/api/2short/status`, `/api/2short/switch`, `/api/2short/upload`, `/api/2short/scrape`\n- Quota chain: `GET /auth` → `account._id` → `GET /accounts/<id>/usage` → `monthlyDurationUsage`, `monthlyDurationQuota` (seconds)\n- Cookies: 7-8 Netscape lines, key tokens: `g_csrf_token`, `g_state`, `_ga`, consent\n- Result: cookies work for scraping (`/shorts`), but quota API needs account login (401 with session cookies). For the final 2short-edited 9:16+caption clip, use `clipRequestToken`/`exportRequestToken` flow above; without it you only get raw `yt-dlp` cut source.\n+ **Proxy clip-preview**: `GET /api/2short/clip/<shortId>` (optionally `?download=1` for redirect).\n+  1. Server reads active cookies (`config/.2short_active` → `2short_cookies.txt`) + `g_csrf_token`\n+  2. Calls `GET /shorts/<shortId>` → gets `clipRequestToken` (JWT)\n+  3. Opens SSE to `https://secondary.clips.api.2short.ai?token=<clipRequestToken>`\n+  4. Listens for `clip-url` event → returns the `clipSourceUrl` (S3 presigned URL for the trimmed mp4)\n+  5. Client-side: click → hidden `<a>` triggers download, or `?download=1` returns 302 redirect\n+  6. The returned mp4 is the raw trimmed source (start/duration from YouTube), NOT the vertial 9:16+subtitle version — that requires the `exportRequestToken` + `wss://quaternary.exports.api.2short.ai` websocket flow\n+  7. To get the full edited 9:16+caption version, client must use `exportRequestToken` with the EventSource `wss://quaternary.exports.api.2short.ai` and wait for `clip-url` event with final rendered file\n+  8. For metered VPS, the proxy + raw download avoids quota consumption of the export pipeline\n\n## Common Pitfalls\n\n- **Double `<script>` tag** — `<script> <script>` prevents function registration; grep for `</script>\n<script> <script>` in index.html\n- **Session cookies ≠ account cookies** — 2short session cookies (csrf + g_state) give 401 on `/auth`; quota needs logged-in account cookies\n- **Different domains for API vs app** — 2short uses `secondary.api.2short.ai` for API, `app.2short.ai` for web; cookies work on both but endpoints differ\n- **CORS/Origin/Referer required** — all 2short API calls need `Origin: https://app.2short.ai`, `Referer: https://app.2short.ai/search`\n- **CSRF token in header** — `x-csrf-token` header required, extracted from `g_csrf_token` cookie\n- **`/shorts/<id>` is metadata only** — do not expect a `clipUrl`/`.mp4` in it. Use `clipRequestToken` with the clips EventSource to populate `clipSourceUrl`, and `exportRequestToken` with the export websocket to produce the final rendered clip\n- **Verify with both cookie sets** — live and backup may have different session state (different `g_csrf_token`, different `g_state`)\n- **Proxy returns raw trim, not edited** — the `/api/2short/clip/<id>` endpoint returns the `clipSourceUrl` from the SSE `clip-url` event, which is the raw ffmpeg-trimmed source from `start/duration`, NOT the auto-cropped 9:16+subtitle export. For edited video, use the export websocket\n\n## Debugging Checklist\n\n1. `curl /api/<source>/status` → check `authenticated`, `sets[]`, `accountId`\n2. Test each cookie set manually: extract cookies → `curl /auth` → check 200 + account._id\n3. If 401: cookies are session-only, no account login; quota will show `cookies OK`\n4. Check browser Network tab on app.2short.ai/account → find real API calls\n5. Fetch JS bundles → grep for quota/usage field names\n6. Test switch: `curl -X POST /api/<source>/switch -d '{\"name\":\"<source>_cookies.cadangan.txt\"}'`\n7. Test proxy: `curl "http://localhost:3006/api/2short/clip/<shortId>"` → expect `{clipUrl: "..."}`\n8. Test proxy download: `curl "http://localhost:3006/api/2short/clip/<shortId>?download=1"` → expect 302 redirect to S3 URL\n\n## Files Touched\n\n- `webjs/server.v3.js` — backend endpoints\n- `webjs/public/index.html` — UI section, load function, badge, sets panel, upload form\n- `config/<source>_cookies.txt` — live cookies\n- `config/<source>_cookies.cadangan.txt` — backup\n- `config/.<source>_active` — active pointer\n\n## Example: 2short.ai (this session)\n\n- Endpoints: `/api/2short/status`, `/api/2short/switch`, `/api/2short/upload`, `/api/2short/scrape`\n- Quota chain: `GET /auth` → `account._id` → `GET /accounts/<id>/usage` → `monthlyDurationUsage`, `monthlyDurationQuota` (seconds)\n- Cookies: 7-8 Netscape lines, key tokens: `g_csrf_token`, `g_state`, `_ga`, consent\n- Result: cookies work for scraping (`/shorts`), but quota API needs account login (401 with session cookies). For the final 2short-edited 9:16+caption clip, use `clipRequestToken`/`exportRequestToken` flow above; without it you only get raw `yt-dlp` cut source.\n+ **Proxy clip-preview**: `GET /api/2short/clip/<shortId>` (optionally `?download=1` for redirect).\n+  1. Server reads active cookies (`config/.2short_active` → `2short_cookies.txt`) + `g_csrf_token`\n+  2. Calls `GET /shorts/<shortId>` → gets `clipRequestToken` (JWT)\n+  3. Opens SSE to `https://secondary.clips.api.2short.ai?token=<clipRequestToken>`\n+  4. Listens for `clip-url` event → returns the `clipSourceUrl` (S3 presigned URL for the trimmed mp4)\n+  5. Client-side: click → hidden `<a>` triggers download, or `?download=1` returns 302 redirect\n+  6. The returned mp4 is the raw trimmed source (start/duration from YouTube), NOT the vertial 9:16+caption version — that requires the `exportRequestToken` + `wss://quaternary.exports.api.2short.ai` websocket flow\n+  7. To get the full edited 9:16+caption version, client must use `exportRequestToken` with the EventSource `wss://quaternary.exports.api.2short.ai` and wait for `clip-url` event with final rendered clip\n+  8. For metered VPS, the proxy + raw download avoids quota consumption of the export pipeline
