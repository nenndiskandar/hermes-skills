---
name: antislop-redesign
description: Apply the antislop UI skill family to redesign an existing app interface without changing its logic. Use when the user asks to redesign with antislop-ui, or says "redesign total tanpa mengubah logika".
tags: []
related_skills: []
---

# Antislop redesign of an existing app (visual only)

## When to use
The user wants a UI restyle driven by the antislop skill family, especially on an app
that already works. The hard constraint in this class of task is usually "do not change
the logic": engine, state, navigation structure, queries, and data stay untouched.

## Procedure (order matters)
1. Resolve the antislop mode BEFORE touching files. Read `~/.config/antislop/settings.json`
   (`mode`: during/after/ask). No file or `ask` means ask the user 1 or 2 and STOP. An
   explicit "1"/"during" in chat wins over the saved setting. Announce
   `antislop active: <mode> (<source>).` before the first edit. Source is `session override`
   for a chat answer, `global preference` for the settings file.
2. Load the antislop skill family: `antislop` (core), `antislop-ui`, plus `antislop-human`,
   `antislop-layoutmobile`, `antislop-copywriting` when the app has accessibility, mobile
   layout, or user-facing text. Read them all before announcing the mode.
3. Run the R-37 Design Read: declare one line, "Reading this as: <page kind> for <audience>,
   in a <visual language> style, dial <ENERGY/RHYTHM/MOTION>." For an instrument/diagnostic
   - For an instrument/diagnostic app ENERGY 1 / RHYTHM 2 / MOTION 1 fits: stable, legible, no drifting decoration. A light "brand" restyle may call for ENERGY 2 / RHYTHM 1 / MOTION 1 instead; declare whatever the named brand implies and keep it consistent.
   - A user-supplied reference APK is authoritative design direction. Extract its palette (see Pitfalls) and restate the exact hex values in the Delivery Gate so the user can correct any mismatch; a hand-guessed "official" brand hex that disagrees with the reference is a defect.
4. Surface conflicts with a prior aesthetic up front. If earlier turns requested aurora
   gradients, glass everywhere, or glow on every surface, name the colliding rules
   (R-01/R-10/R-13/R-19) and treat the new "redesign with antislop" instruction as
   authorization to remove them. One glass surface may remain as an accent (R-10 dose cap).
5. Inventory token usage before rewriting tokens:
   `grep -rhoE '\b(NeonCyan|NeonGreen|NeonAmber|NeonRed|NeonPurple|Glass[A-Za-z]*|Dark[A-Za-z]*|Text[A-Za-z]*)\b' <src> | sort | uniq -c | sort -rn`
   More than three chromatic colors in active use is an R-29 failure.
6. Establish ONE palette source file. Define neutral surfaces + text + a single accent,
   then map legacy/compat names to those values so existing call sites compile unchanged.
   This keeps the change purely visual and preserves logic. Apply the same values to the
   Material colorScheme (darkColorScheme vs lightColorScheme) so Material widgets and
   custom tokens agree. If the reference brand implies a light theme, do not leave a
   dark colorScheme in place.
7. Strip slop at the token/source level, not by editing each screen by hand:
   - remove infinite animations and radial/sweep aurora (R-19, MOTION 1);
   - replace gradient glass surfaces with flat surface tokens;
   - remove `letterSpacing` on uppercase labels and use sentence case (R-06, including
     `.uppercase()` calls on card labels and status strings);
   - replace em dashes in UI strings with period/comma (R-02);
   - raise tap targets to ~48dp (R-03).
   Use a single-pass Python replacement across XML/Kotlin files for mechanical token and
   label edits, then REWRITE the palette file from scratch (see Pitfalls).
7b. On a LIGHT theme, keep border discipline: make the neutral border token translucent
   (e.g. `Color(0x1A0D52A0)`, ~10% accent) and remove borders from plain cards that already
   have a surface fill. Count them with `grep -rn '\.border(' <src> | grep -v Icons`; only
   state borders (connected/fault/selected) should remain. Solid neutral borders on every
   white card read as heavy and push a light palette toward "too many lines" (R-31).
7c. Verify every screen can scroll before delivering. A Scaffold's `innerPadding` does not
   help a screen that lacks `verticalScroll`/`LazyColumn`: its lower rows sit under the
   bottom nav and look "cut off". Grep each screen composable for a scroll container; add
   `verticalScroll(rememberScrollState())` to plain `Column` screens and remove any opaque
   `.background(...)` on them so the shared canvas shows through. Re-check overlay screens
   separately, they receive the padding from a different Box.
