# Encoder Quality and iGPU Policy

## CRF and preset
- CRF is quality, not size: 0=lossless, 18=near-lossless (survives recompression), 23=default, 26=visibly lossy, 28+=blocky. For 9:16 1080x1920 use CRF 18 so TikTok recompression stays sharp (~8-12 Mbps).
- Preset trades speed for efficiency: `ultrafast`/`superfast` = fast but blocky; `medium` = quality/speed sweet spot (~3x slower than ultrafast on i5-3470, ~6-8 min for 3 clips vs ~2 min); `fast crf 19` = balanced compromise. Never ship `ultrafast crf 26 maxrate 3M` for production 1080p.
- Production CPU args: `['-c:v','libx264','-preset','medium','-crf','18','-profile:v','high','-pix_fmt','yuv420p']` with audio `-c:a aac -b:a 128k`.

## When to disable Intel QSV
- Ivy Bridge HD 2500 / Xeon E3-1200 v2 with `i915` reports `h264_qsv` in `ffmpeg -encoders` but fails at runtime: `libva: iHD_drv_video.so init failed`, `Failed to initialise VAAPI connection: 1 (operation failed)`, `Failed to create a VAAPI device`.
- `process.log` pattern: ` -c:v h264_qsv -preset faster -> Failed to create VAAPI device -> retry CPU / GPU encoding disabled for rest of session`.
- Policy: on such hosts disable proactively (`enable_gpu_acceleration(False)` in `process_session.py` / service helper) instead of trying per clip — saves 2-5s stall per clip.
- Keep fallback detection (`vaapi` + `operation failed` -> swap to CPU) as safety net for other hosts.

## Quota-safe verification (home-lab VPS on metered data)
- Do not verify fixes by downloading full videos or long `--download-sections` ranges.
- Use dry checks: `yt-dlp --js-runtimes deno:/path --remote-components ejs:github --extractor-args youtube:player_client=web,web_embedded,web_safari --cookies cookies.txt --dump-json https://youtu.be/<id>` expecting `Solving JS challenges using deno`; isolated IPC `python phase.py 1> stdout.json 2> stderr.log` plus `python -m json.tool`; `ffprobe` on existing local files.
- Let the user trigger the real render after dry checks pass.
