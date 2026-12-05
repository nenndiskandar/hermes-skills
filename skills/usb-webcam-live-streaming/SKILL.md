---
name: usb-webcam-live-streaming
description: "Use when streaming a USB webcam to the web via MJPEG/HLS."
version: 1.0.0
author: Hermes Agent + USER
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [webcam, ffmpeg, mjpeg, hls, v4l2, streaming, systemd]
---

# USB Webcam Live Streaming

## When to use

User wants a USB camera streamed to a browser over a domain: realtime MJPEG view, snapshots, optionally HLS. Host setup: Allwinner action cam (Brica B-Pro 5 AE 2S, USB mode `1f3a:100e` in UVC mode) → `/dev/video0` → `webcam-http.service` (python `PATH-TO-STREAM/mjpeg_server.py`, port 8080) → cloudflared tunnel → `stream.DOMAIN-NENDI-WEB-ID`. Viewer page at `PATH-TO-STREAM/viewer.html` (dark mobile UI: auto-reconnect `<img>`, LIVE indicator, snapshot + fullscreen buttons). An HLS unit `webcam-hls.service` exists but is STOPPED+DISABLED — user chose MJPEG-only; re-enable only on request, and only with the latency flags below (otherwise delay regresses to ~8 s per segment). Only the python server serves :8080 now; nginx has a `stream` server block that is unused (kept out of the path on purpose.)

Standing user specs for this task: small resolution (320×240), lowest possible delay, timestamp overlay (weekday + date + time) burned into every frame, mobile-friendly viewer, full-width responsive viewer (no max-width), zoom + pan support. Results must be verified LIVE (two snapshots differing), not assumed.

**Rotation support:** Camera physically mounted upside-down in some setups. Apply `transpose=1` (90° CCW) or `transpose=2` (180° CCW) in ffmpeg `-vf` when needed. Rotation added via `mjpeg_server.py` ffmpeg flags.

**FPS tuning:** Start at 10 FPS, bump to 24 FPS for smoother realtime if latency is acceptable. Higher FPS = more CPU/bandwidth but smoother stream.

**Note:** The Allwinner B-Pro 5 CAN be used as a USB UVC camera (mode `1f3a:100e`). The WiFi/IPCar protocol path (`camera-ipcar-protocol` skill) is an alternative when WiFi AP bridge is preferred.

## Allwinner Action Camera / IPCar Protocol Notes
- **Hardware/Daemon:** Allwinner action cams (e.g. Brica BPRO5 AE 2S) run the `/system/bin/sdv` daemon listening on TCP port `6666` and HTTP port `80` (`jdbhttpd`).
- **Protocol Structure:** Allwinner IPCar TCP protocol on port 6666 uses 8-byte headers: `[u16 magic 0xABCD][u16 length][u32 type]` (little-endian). Login type is `0x0110` with body: `[uid 64 bytes][pwd 64 bytes][1-byte type]`. Responses include `0x0112` (LOGIN_FAIL), `0x0111` (LOGIN_OK), etc. Command set (`NAT_CMD_*` 40961–41059) controls recording, photo, file list, and streaming.
- **Hardcoded Camera UID & Credentials:** Camera binary `sdv` contains default UID `F3J9A9NE4E6RUH6PSFZ1` and default password `12345` / Wi-Fi SSID `BPRO5  AE  2S` (with two spaces) or custom AP settings.
- **Factory Reset / Config Regeneration:** Deleting config files in `/data/` (`menu.cfg`, `hostapd_my.conf`, `dnsmasq.conf`) and rebooting forces `sdv` to regenerate default factory configs (restoring AP SSID, subnet `192.168.100.x`, and default settings).

## Procedure

