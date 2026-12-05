# Harness Layout — Photoreal Top-View (9:16)

Use when user asks for a harness that looks like a real bundled loom (reference: white background, central spine, branches to components), not a flat pinout table.

## Canvas
- Fixed 1080x1920 (9:16). Outer wrap 1060x1900 with 10-12px padding.
- Background pure white `#ffffff` + faint grid `stroke #e2e8f0 0.6` opacity 0.22 for print legibility.
- Header: white card, badge `SONIC 150R • K56 • HARNESS — TOP VIEW`, chips `ECU K56 • 33 PIN` etc.

## Central Loom
- Thick spine: `rect x=518 y=92 w=24 h=1336 rx=12` fill `url(#loomGrad)` (slate-900->slate-950) stroke `#020617` — highlight `w=5` white 0.14 opacity.
- Inside: 6 thin vertical lines (2px) visible: Red `#ef4444`, Black `#0f172a`, Green `#16a34a`, Yellow `#eab308`, Blue `#2563eb`, White `#ffffff` from y 100->1420.
- Tape wraps every ~110px: `28x7 rx=3.5` black. White connectors `36x10 rx=2.5` with pin dots `#94a3b8` at each branch.

## Branches
- Each branch = base stroke 7-9px + stripe stroke 2.2-3px centered (stripe = second color). For striped wires prefer `<pattern>` rects (see Pitfalls in SKILL.md) — dual-path drifts when scaled.
- Route with gentle curves: `C 320 224, 420 236, 518 240` style — avoid 90deg elbows, keep 8-12px gap from loom.

## Components (3D-ish)
- Headlight top center: chrome bezel `url(#hlChrome)` + lens `url(#lensGrad)` + highlight. Label `HEADLIGHT • HI/LOW`.
- Handlebar switches: black housing `#0f172a` on tube `176x10 rx=5`; red kill, green horn buttons with inner highlight.
- Front/Rear indicators: black oval `38x18` + inner orange `32x13` + highlight `12x4` white 0.45.
- Ignition switch: cylinder `r=22` with keyhole `r=6`, yellow tip rect `18x10`.
- Magneto/Stator: concentric circles `r=36/28/22/16` copper `url(#copperGrad)`, center black `r=8`.
- Regulator: black box with vertical fin lines `stroke #334155`.
- Battery: dark gradient `url(#batteryGrad)` with red plus and gray minus caps, fuse `118x10 rx=5` cream.
- ECU central: `256x132 rx=16` dark, white connector `62x14` with 5 color pin rects.
- All components `filter="url(#sh)"` drop shadow `dx0 dy3 stdDeviation3 slate-900 0.11`.

## Labels & Legend
- Labels: `JetBrains Mono 7-8.5px 700` for pin/wire, `Inter 10-11.5px 800` for name, `8-8.5px 600` for detail. Leader lines `1px #0f172a`.
- Color legend mid-left vertical: `94x126 rx=10` white card with 6 swatches (R/B/G/Y/Bu/W) + `WIRE COLORS` header.
- Bottom legend bar: `1032x54 rx=12` `#f8fafc` with full `R Merah • B Hitam ...` + stripe example `B/W` split rect.

## Adaptation — K56 PGM-FI vs Reference (Carb/CDI)
- Reference photo is carb/CDI generic. For Sonic K56, keep same top-view loom style but label ECU as `ECU K56 • PGM-FI 33-PIN` and include PGM-FI specifics: Fuel Pump (P/W, Br/W), Throttle Body (TPS Y/B, MAP Lg/Bu, IAT Gr/Bu), ECT (Y/Bu), O2 (B -> pin 03), DLC (G/B+Bu+Y), IACV 4-wire. Add warn box: `K56 PGM-FI != karbu/CDI — ECU not interchangeable.`

## Export
- Save HTML to `/tmp/k15_old/<slug>_916.html`, screenshot via `chrome --headless --disable-gpu --no-sandbox --window-size=1080,1920 --screenshot=/tmp/...png file:///tmp/...html` — verify `file` is PNG 1080x1920 and `ls -lh` 200-300KB before sending as MEDIA.
