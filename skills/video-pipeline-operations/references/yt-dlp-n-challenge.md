# yt-dlp YouTube n-challenge — Deno and Fallback Recipe

## When this applies
YouTube section or full download fails with `n challenge solving failed: Some formats may be missing. Ensure you have a supported JavaScript runtime and challenge solver`.

## Required runtime
- `deno` binary present (bundled `bin/deno` preferred, else `which deno`). Verify `deno --version` and `get_deno_path()` returns the bundled path and `Path(...).exists()` is true.
- `yt-dlp` supports `--remote-components` and `--js-runtimes` (`yt-dlp --help | grep remote-components`).

## Every construction site needs both flags

### Module API
```python
from utils.helpers import get_deno_path
from pathlib import Path
import pathlib  # required when using pathlib.Path(...).exists()
deno_path = get_deno_path()
if deno_path and Path(deno_path).exists():
    ydl_opts['js_runtimes'] = {'deno': {'path': deno_path}}
    ydl_opts['remote_components'] = ['ejs:github']
```

### Subprocess
```python
try:
    from utils.helpers import get_deno_path as _gdp
    _deno = _gdp()
    if _deno and pathlib.Path(_deno).exists():
        cmd.extend(["--js-runtimes", f"deno:{_deno}"])
        cmd.extend(["--remote-components", "ejs:github"])
except Exception as e:
    debug_log(f"deno flag injection failed: {e}")  # never bare pass
```

Sites to cover: `download_video`, `download_video_section` (`_download_section_module`, `_download_section_subprocess`), `_download_and_trim_fallback`, `_download_full_video`, subtitle info fetch, and any `info_opts`/`dl_opts` dicts.

## TikTok/FB impersonate (curl_cffi)
TikTok extractor uses `impersonate=True` (vm.tiktok, tiktok:sound). yt-dlp Python API requires an `ImpersonateTarget` object, not a string:
```python
from yt_dlp.networking.impersonate import ImpersonateTarget
# check availability first — system python lacks curl_cffi (only venv has it)
from yt_dlp import YoutubeDL
if YoutubeDL({'quiet':True})._impersonate_target_available(ImpersonateTarget('chrome')):
    ydl_opts['impersonate'] = ImpersonateTarget('chrome')
else:
    # fallback without impersonate; log the reason
    pass
```
Never `ydl_opts['impersonate']='chrome'` — it raises `AssertionError` / `YoutubeDLError: Impersonate target "chrome" is not available`. Wrap the download in a retry loop: try with impersonate, catch `AssertionError` or `impersonate .. not available` and retry without it.

## TikTok short links must resolve to canonical first
Never pass `vt.tiktok.com`/`vm.tiktok.com` short links directly to yt-dlp — the short-link endpoint returns 403 without a browser redirect chain. Resolve first (`requests` HEAD then GET with `allow_redirects=True` and a browser User-Agent, `urllib` fallback; pass through URLs already containing `tiktok.com` + `/video/`), then download the canonical `tiktok.com/@user/video/<id>` URL with cookies + `ImpersonateTarget('chrome')` (subprocess: `--cookies cookies.txt --impersonate chrome`).
Strip tracking query params from full TikTok URLs to canonical form before download too — regex down to `tiktok.com/@user/video/<id>` because share params like `is_from_webapp`/`sender_device` make WAF 403 flaky per request.

## TikTok sound cache (BGM)
Derive the cache filename from the canonical URL — `/video/<id>`, `/music/*-<id>`, or `?id=`, else `md5(url)[:12]` — and skip the download when `output/bgm/<id>.mp3` already exists. Extract with `-x --audio-format mp3`; TikTok serves native mp3 audio so do not force an ffmpeg re-encode, only loudness-normalize afterwards if needed.