1. **Device up and in camera mode.** `lsusb | grep 1f3a` — `1002` = storage/ADB mode, `100e` = UVC camera. If `1002` and no `/dev/video*`, the cam must be switched to webcam/UVC mode on the device itself; it re-enumerates and `uvcvideo` creates `/dev/video0`+`/dev/video1`.
2. **Allwinner UVC gadget pitfall (critical, 2026-10-29).** This camera (Allwinner `1f3a`, dashcam fw `lxwybpro5-sdv`, app `/system/bin/sdv`) DOES switch to `1f3a:100e`/`100d` via adb `setprop sys.usb.config webcam[,adb]`, but its UVC gadget firmware is NON-COMPLIANT: every control transfer (GET_CUR/SET_CUR probe, all CS/unit combos) times out `-110`/`-7` even via raw libusb — `uvcvideo` always fails init, no `/dev/video*` on host. usb_modeswitch MessageContent from the AMMAR839 guide sends OK but does NOT switch this fw. Killing `sdv` (PID held by init respawn) crashes/reboots the camera off USB. Conclusion: **USB UVC path is a dead end for this firmware** — don't retry it. Fallback decided: RTSP/IP-webcam app over WiFi (device is Android 4.2.2). Do NOT kill `sdv` and do NOT reset the UVC gadget (`enable 0->1`) — both brick the link until power-cycle.
3. **Exclusive access.** `fuser /dev/video0; pgrep -a ffmpeg` before any capture. ONE ffmpeg owns the device; a second gets `Device or resource busy`. Kill stale captures first — including one hidden inside a running python server (the server spawns ffmpeg as a child).
3. **Probe formats.** `ffmpeg -f v4l2 -list_formats all -i /dev/video0`. This cam: MJPEG compressed, 1280×720 only. Never trust requested `-video_size`/`-framerate` — the driver may override (journal: "V4L2 driver changed the video from WxH to…"). Capture native and `-vf scale=` down; verify the real output with ffprobe, not the flags.
4. **Capture pipeline (working shape, in `mjpeg_server.py`):** ONE ffmpeg: `-f v4l2 -input_format mjpeg -video_size 1280x720 -i /dev/video0 -vf scale=320:240,drawtext=…timestamp… -f mjpeg -q:v 7 pipe:1` → a python thread parses JPEG frames by SOI/EOI markers (FF D8 … FF D9) into a shared latest-frame slot → `ThreadingHTTPServer` pushes `multipart/x-mixed-replace` on `/stream`, single JPEG on `/snapshot`, and serves the viewer HTML at `/`. Render the timestamp in ffmpeg (`drawtext`), NOT in the browser page — the page must stay a dumb `<img>` for auto-reconnect to work.
5. **Timestamp format:** `drawtext=text='%{localtime\:%a\ %d\ %b\ %Y\ %X}':fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf:x=(w-text_w)-8:y=h-text_h-6:fontsize=14:fontcolor=white:box=1:boxcolor=black@0.5:boxborderw=4`. `%{localtime}` expands per frame at draw time; escape `:` inside the format as `\:`.
6. **HLS re-enable (only on request) — delay = segment length × buffered segments, and segment length = keyframe interval.** Pin the GOP: `-g 8 -keyint_min 8 -sc_threshold 0` + `-hls_time 0.5` → 0.5 s segments, ~2-3 s end-to-end. Without `-g`, x264 GOP ≈ 250 frames → 8 s segments → 25-40 s delay. Flags: `-c:v libx264 -preset ultrafast -tune zerolatency -pix_fmt yuv420p -b:v 256k -hls_flags delete_segments+independent_segments -hls_list_size 2`. MJPEG cannot be muxed into HLS for browser players — MJPEG capture saves CPU but HLS output is always H.264.
7. **Persist as systemd.** `webcam-http.service` → `python3 PATH-TO-STREAM/mjpeg_server.py`, `Restart=always`. HLS would be a separate `webcam-hls.service` unit. See the pkill pitfall before writing ExecStartPre.

## Pitfalls

- **`/dev/video0` allows exactly one consumer.** A second ffmpeg — an old systemd unit, a manual run, or a helper spawned inside the python server — gets `Device or resource busy` and can block the real pipeline for a long debugging session. Before starting capture: `fuser /dev/video0`, `pgrep -a ffmpeg`, and kill strays.
- **systemd `ExecStartPre` with `pkill -f "ffmpeg.*x"` kills the unit itself** — the pattern matches the unit's own command line, systemd sees SIGKILL on the control process and fails with `status=9/KILL` in a restart loop. Use the bracket trick: `pkill -9 -f "[f]fmpeg.*playlist"` (same for `[m]jpg_http.py`).
- **If MJPEG frames freeze after stopping another stream component**, the HTTP server was reading from that component (e.g. an HLS-segment reader after HLS was disabled). Switch the unit's ExecStart to the direct-capture server and verify with the two-snapshot md5 check — never trust a 200 status alone; a frozen frame still returns 200.
- End-to-end latency is governed by GOP/segment math, not by "faster encoding": lowering FPS or bitrate barely helps; shortening keyframe interval does.
- **Rotation must be verified visually** — the B-Pro 5 is often mounted upside down. `transpose=2` is 180°; use the viewer page to confirm orientation before tuning other parameters.
- **FPS impacts both smoothness and CPU** — start low (10 FPS) for minimal load, bump to 24 FPS for realtime feel if the VPS CPU budget allows. Monitor with `top` during capture.
- **Camera unplugged = silent CPU furnace.** With `<camera> 1f3a` gone from `lsusb` and no `/dev/video*`, `webcam-hls.service` (`Restart=always`, `RestartSec=5`, `ExecStartPre` pkill) restart-loops indefinitely — restart counters in the tens of thousands — and `webcam-http.service`/`webcam_srv.py` independently respawns ffmpeg about once a second inside its own retry loop, leaving a trail of `[ffmpeg] <defunct>` zombies under the server PID. Net effect: load ~1.2 on an idle box, 20-30% user CPU, warm CPU and a loud fan while nothing is being streamed. `systemctl stop` **and** `disable` both units (`webcam-hls`, `webcam-http`); confirming `lsusb | grep 1f3a` empty is what tells you the fix is parking them, not debugging ffmpeg. A single unit stop is not enough — the two independent retry loops each need removing.

## Verification

- LIVE, not frozen: fetch `/snapshot` twice ~3 s apart — md5 must differ.
- Through the domain: `curl -o /dev/null -w '%{http_code}' http://stream.DOMAIN-NENDI-WEB-ID/{,stream,snapshot}` — 200s prove tunnel+ingress+DNS+service all correct (adds/removes of hostnames: see cloudflared-tunnel-operations for the cf-manager procedure).
- Overlay active: `pgrep -a ffmpeg | grep drawtext`.
- Actual stream properties: `ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,width,height -of csv=p=0 <url>` — trust the probe over the command flags (the V4L2 driver can silently override both).
