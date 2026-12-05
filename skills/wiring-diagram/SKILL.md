---
name: wiring-diagram
description: "Use when drawing wiring harness or ECU pinout diagrams."
version: 1.0.0
author: hermes-curator
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [wiring, harness, schematic, automotive, ecu]
---

# Wiring Diagram

Produce vehicle/electrical wiring diagrams that are legible on a phone, faithful to a reference photo, and correct on wire colors/stripes.

## When to Use

- User asks for `skema kabel`, `wiring diagram`, `pinout ECU`, `harness layout`, `jalur soket`
- User sends a reference harness photo and says `bikin seperti ini`
- Any request for 9:16 / portrait schematic intended for mobile viewing

## Workflow

1. **Clarify scope**: bike model + ECU code (e.g. Sonic 150R K56 vs CB150R K15 old 903) + PGM-FI vs carb/CDI. Never guess the code — confirm or state assumption.
2. **Choose layout** (ask only if not implied):
   - `pinout-table` — tight ECU pin list (33-pin) for service bench
   - `harness-top-view` — photoreal loom with central spine (use when reference photo style requested)
   - `ecu-centered-schematic` — ECU in middle, branches left/right
3. **Lock canvas before drawing**:
   - 9:16 portrait = fixed `1080x1920`, wrap `1060x1900` + 10px padding; header 12-14px. Never fluid-width for portrait.
   - Landscape/pinout = `820-860` width, grow height as needed.
4. **Build HTML+SVG** (self-contained, inline CSS, no JS):
   - White background `#ffffff` + faint grid `stroke #e2e8f0 0.6` opacity 0.22 for print legibility.
   - See `references/harness-layout.md` for central loom, component, and wire construction.
   - Striped wires via `<pattern>` (see Pitfalls) — not dual overlapping paths.
5. **Export image**:
   - Save HTML to `/tmp/k15_old/<slug>_916.html` (or project dir)
   - Screenshot: `chrome --headless --disable-gpu --no-sandbox --window-size=1080,1920 --screenshot=/tmp/<slug>.png file:///tmp/...html` — `file://` is reliable; `http.server` on 8765 often returns empty reply and produces 20KB blank PNGs.
   - Verify: `file` is `PNG 1080x1920` and `ls -lh` 200-350KB before sending as `MEDIA:`.
6. **Deliver**: `MEDIA:/absolute/path.png` + one-line caption (model, code, what changed). Don't re-narrate the whole build.

## Design System

- **Type**: Inter 600/700/800 for body, JetBrains Mono 700 for wire labels/pins. Pin numbers 10-11px, component names 11-13px, detail 7-9px. Never below 7px.
- **Colors**: 6-wire legend Red `#ef4444` Black `#0f172a` Green `#16a34a` Yellow `#eab308` Blue `#2563eb` White `#ffffff` (stroke `#94a3b8`). Strip example `B/W` split rect.
- **Loom**: thick spine `24x1336 rx=12` `url(#loomGrad)` (slate-900) + 6 inner 2px lines (one per color) + tape wraps every ~110px + white connectors `36x10 rx=2.5` with pin dots.
- **Components**: white card + left accent 4px, drop shadow `dx0 dy3 stdDeviation3 slate-900 0.11`; photoreal icons (headlight chrome, stator copper `url(#copperGrad)`, battery `url(#batteryGrad)`, fin lines for regulator).
- **Adaptation note**: reference photos are often generic carb/CDI. For K56 PGM-FI keep the same loom style but label `ECU K56 33-PIN PGM-FI` and include Fuel Pump (P/W, Br/W), Throttle Body (Y/B, G/W, Y/R, Gr/Bu), ECT, O2, DLC, IACV 4-wire; add warn box `K56 PGM-FI != karbu/CDI`.

## Pitfalls

- **Legibility flip on complaint** — when user says `kurang mudah dibaca` / `susah diakses` / `kurang jelas`, immediately switch to light high-contrast (white bg, slate-900 text), bump type 20-40%, thicken wire strokes to 2.5-3.2px, add vertical breathing room; don't just recolor the dark theme.
- **Striped wire must use SVG `<pattern>`** — define `<pattern id="pat-BW" width="10" height="10"><rect fill="#0f172a"/><rect x="6" width="4" fill="#ffffff"/></pattern>` and `fill="url(#pat-BW)"` on a 10px rect; overlapping paths drift when scaled and stripes disappear on export.
- **Empty PNG from http-server** — `http://localhost:8765/...` often `Empty reply` in this env; always screenshot via `file://` and check `file`/`ls -lh` — a 23KB PNG at 1080x1920 is a blank failure, not a success.
- **Don't mix ECU codes** — K56 (Sonic/New CB/GTR) has O2 on pin 03, K15 old 903 has no O2 and pin 32 goes to relay; verify before drawing — wrong pin causes MIL/injector faults.
- **Never spread secrets** — strip API keys/tokens before embedding source in diagram captions.

## References

- `references/harness-layout.md` — photoreal top-view construction (loom, components, wires, legends)