## TikTok 403 flakiness and the oEmbed discriminator
TikTok WAF decisions vary per request: the identical command can fail then succeed minutes later with no code change. Before patching, re-run the exact failing command once and cross-check a second known-good video — one failing while the other passes points at video/IP throttling, both failing points at flags or cookies.
Cheap discriminator without yt-dlp or cookies:
```
curl -s -A "Mozilla/5.0" "https://www.tiktok.com/oembed?url=<canonical-video-url>"
```
Valid JSON (`author_name`, `title`) means the video exists and TikTok is reachable from this IP, so a yt-dlp 403 alongside it is transient — retry 1-2x before changing code. `overload-protect triggered` means IP-level throttling; wait or change egress IP, no flag change will help.

## GDrive folders and files must bypass yt-dlp
`[GoogleDrive:Folder]` / large GDrive files return `HTTP 400 Bad Request` via `yt-dlp --flat-playlist` or `--download-sections`. Route through `gdown`/`rclone` before yt-dlp:
- Folder expand: `python -m gdown --json <folderUrl>` (primary, rclone-friendly) fallback to `yt-dlp --flat-playlist -J` only on gdown failure. Filter poster/thumbnail/cover/image/foto/banner/sample/mockup labels and prefer `mp4>mov>mkv`.
- File/section download: in `_download_full_video` and `_download_section_subprocess` add early `if _is_gdrive_url(url)` paths that call `_expand_gdrive_folder` then `_try_download_gdrive_fallback` (rclone copyurl → gdown → requests) and for sections do `rclone/gdown full + ffmpeg -ss -t -c:v libx264 -preset ultrafast -crf 18` instead of `--download-sections`.
- Always surface a clear error: if a TikTok link resolves to `tiktok:sound music/...` raise with hint to use `@user/video/ID`; if GDrive folder is private/empty raise that it needs `Anyone with link`.

## player_client with cookies
When a `cookiefile` is set, restrict to:
```python
'extractor_args': {'youtube': {'player_client': ['web', 'web_embedded', 'web_safari']}}
# or subprocess: --extractor-args youtube:player_client=web,web_embedded,web_safari
```
Drop `mweb` and avoid `android`/`web_creator` — they bypass cookie auth and cause 403/PO-token errors.

## Cookies path resolution
`WorkingDirectory=webjs` makes `Path("cookies.txt")` miss. Resolve via:
```python
from utils.helpers import get_app_dir
app_dir = get_app_dir()  # repo root in dev, Application Support on macOS frozen
for loc in [Path("cookies.txt"), app_dir / "cookies.txt"]:
    if loc.exists() and loc.stat().st_size > 0:
        cookies_path = str(loc); break
```

## Tight verification loop
1. Isolated JSON IPC: `python phase1_campaign.py <id> 1> /tmp/stdout.json 2> /tmp/stderr.log; python -m json.tool /tmp/stdout.json` — must be single-line `{"ok": true}` valid.
2. Dump test: `yt-dlp --js-runtimes deno:/path --remote-components ejs:github --extractor-args youtube:player_client=web,web_embedded,web_safari --cookies cookies.txt --dump-json https://youtu.be/<id>` — expect `Solving JS challenges using deno` and no `n challenge` warning.
3. Section download: invoke clipper helper for a 10s section and verify file exists plus `ffprobe -show_entries format=duration`.

## Fallback when section download still fails
In `highlight.py` `process_selected_highlights`, catch section failure for any source and reuse or fetch `_full_<i>.mp4` then cut:
```python
full_tmp = str(session_dir / f"_full_{i}.mp4")
if not pathlib.Path(full_tmp).exists() or pathlib.Path(full_tmp).stat().st_size < 102_400:
    self._download_full_video(url, full_tmp)
s = self._srt_to_sec(highlight["start_time"]); ee = self._srt_to_sec(highlight["end_time"])
dur = ee - s if ee > s else 60
cut_cmd = [self.ffmpeg_path, "-y", "-ss", str(max(0, s)), "-i", full_tmp, "-t", str(dur), "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-c:a", "aac", "-b:a", "128k", section_path]
subprocess.run(cut_cmd, check=True)
```
This covers YouTube n-challenge 403 and any transient section-range failures.
