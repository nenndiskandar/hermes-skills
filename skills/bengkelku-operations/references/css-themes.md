# CSS theme & effects recipes (BengkelKu PWA/APK)

Proven recipes for the visual redesigns the user iterates on. All edits go to `public/bengkelku/index.html` FIRST, then are synced to `bengkel-app/www/index.html` (strip the SW registration block), `sw.js` VERSION bump, restart, `--force` rebuild. See SKILL.md pitfalls for the sync rule.

## Palette swap (the common case)

The user picks a named palette (Ocean Blue Serenity, Earthy Forest, Beach Sunset, ...) and expects the whole theme to follow it. Map the colors to `:root` vars, then sweep for hardcoded leftover colors from the previous palette that break the new theme:

```bash
grep -n '#<oldhex>' public/bengkelku/index.html   # then patch each to the new accent-on-ink
```

Mapping convention (dark themes): `--bg` = darkest color, `--surface` tiers go progressively lighter, `--accent` = the mid/bright color used on chips/buttons/active states, `--text` = lightest (max contrast on bg). Ink on accent buttons/chips = the `--bg` value (dark), NOT a leftover from the previous palette.

Pitfall, every palette swap leaves hardcoded colors behind. Buttons/chips that used the accent as fill carry a hardcoded dark ink (`#0d0a07`, `#03045e`, `#344e41`, `#1b4965`...). The mark logo gradient hardcodes a second stop (`#f56a1b`, `#48cae4`, `#588157`, `#5fa8d3`...). Grep the old palette hexes and fix all of them, or the new theme shows orphan orange/blue/green spots. Doing this AFTER the `:root` patch is the second step, not a nicety.

## Glassmorphism (iOS-style)

User asks for "tema kayak iOS" / "glassy". Frost every interactive surface with translucent fill + blur, and keep a DARKER base behind so text stays readable:

- `--surface`, `--surface2` become `rgba(...)` alpha fills (e.g. `rgba(42,106,141,0.16)`); borders become low-alpha `rgba(...,0.22)`.
- `backdrop-filter:blur(Npx)` plus the `-webkit-` prefix on header, search input, chips, motor-row, detail-wrap, sheet-panel, nav, kv, tab, badge.
- header/nav/sheet get the strongest blur (16-24px) since they sit over the animated background; inline chips/rows get lighter (8-14px).
- Darken `--bg` one step when going glass (e.g. `#1b4965` to `#0e2a3f`) so translucent surfaces still contrast with the moving aurora behind them.
- Photo tiles (`.motor-thumb` non-ph, `.detail-hero`) stay `background:#fff` — real cutout photos need a white canvas. Only the `.ph` placeholder goes glass-dark.

## Moving aurora background

User asks for "aurora gerak". Drive it on a fixed `body::before` so it never scrolls and stays behind content:

```css
body{background:var(--bg)}
body::before{content:'';position:fixed;inset:-20%;z-index:0;pointer-events:none;
  background:
    radial-gradient(55vmax 55vmax at 12% 8%,rgba(98,182,203,0.30),transparent 62%),
    radial-gradient(45vmax 45vmax at 88% 25%,rgba(95,168,211,0.26),transparent 62%),
    radial-gradient(50vmax 50vmax at 65% 88%,rgba(190,233,232,0.20),transparent 66%);
  animation:aurora 18s ease-in-out infinite alternate;
  filter:saturate(1.1);
}
@keyframes aurora{0%{transform:translate3d(0,0,0) scale(1)}50%{transform:translate3d(4vmax,-3vmax,0) scale(1.12)}100%{transform:translate3d(-3vmax,4vmax,0) scale(1.05)}}
body>header,body>main,body>nav,body>div{position:relative;z-index:1}
```

- `inset:-20%` gives the blobs room to travel; opacity 0.16-0.30 keeps it subtle-but-visible; `saturate(1.1)` prevents a muted palette from looking flat.
- Raise opacity when the user says "auroranya kurang" — the first draft at 0.10-0.16 reads as a static gradient in a screenshot.
- A screenshot cannot prove a moving animation. `getComputedStyle(body,'::before').animationName` returning `'aurora'` plus a non-zero `animationDuration` is the objective proof. Tell the user motion is verified via computed style, not a screenshot.

## Rotating glow border (the viral conic-gradient effect)

User asks for "border animasi muter glow yang lagi viral". Requires a registered custom property to animate an angle:

```css
@property --spin{syntax:'<angle>';initial-value:0deg;inherits:false}
@keyframes border-spin{to{--spin:360deg}}
```

Then on the target (e.g. active chip):

```css
.chip.active{color:#0e2a3f;border:1.5px solid transparent;
  background:linear-gradient(#62b6cb,#62b6cb) padding-box,
    conic-gradient(from var(--spin),#bee9e8,#5fa8d3,#7fd0e0,#cae9ff,#bee9e8) border-box;
  animation:border-spin 3.5s linear infinite;
  box-shadow:0 0 12px rgba(98,182,203,0.4);}
```

Pitfall, invisible text on a conic-border chip. The `padding-box` layer is the chip's FILL. If you set it to the same dark color as the text ink (`linear-gradient(#0e2a3f,#0e2a3f) padding-box` with `color:#0e2a3f`), the label disappears into the fill and the chip renders blank. The fill layer must be BRIGHT (the accent, e.g. `#62b6cb`) and the text ink DARK (`#0e2a3f`) so they contrast; only the border-box conic gradient is decorative. Verify with `getComputedStyle(chip).color` against the padding-box gradient stop.

Reserve the rotating border for 1-2 focal elements (active chip, maybe the detail-wrap glow) — glow dose cap (antislop R-13): putting it on every card reads as noise.

## Browser-testing after CSS/theme edits

The service worker caches the old HTML. Before asserting the render in `browser_exec`, clear caches and unregister, then reload or the browser keeps serving the previous palette. Run this inside the page:

```js
(async () => {
  let cleared = 0;
  if (window.caches) { const keys = await caches.keys(); cleared = keys.length; for (const k of keys) await caches.delete(k); }
  const regs = await navigator.serviceWorker.getRegistrations();
  for (const r of regs) await r.unregister();
  return 'cleared ' + cleared + ' caches, ' + regs.length + ' regs';
})()
```

Pitfall, declare the cache-key array in a scope you can read back. Declaring `const keys` inside the `if` block makes it out of scope in the `return` string, so the snippet throws `ReferenceError` and burns a call. Always `goto_url`/reload after clearing, then re-check computed styles.

A `vision_analyze` on a static screenshot cannot see motion, and it may flag a conic-border chip as blank if the screenshot was taken before the fill/ink contrast fix. Cross-check with computed styles before trusting a vision verdict.
