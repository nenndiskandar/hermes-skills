---
name: file-manager-operations
description: "Use when working on the self-hosted file manager on :5244."
version: 1.0.0
author: Hermes Agent + USER
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [tinyfilemanager, file-manager, php]
---

# File Manager Operations (TinyFileManager)

## When to Use

User works on the self-hosted file manager — dashboard login problems, upload failures, changing user/password/exposed root, or anything previously done in the old Alist (WebDAV, `:5244`, `alist`/`files` hostname). Also fires when the user reports "upload gagal terus" from the file-manager UI.

## Current deployment

- App: TinyFileManager (single-file PHP app), repo clone at `/root/tinyfilemanager`. The served copy is `index.php` in that dir — edit THAT file, never `tinyfilemanager.php` (pristine upstream copy).
- Served by the PHP built-in server: systemd unit `tinyfilemanager.service`, `ExecStart=/usr/bin/php -S 0.0.0.0:5244 -t /root/tinyfilemanager`, enabled. Each request re-parses the PHP file, so config edits apply instantly — no restart needed for `$auth_users`/`$root_path` changes.
- Exposed root = `/root` (`$root_path` in index.php) — the web UI is a window onto the whole home dir.
- URL: `https://files.DOMAIN-MY-AI-MY-ID` (ingress `:5244` on main tunnel `TUNNEL-MAIN-ID`). The old Alist deployment (binary + data + service) was removed; do not look for WebDAV or `/api/fs/*` — none exist here.
- Login: `USER` / `IskanServer2026` — single user, bcrypt hash in `$auth_users` in index.php. Demo users (`admin`/`user`) were removed.

## Common ops

- **Change password**: `php -r "echo password_hash('<new>', PASSWORD_DEFAULT);"` → replace the hash string in `$auth_users`. Applies on next request.
- **Change exposed root**: edit `$root_path` in index.php.
- **Restart**: `systemctl restart tinyfilemanager` (only needed after PHP upgrades or socket issues).
- **Login via API/CLI** (e.g. to verify credentials end-to-end): TinyFileManager login needs the CSRF `token` hidden field from the login page plus the PHP session cookie — fetch the page with a cookie jar, extract `name="token" value="..."`, then POST `fm_usr`/`fm_pwd`/`token`. Success = 302 to `index.php`; following the redirect with `-L` in the SAME curl can drop the session cookie, so GET the redirect target in a separate curl with `-b`. "Sign Out" in the response = logged in.

## Uploads — the constraint is the tunnel, not the app

- The app itself has no file-size limit. Dashboard uploads traverse the Cloudflare tunnel, whose upload path measures ~120 KB/s on QUIC — files over a few MB die mid-transfer with HTTP 524 and the browser shows "Network Error" at partial progress. Fix lives in `cloudflared-tunnel-operations` (protocol flip); do not touch the file manager for this.
- After ANY failed/interrupted upload, check the target path for a partial file and delete it before retrying — a half-written file at the real filename looks uploaded but is corrupt. Verify integrity (zip test / md5) after any recovery.
- Fast path for files already on the VPS: `cp`/`mv` them into the target folder directly on disk — the web UI lists them instantly. No upload needed, no tunnel involved.
- Terminal path for the user's own device: scp/ssh to the VPS, or the dashboard for small files. There is no WebDAV endpoint anymore.

## Pitfalls

- "Upload keeps failing" reports: check the tunnel side first (`journalctl -u cloudflared | grep -i 'context canceled'`) and benchmark localhost vs tunnel before blaming the app — the failure signature (partial progress + Network Error + low phone throughput) is usually the carrier path, not the server.
- When a JSON API keeps returning the SPA's HTML index page with HTTP 200, the route does not exist at that path/method — grep the frontend bundle (`/assets/*.js`) or the binary strings for the real endpoint instead of iterating payload shapes against a fallback route.
- A 403 on every authenticated action with correct-looking credentials means check the user row (disabled flag) before resetting passwords.