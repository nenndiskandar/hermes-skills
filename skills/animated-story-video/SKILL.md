---
name: animated-story-video
description: "Use when building animated story videos from frames."
version: 1.0.0
author: Hermes Agent + USER
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [video, pillow, ffmpeg, tts, animation, social]
---

# Animated Story Video

Build short vertical (9:16) cartoon story videos: PIL-drawn characters on a fixed
background, speech bubbles, synthesized dialogue voices, a bed of music from a reference
clip, assembled with ffmpeg.

## When to Use

User asks for an animation / "bikin animasi kayak video ini", a cartoon skit, or a
character-driven short with dialogue. Also when re-casting an existing generated skit.

## Deliverable rules (this user)

- Ship **your own generated file**, never the reference clip. Downloading the source reel
  and forwarding it is read as a wrong answer ("malah video asli yang dikirim"). If the
  source matters, send it as an extra labelled attachment, not as the deliverable.
- Default length **30 s**, not 10–15 s. "Kurang lama", "masa begitu doang adeganya" are the
  responses to a short cut. Plan ≥10 scenes and ≥14 dialogue lines.
- Every scene change should change something visible: framing (wide vs close-up),
  expression, prop state (glasses on head), or lighting (day → night). Repeating the same
  two-shot for the whole clip is the usual failure.
- Audio is not optional: background music from the reference clip at low volume **plus**
  voice per dialogue line. A silent or voice-less cut gets rejected.
- Re-cast by data, not rewrite: swapping who plays which role = swap speaker labels in
  `DIALOG` and swap which character carries the prop (`wig=True/False`) in `SCENES`.
  Close-up scenes need no change because they show the prop wearer.
- Reply with the file plus a compact change list (scene count, what changed). No essay.

## Procedure

1. **Storyboard first, as data.** Two lists in one script, single source of truth:
   `SCENES = [(start, end, kind), ...]` and
   `DIALOG = [(t0, t1, SPEAKER, text, side, top), ...]`. `kind` selects framing/expression.
2. Render frames with Pillow at supersample (draw at `S=1.8`, `img.resize((W,H), LANCZOS)`),
   720×1280 @ 30 fps. Draw body → ears → head → prop → eyes → mouth → whiskers; keep every
   coordinate in a helper (`px()`/`bx()`) so scaling stays in one place.
3. Assemble with ffmpeg from `f%04d.png`:
   `-framerate 30 -i f%04d.png -c:v libx264 -pix_fmt yuv420p -crf 19 -movflags +faststart`.
   900 frames takes minutes: start it as a background process and keep working.
4. Speech bubbles: measure with `draw.textlength` and wrap before drawing; anchor near the
   top inside the frame, tail toward the speaker, drop shadow for legibility.
5. Voices: `espeak-ng -v id -p <pitch> -s 150 -w line.wav "<text>"` — distinct pitch per
   character (~78 vs ~92) is enough differentiation. Brighten with
   `asetrate=44100*1.28,aresample=44100,atempo=0.92,volume=1.35`.
6. Mix: one `adelay=<ms>|<ms>` per line, then
   `amix=inputs=N:duration=first:normalize=0`; include the music bed as input 0 at
   `volume=0.22` (extract it with `-vn -ac 1 -ar 44100` from the reference clip).
7. Mux video + mix with `-c:v copy -c:a aac -b:a 128k -shortest`, then verify with
   `ffprobe` that duration and both stream types exist before sending `MEDIA:<abs path>`.

Working skeleton to copy and edit: `templates/story_video.py`.

## Pitfalls

- Don't transcribe a music-heavy reel to recover its script: with `vad_filter=True`
  faster-whisper can return **zero** segments, and with VAD off it emits stock outro
  phrases ("Terima kasih kerana menonton") that are pure hallucination. Build the
  storyline from frames/vision and your own dialogue instead.
- `pip install` on this host fails with PEP 668; use `--break-system-packages` when a
  package is genuinely missing, and check imports before assuming a package exists.
- Keep bubbles, tails and props inside the canvas: a bubble wider than the frame looks
  broken at any resolution. Cap text width and wrap.
- Character alignment drift: any per-frame offset (streaks, tears, sweat, shake) must be
  derived from `hx2/hy2` (post-shake position), or effects end up detached from the face.
- Verify the final container: an audio-less mux still plays, so a missing `-i mix.wav`
  silently ships a silent video.
