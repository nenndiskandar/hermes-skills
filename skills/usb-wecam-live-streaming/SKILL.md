---
name: usb-wecam-live-streaming
description: "Use when streaming USB webcams or Allwinner action cams."
version: 1.1.0
author: Hermes Agent + USER
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [webcam, ffmpeg, mjpeg, hls, v4l2, streaming, systemd, allwinner, ipcar]
---

# USB Webcam Live Streaming & Action Camera Operations

## When to use

User wants a USB camera streamed to a browser over a domain, or connecting directly to an Allwinner action camera (e.g. Brica BPRO5 AE 2S) over Wi-Fi / IPCar protocol. Host setup: Allwinner action cam (`1f3a`, `/dev/video0`, TCP port `6666` IPCar protocol) → `webcam-http.service` (python `PATH-TO-STREAM/mjpeg_server.py`, port 8080) → cloudflared tunnel → `stream.DOMAIN-NENDI-WEB-ID`. Viewer page at `PATH-TO-STREAM/viewer.html` (dark mobile UI: auto-reconnect `<img>`, LIVE indicator, snapshot + fullscreen buttons).

Standing user specs for this task: small resolution (320×240 or 640×360), lowest possible delay, timestamp overlay (weekday + date + time) burned into every frame, mobile-friendly viewer. Results must be verified LIVE (two snapshots differing), not assumed.

## Allwinner Action Camera / IPCar Protocol Notes
- **Hardware/Daemon:** Allwinner action cams (e.g. Brica BPRO5 AE 2S) run the `/system/bin/sdv` daemon listening on TCP port `6666` and HTTP port `80` (`jdbhttpd`).
- **Protocol Structure:** Allwinner IPCar TCP protocol on port 6666 uses 8-byte headers: `[u16 magic 0xABCD][u16 length][u32 type]` (little-endian). Login type is `0x0110` with body: `[uid 64 bytes][pwd 64 bytes][1-byte type]`. Responses include `0x0112` (LOGIN_FAIL), `0x0111` (LOGIN_OK), and `0x3003` (`12291`, CONNECT_SUCCESS/ACCEPTED). Command set (`NAT_CMD_*` 40961–41059) controls recording, photo, file list, and streaming.
- **Hardcoded Camera UID & Credentials:** Camera binary `sdv` contains default UID `F3J9A9NE4E6RUH6PSFZ1` and default password `12345` / Wi-Fi SSID `BPRO5  AE  2S` (with two spaces) or custom AP settings. **Login credentials are hardcoded as "admin" + "12345"** — the UID shown in decompilation is unrelated to login credentials.
- **Exclusive Port 6666:** Port 6666 is **single-client / exclusive**. When an official mobile app or a client is actively connected and streaming, other concurrent TCP connections will timeout or be rejected. Disconnect external clients before testing direct router/server socket control.
- **`sdv` daemon hang after repeated connection attempts (critical):** After many failed/disconnect/reconnect cycles, the camera's `sdv` daemon can enter a hung state where it accepts the TCP connection but never responds — all requests (login, START_SESSION, empty frames) time out. Only a **power cycle** (unplug 15s, replug, wait ~45s for `sdv` restart) resets the daemon. Do not keep retrying login in a hung state — it wastes time and may worsen the hang.
- **HP WiFi cannot be enabled via ADB:** On Redmi Note 9 (Android 11+), `wpa_supplicant` is not present in `/system/bin` or `/vendor/bin`, and `svc wifi enable` alone does not connect to a saved network. The phone must be **manually** switched to the camera's SSID (`BPRO5  AE 2S`) in Settings → WiFi. ADB cannot automate WiFi network switching on this device image.
- **Factory Reset / Config Regeneration:** Deleting config files in `/data/` (`menu.cfg`, `hostapd_my.conf`, `dnsmasq.conf`) and rebooting forces `sdv` to regenerate default factory configs (restoring AP SSID, subnet `192.168.100.x`, and default settings).

## Procedure