8. Verify contrast with `antislop-human/contrast-check.py` for every text/background pair.
   Compute, never eyeball. Include hardcoded `Color.White` button text against state colors
   and pairs in the NEW theme (a light canvas changes every pairing). See
   `references/redesign-checklist.md`.
9. Build, run unit tests, sign, deliver. R-35 demands evidence: report which checks ran.
   State honestly that emulator click-through was not possible when no KVM is available.
10. Output the PASS/FAIL Delivery Gate with concrete evidence per line, and a one-line
    reason per major decision (R-31). Never ship a report containing FAIL.

## Pitfalls
- Check every color-token file for duplicate declarations after bulk `sed`/Python replacement. A global rename of `GlassAccent -> NeonCyan` also rewrites the VALUE lines in the palette file, producing `val DarkBg = DarkBg` self-references and "overload resolution ambiguity" errors that look like Compose issues. Re-write the palette file from scratch after any bulk token rename.
- Kotlin wildcard imports plus a package-level color constant of the same name (`androidx.compose.ui.graphics.Color` vs a theme `Color`) can create ambiguity; prefer explicit imports in files that declare or compute colors.
- Never present "draft without direction" as a deliverable. If the user only says "use antislop-ui" with no brand/palette, either ask for direction or label it draft with ENERGY 1 / RHYTHM 1 / MOTION 1 (R-37).
- Removing all color is not the fix for palette overload. Keep one accent at the point of attention and semantic state colors (ok/caution/fault), each paired with text (R-25).
- A visual redesign is not a logic change: do not "fix" engine behavior, query scope, or data fabrication while restyling. If empty groups need to stay visible, keep them visible with a muted `--`, never hide them or invent values.
- Do not restore an explicitly rejected aesthetic just because an earlier turn asked for it. The latest redesign instruction supersedes it; name the conflict and move on.
- A named brand reference is design direction under R-37, not a guess. If the repo's current theme contradicts the named brand (e.g. a Linear-dark palette in a repo the user now calls "Tije"), do not reuse the repo's present colors as the reference; restyle to the named brand's known palette and state which hex values were used so the user can correct them.
- When the user supplies a reference APK instead of a palette, extract the real colors rather than guessing from the brand name. jadx is not preinstalled: download `https://github.com/skylot/jadx/releases/download/v1.5.0/jadx-1.5.0.zip` into scratch, unzip, run `JAVA_HOME=<jdk21> ./jadx-tool/bin/jadx -d <out> --no-res <apk>` (SDK `build-tools/*/aapt dump badging <apk>` confirms package/label). Then grep the decompiled `*Kt.java` for `ColorKt.Color(<long>)` constants and convert each with `#%06X % (value & 0xFFFFFF)`; token names (Bg, BrandBlue, BrandBlueDark, state colors) map directly to palette tokens. Check contrast before using a saturated brand color as text: a bright brand blue can pass as an edge but fail AA behind white text, so keep a darker variant for text. This supersedes any earlier hand-chosen hex for that brand.
- Grep for remaining `Brush.`, `uppercase()`, `letterSpacing`, and `—` AFTER the bulk pass; mechanical replacements miss multi-line expressions and string literals in screens.
- A bulk `.padding(14.dp) -> .padding(18.dp)` replacement also changes single-argument
  padding in state chips, not only screen/card padding; check the diff before building.
- "The button is not centered" on a bottom nav usually means NO BUTTON SITS AT x=center,
  not that the row is shifted. An EVEN number of items (e.g. 4 tabs) puts the screen center
  in the GAP between the two middle items, which reads as "off center" however symmetric the
  geometry is. Do NOT keep iterating on `.weight()`, `fillMaxWidth(fraction)`, or Box
  `align(Center)` when pixel measurement already shows an even, symmetric row; and do NOT
  "fix" it by moving the menu to the top bar, which leaves 4 items and the same gap. Diagnose
  first: sample the label row of the screenshot with PIL and compute item centers against
  screen-center. If the row is symmetric but even, the fix is an ODD number of items: put
  the menu back as a 5th item so one button lands exactly at center. A floating iOS-style
  capsule with 5 equal `weight(1f)` slots satisfies this and keeps all controls reachable.
- When the user reports the same visual defect after several delivered builds, verify the
  installed artifact before further redesign: a screenshot showing the old structure means
  a stale install, not a failed fix. Bump the version and surface it in-app so the user can
  confirm which build is running; decompile the APK they send back and grep for the new
  symbol before re-editing layout code.