1. **Device up and in camera mode.** `lsusb | grep 1f3a` — `1002` = storage/ADB mode, `100e` = UVC camera. If `1002` and no `/dev/video*`, the cam must be switched to webcam/UVC mode on the device itself; it re-enumerates and `uvcvideo` creates `/dev/video0`+`/dev/video1`.
2. **Allwinner UVC gadget pitfall (critical).** This camera (Allwinner `1f3a`, dashcam fw `lxwybpro5-sdv`, app `/system/bin/sdv`) DOES switch to `1f3a:100e`/`100d` via adb `setprop sys.usb.config webcam[,adb]`, but its UVC gadget firmware is NON-COMPLIANT: every control transfer (GET_CUR/SET_CUR probe, all CS/unit combos) times out `-110`/`-7` even via raw libusb — `uvcvideo` always fails init, no `/dev/video*` on host. Conclusion: **USB UVC path is a dead end for this firmware** — use Wi-Fi / IPCar protocol over port 6666 or IP camera app streaming. Do NOT kill `sdv` and do NOT reset the UVC gadget (`enable 0->1`) — both brick the link until power-cycle.
3. **Exclusive access.** `fuser /dev/video0; pgrep -a ffmpeg` before any capture. ONE ffmpeg owns the device; a second gets `Device or resource busy`. Kill stale captures first — including one hidden inside a running python server (the server spawns ffmpeg as a child).
4. **Probe formats.** `ffmpeg -f v4l2 -list_formats all -i /dev/video0`. This cam: MJPEG compressed, 1280×720 only. Never trust requested `-video_size`/`-framerate` — the driver may override (journal: \"V4L2 driver changed the video from WxH to…\"). Capture native and `-vf scale=` down; verify the real output with ffprobe, not the flags.
5. **Capture pipeline (working shape, in `mjpeg_server.py`):** ONE ffmpeg: `-f v4l2 -input_format mjpeg -video_size 1280x720 -i /dev/video0 -vf scale=320:240,drawtext=…timestamp… -f mjpeg -q:v 7 pipe:1` → a python thread parses JPEG frames by SOI/EOI markers (FF D8 … FF D9) into a shared latest-frame slot → `ThreadingHTTPServer` pushes `multipart/x-mixed-replace` on `/stream`, single JPEG on `/snapshot`, and serves the viewer HTML at `/`. Render the timestamp in ffmpeg (`drawtext`), NOT in the browser page — the page must stay a dumb `<img>` for auto-reconnect to work.
6. **Timestamp format:** `drawtext=text='%{localtime\\:%a\\ %d\\ %b\\ %Y\\ %X}':fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf:x=(w-text_w)-8:y=h-text_h-6:fontsize=14:fontcolor=white:box=1:boxcolor=black@0.5:boxborderw=4`. `%{localtime}` expands per frame at draw time; escape `:` inside the format as `\\:`.
7. **Persist as systemd.** `webcam-http.service` → `python3 PATH-TO-STREAM/mjpeg_server.py`, `Restart=always`.

## Pitfalls

- **`/dev/video0` allows exactly one consumer.** A second ffmpeg — an old systemd unit, a manual run, or a helper spawned inside the python server — gets `Device or resource busy` and can block the real pipeline for a long debugging session. Before starting capture: `fuser /dev/video0`, `pgrep -a ffmpeg`, and kill strays.
- **systemd `ExecStartPre` with `pkill -f \"ffmpeg.*x\"` kills the unit itself** — the pattern matches the unit's own command line, systemd sees SIGKILL on the control process and fails with `status=9/KILL` in a restart loop. Use the bracket trick: `pkill -9 -f \"[f]fmpeg.*playlist\"` (same for `[m]jpg_http.py`).
- **Port 6666 is single-client.** Connecting multiple TCP clients to the action camera's IPCar daemon will cause connection resets or timeouts. Ensure no other app or script holds port 6666 when attempting direct socket control.

## Troubleshooting: camera daemon hung (no response on port 6666)

If `nc 192.168.100.1 6666` returns data but Python socket login times out on every attempt, the `sdv` daemon is hung. Symptoms:
- Ping to camera IP succeeds (camera is powered on)
- TCP connect to port 6666 succeeds
- Every `sendall()` + `recv()` pair times out, including `START_SESSION` (0x0100) and empty frames
- Previously the camera responded with `0x0112` (LOGIN_FAIL) — now silent

**Fix:** Power cycle the camera. Unplug DC power for 15 seconds, replug, wait ~45 seconds for `sdv` to restart. Verify with `nc` before retrying login.

**Do not** keep hammering the camera with login attempts in this state — it does not help and can deepen the hang.

## Verification

- LIVE, not frozen: fetch `/snapshot` twice ~3 s apart — md5 must differ.
- Through the domain: `curl -o /dev/null -w '%{http_code}' http://stream.DOMAIN-NENDI-WEB-ID/{,stream,snapshot}` — 200s prove tunnel+ingress+DNS+service all correct.
- Overlay active: `pgrep -a ffmpeg | grep drawtext`.
- Actual stream properties: `ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,width,height -of csv=p=0 <url>`.
