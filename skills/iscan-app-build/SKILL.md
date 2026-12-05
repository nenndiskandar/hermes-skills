---
name: iscan-app-build
description: "Build, restyle, and on-device-test the iScan Kotlin/Compose APK."
version: 0.1.0
author: USER, Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [android, flutter, iscan, apk]
    related_skills: [android-app-build, android-app-build-sandbox, media-app-rebranding]
---

# iScan App Build Skill

## When to Use
Load when the task involves the iScan/iscanner app: building its APK, changing its UI/theme, fixing its build, syncing the repo with GitHub, or delivering APKs to the user.

Two codebases exist on this sandbox:
- **Native Kotlin + Jetpack Compose** at `PATH-TO-WORKSPACE/iscan_native` (repo `USER/iscanner`, renamed from `iscan`) — the LIVE codebase; deliver APKs from here.
- **Flutter hybrid port** at `PATH-TO-WORKSPACE/iscan_flutter` — superseded; kept only if the user explicitly asks for Flutter.

Project: diagnostic scanner for Honda PGM-FI K-Line. Delivers signed release APKs to the user over Telegram (or via tunnel link when too large).

## Environment
- Flutter: `export PATH="/data/home/flutter/flutter/bin:$PATH"` (Flutter 3.19.6 stable; NOT on PATH by default).
- Java for Gradle: `export JAVA_HOME=/data/home/.jdks/jdk-21.0.5+11 && export PATH=$JAVA_HOME/bin:$PATH`.
- Android SDK: `/data/home/android-sdk` (create `local.properties` with `sdk.dir=/data/home/android-sdk` if missing).
- GitHub clone uses the PAT credential store in `/data/home/.git-credentials`.

## Remap map-grid UI (WebView `app/src/main/assets/web/index.html`)

The map editor is a canvas heatmap; the user judges it by whether the numbers are
readable, not by how pretty the colours are. Non-negotiables:

- **Always draw the cell value.** A fit-to-screen heatmap with no numbers gets the reply
  "angkanya tidak kelihatan". Draw text at `fs = clamp(CELL*0.52, 6, 11)` and pick
  precision from cell size: >=24px two decimals, >=17px one decimal, below that
  `<10 → 1 decimal, else integer`. Flip text colour by heat value (white under 0.5).
- **Auto-fit from the live element size**, not a fixed CELL constant:
  `cw = (wrap.clientWidth - ROWHEAD) / cols`, `ch = (wrap.clientHeight - HEAD) / rows`,
  `CELL = clamp(min(cw, ch), 8, 44)`. Keep small `ROWHEAD` (RPM labels) and `HEAD`
  (TPS labels), and re-draw on `resize` and `orientationchange` — a 35x25 ADV map only
  fits one screen this way.
- **Fit alone is not enough — add zoom.** Double-tap toggles 1x/2x (centre the scroll),
  pinch scales 1x..4x with `wrap.style.overflow = 'auto'` and start-aligned flex when
  zoomed, and the status bar shows `2.0x`. Reset `zoom = 1` when a map is opened.
- **TPS axis in degrees**, `deg = raw / max(axis) * 90`, never raw ADC on screen; skip
  every k-th axis label so header ticks don't collide.
- **Density, not cramping:** page padding 10–12px, tab gaps 6–7px, tab padding ~7px,
  6px padding inside the grid wrapper. The user's first reaction to a cramped pass was
  "terlalu rapat", so tightening spacing is never the fix for overflow — shrink cells
  and add zoom instead.
- **No bulk-shift toolbar on the remap page.** The OFFSET input + JALANKAN button was
  explicitly removed; keep only a one-line status span (`bulkNote`) for flag/limiter
  feedback. Flag/limiter handlers must keep the `$('bulkNote') && ...` guard.

## Delivery notes

- Keep the Telegram caption under ~1000 characters. `kirim.sh` fails with
  `HTTP 400: Bad Request: message caption is too long` above the caption limit, so put
  the changelog in bullets and leave the long audit detail for a separate message.

## App facts
- applicationId `id.nendi.iscaner` (native build; confirm with `adb shell pm list packages | grep nendi`). Version lives in the Gradle config — bump versionCode/versionName on every delivered change, and after any reinstall confirm it landed via `dumpsys package id.nendi.iscaner | grep lastUpdateTime`.
- Theme (dark, in `lib/main.dart`): bg `0xFF0B1014`, panel `0xFF121212`, green accent `0xFF00A85A`, yellow accent `0xFFFFD200` (fg `0xFF1A1A1A`), teal mono readout `0xFF35D6C4`, danger red `0xFFB93535`. Fonts: `google_fonts` Inter, monospace for values.
- The Flutter working copy is SUPERSEDED: the live app is the native Kotlin repo (`PATH-TO-WORKSPACE/iscan_native`). Touch `lib/` only if the user explicitly asks for Flutter again.
- Code layout: all UI in `lib/main.dart` (~540 lines, single `MainScreen` with drawer + bottom nav); engine transport in `lib/core/engine_bridge.dart`. Kotlin side: `android/app/src/main/kotlin/id/nendi/iscan/` (incl. `EnginePlugin.kt`).
- Release build signs with `signingConfig signingConfigs.debug` directly in build.gradle — assembleRelease output is already signed; still verify with apksigner.

## Native Kotlin (preferred for hardware-heavy builds)
**Native Kotlin + Jetpack Compose is preferred** over Flutter hybrid when APK size or hardware timing is critical:
- APK size: ~5.6 MB native baseline vs ~41 MB Flutter. NOTE: after the upstream repo absorbed the ECU map/database assets (analist bins + flashpro profiles), the native release APK grew to ~62 MB — size is dominated by `core/src/main/assets`, so quote the current build's actual size, not the old 5.6 MB figure.
- USB Serial / K-Line OBD2 at 10400 bps has microsecond timing; the MethodChannel bridge adds JSON serialization latency that can disrupt it.
- No iOS target needed (Honda K-Line OBD is Android-only).

Native repo at `PATH-TO-WORKSPACE/iscan_native` (cloned from `USER/iscan`). Build with Gradle 9.6+ (minimum required by the AGP version in this project — older Gradle 8.x will fail). See `references/kotlin-native-build.md` for the full native build workflow (Gradle invocation, signing of the unsigned output, OOM-avoidance flags). See `references/honda-kline-protocol.md` for the K-Line protocol spec (frame format, checksum, service codes, sensor decoding) — consult it when touching sensor reading or decoding.

## Active session environment (differs from old paths above)
- Live repo NOW at `/root/iscanner` (branch main, token from `PATH-TO-GITHUB-PAT` — clone/pull/push need it; anonymous fails 'could not read Username'). Old `PATH-TO-WORKSPACE/iscan_native` paths are stale.
- Build: Gradle 9.3.1 binary via `find /root/.gradle/wrapper/dists/gradle-9.3.1-bin -name gradle -type f -executable`; `local.properties` has `sdk.dir=/opt/android-sdk`; JDK Temurin 21. Command: `:app:assembleRelease -x lint -x lintVitalRelease -x lintVitalAnalyzeRelease` (ALWAYS add the -x lint flags or it times out).
- Sign: `/opt/android-sdk/build-tools/34.0.0/apksigner sign --ks /root/.android/debug.keystore --ks-pass pass:android --ks-key-alias androiddebugkey app-release.apk` (rm old app-release.apk first, copy from app-release-unsigned.apk).
- Deliver via `/root/tg-upload/kirim.sh <file> "<caption>" 21974` — sends into the Telegram thread; include md5 in caption. Copies: `/root/tinyfilemanager/iscanner-v1.0.47.apk` + `iscanner-latest.apk`.
- Real-device adb (user's phone, id `717e070a0405`): launch `id.nendi.iscaner/id.nendi.iscan.WebActivity`; verify installed build via `adb shell md5sum $(pm path id.nendi.iscaner | sed 's/package://')` vs local md5.
- WebView UI test pitfalls: screen sleeps constantly — wake = `KEYCODE_POWER; sleep 1; KEYCODE_POWER; sleep 1; KEYCODE_WAKEUP; swipe 540 2200→540 600; am start`; `svc power stayon true` helps while USB-connected. WebView a11y tree goes stale after a few uiautomator dumps (nodes report bounds 0,0; taps stop landing) — force-stop + fresh `am start` fixes it. Sidebar item 'Remap Studio' valid bounds (19,542)-(527,643), tap (222,592). User may unplug USB mid-session — check `adb devices` first.

## WebView app architecture (current)
- ALL UI in `app/src/main/assets/web/index.html` (single file, one `<script>` block, ~1700 lines). Kotlin: `WebBridge.kt` (@JavascriptInterface), `MapLibrary.kt` (DecodedMap/EditableMap), `BinMapParser.kt`, `EcuFlags.kt`. Verify JS by extracting the script block and `node --check`; verify `$('<id>')` refs all have matching `id=` in HTML.
- Build-cache gotcha: asset-only edits can report BUILD SUCCESSFUL in ~1s without recompiling — `touch` the asset or `--rerun-tasks`, then verify content inside the APK (`unzip -p app-release.apk assets/web/index.html | grep ...`).

## ECU Flags feature (from user's XDF Google Drive)
- User's Drive folder `1Cb5Gk61GCaZdnX9bdae7wmTzk-xDGIRz` = ALL_XDF_UNLOCK → BIN_KEIHIN (92 model folders) + BIN_SHINDENGEN (19). Browse via `https://drive.google.com/embeddedfolderview?id=<folderId>#list`, download via `https://drive.google.com/uc?id=<fileId>&export=download`.
- 74 XDFs contain XDFFLAG entries; 14 type-codes match BINs in assets (SONIC K56-N01/NJ1, CB150R K15-903/921, BeAT K25-901, GROM K26-911/B02, BLADE K41, VERZA K18-961, WAVE-110 K03-T61/K58-TC2, FUTURE KYZ-T03, MEGAPRO KYE-942, VARIO-BEAT K46-N01). `EcuFlags.kt` is GENERATED — regenerate from the flag_groups JSON in scratch (prunes in 24h; rescan Drive if lost). XDF flags use `EMBEDDEDDATA mmedaddress` + `<mask>`; `buildMap` needs `put("<ecmId>", TC_var)` (infix `->` is a syntax error).
- XDF NO_PASSWORD for SONIC K56 verified against our profile: fuel map @0x734 identical, limiter @0x1B63=10000/10200 RPM — two independent sources agree. XDF + sample BIN saved at `docs/xdf_reference/`.
- Flag layouts differ per ECU generation: K56-style flags @0x35A0 only in 3 BINs (SONIC, GTR150, CB150R-921); K2F/K0J generation different layout; K2VG/K1ZN/K2VM newer ECUs have code, not flags, at that address. Tab SWITCH now shows for ALL 161 maps; maps without a flag definition show an explanatory empty-state.
- 14 scalar params per profile: o2, o2c, immo, mode0-4, bass, iacv, ect, iat, vss, mapp (+ `<name>mask`). Only ~19/163 profiles have 7/14 params (VARIO 125 K2VG family, SUPRA GTR/SONIC K56, Giorno/Click 125 TH). Sample extraction: ADV160 o2@0x1AA25=42, immo@0x3E351=1.

## Limiters (bawah/atas) — 'semua motor'
- Each limiter = PAIR [bawah, atas] uint16 at limit1-7 offsets, converted by konversrpm divisor. UI shows two inputs (BAWAH/ATAS) per limiter; `WebBridge.setLimiter(key,rpm)` sets upper, `setLimiterLo(key,rpm)` lower.
- Only 114/160 DECODED jsons carry limiters_rpm; `MapLibrary.load()` fills the rest from the BIN via `BinMapParser.profiles()` (fallback `fillLimitersFromBin`) → 154/160 covered.
- CRITICAL range-check fix: validate AFTER divisor conversion (500..13000 RPM), not raw bytes (1000..30000). Raw 33496 is valid (33496/3.6408696 = 9200 RPM for BeAT K25, konversrpm=3.6408696) — the old raw-range check silently dropped limiters for high-divisor (R8C-legacy) ECUs.

## Map editor tabs (grouped, user-requested)
- Tabs grouped: FUEL / IGNITION / LIMITER / SWITCH (main) + numbered sub-tabs per group. Built in `enterEditor()`; state vars `flagMode`, `limMode`, `activeGroup`. LIMITER group shows even without grid tables (driven by `mapData.limiters`), SWITCH always shows.
- Back button is a large pill `‹ Kembali` (user found bare ‹ too small).
- COMPARE button REMOVED (user request) — handler and feature-list text too; `baseline` var still exists.
- Landscape: dock navbar moves right (vertical) via `@media (orientation: landscape)` CSS + `body.landscape/dock-hidden` classes; `#dockToggle` on right edge toggles hide/show like the sidebar; portrait unchanged; nav logic untouched.

## Extracting data from Windows diagnostic tools (Analist Pro V5 recipe)
- Inno Setup installers (even 6.6.1, unsupported by innoextract 1.9) extract headlessly: `Xvfb :99` + `WINEPREFIX=/root/.wine-analist wine setup.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR=C:\analist` — files land in `/root/.wine-analist/drive_c/analist`. Verify completeness with `/LOG=C:\install.log` and grep `Dest filename`.
- Obfuscated .NET tools (encrypted #US string heap, renamed members): do NOT sink time into de4dot builds or static IL decryption — pivot immediately to embedded resource extraction with `pip3 install --break-system-packages dnfile` (`pe.net.resources`, each item has `.name` + `.data` bytes). Map BINs and databases embedded as resources come out plaintext even when the code is fully obfuscated.
- Vendor stock BINs are the SAME pool as our collection — hash-compare every extracted BIN against `analist_ecu_maps/` before importing; only byte-different files are new (Analist Pro V5: 6/7 identical, 1 new).
- If static analysis of an obfuscated tool stalls (encrypted constants, runtime XOR decoders), report the blocker plainly and deliver the verified partial (extracted resources) — the user signals impatience ("lama bgt", "stop bro") when a single sub-step drags; timebox each extraction path and move on.

## Upstream sync (git pull / push)
Upstream repo is `USER/iscanner` (renamed from `USER/iscan` — old URL redirects). It moves fast (40+ commits can land between sessions) and the sandbox tree carries local UI work. Never `git pull` on a dirty tree — see `references/kotlin-native-build.md` for the commit-to-branch → merge → conflict-strategy → rebuild loop, the disk-space precondition, the push-back procedure (`git push origin main` when the user asks to sync to GitHub), and the `git ls-remote` tiebreaker for verifying "is there anything new upstream".

## Sensor card UI style (weather-card aesthetic)
Display ALL 31 Honda PGM-FI sensors in 4 groups; show `--` when ECU has not responded — never hardcode values:
1. **Data Utama** (16): RPM, TPS_PERCENT, TPS_DEGREES, TPS_VOLTAGE, TPS_ADC, ECT, ECT_VOLTAGE, IAT, IAT_VOLTAGE, MAP, MAP_VOLTAGE, BATTERY, IGNITION_ADVANCE, INJECTOR, SPEED, MODE.
2. **Extended APS/TPS** (9): AP1_VOLTAGE, AP2_VOLTAGE, AP1_DEGREES, AP2_DEGREES, TP1_VOLTAGE, TP2_VOLTAGE, TP1_DEGREES, TP2_DEGREES, COR.
3. **Emisi** (2): O2, STF.
4. **Transmisi/Gear** (4): GEAR_STATE, FLAG_A, FLAG_B, GEAR_POSITION.

Card layout (2-column grid):
- Card: rounded 16dp, `background(0x1AFFFFFF)` + `border(1dp, 0x26FFFFFF)` — no solid fills.
- Label: 11sp muted grey, top-left.
- Value: 20–24sp monospace bold white; `--` when null.
- Unit: 11sp secondary colour, same row baseline-aligned.
- Section headers: TijeYellow `#FFD200`, 11sp bold, letter-spaced.

## Remap Studio (Wingbeat style, implemented)
`MapEditorScreen.kt` was restyled per `docs/UI_REFERENCE_WINGBEAT.md` + `docs/UI_REFERENCE_APPLICATION_PLAN.md`:
- Heatmap grid: `ui/theme/Heatmap.kt` holds pure `heatColor(t, overLimit)` (teal → yellow → orange; red `#E8705A` ONLY above the fuel safety limit 6.1 ms) and `heatTextColor()` (dark text on bright cells). `MapGrid` takes `valueAt: (Int,Int)->Double?` (null = empty cell, renders `—`) and `overLimitAt`; range is computed from the map's own min/max for normalisation, with a legend row below.
- Preset quick-pick chips (HARIAN/IRIT/RACING) call `EditableMap.applyPreset(fuelFactor, ignShiftDeg)` in `MapLibrary.kt` — they overwrite the WORKING copy in memory only, never write to the ECU, and leave empty cells (raw ≥ 60000) untouched; show a confirmation note like "belum ke ECU".
- Limiter panel rows carry a "Std" label and `old → new` monospace RPM values.

## Aurora / Liquid Glass background
- Palette (Wingbeat, current): `DarkBg #0B0909`, surfaces `#171515`/`#201D1D`, single accent `AccentOrange #F43B14` (soft `#2A1512`). Legacy tokens (NeonCyan etc.) are ALIASED to AccentOrange in `ui/theme/Color.kt` so every screen follows a palette change automatically — restyle via tokens, not per-file edits. Semantic: green `#34D399`, amber `#F5B94A`, red for DTC/destructive.
- Aurora: `rememberInfiniteTransition` animating `Brush.radialGradient` blobs — now a subtle red-orange glow over `DarkBg #0B0909`.
- Glass cards: `clip(RoundedCornerShape(16.dp)) + background(0x1AFFFFFF) + border(1.dp, 0x26FFFFFF)`.
- Bottom nav pill: `background(0xCC0B1014) + border(1.dp, 0x26FFFFFF)`. Never use the old repo default `Color(0xF2E8F1FB)` — it is a solid light colour that breaks the dark theme.
- **Aurora must be the ROOT layer, drawn once behind everything**: wrap the whole `Scaffold` (with `containerColor = Color.Transparent`) inside `AuroraCanvas`. If Aurora only wraps the content Box, the topBar/bottomBar slots fall back to the Scaffold colour and a visible horizontal seam/band appears behind the header and nav pill. Never paint an opaque `background(DarkBg)` on the topBar/bottomBar containers themselves — that recreates the band.
- **Aurora gradients must not terminate in flat `DarkBg`**: end the vertical gradient in a dim tint (e.g. `color2.copy(alpha = 0.55f)`) and keep the radial gradient from fading to `Color.Transparent` (use a low-alpha tint instead, radius ~1600f) — otherwise the bottom of the screen dies into a flat black zone that reads as a separate band.
- **Dark Theme Edge-to-Edge / White background bleed pitfall**:
  - `Scaffold` default `containerColor` in Material 3 is light unless explicitly set to `containerColor = DarkBg`.
  - Android system bars and window background must be dark/transparent: set `<style name="Theme.IScaner" parent="@android:style/Theme.Material.NoActionBar">` with `<item name="android:windowBackground">#0B1014</item>`, `<item name="android:colorBackground">#0B1014</item>`, and `<item name="android:navigationBarColor">#00000000</item>` in `res/values/styles.xml`, and point `AndroidManifest.xml` to `@style/Theme.IScaner`.
  - Check for legacy hardcoded gradients in `MainActivity.kt` (e.g. `Color(0xFFF4F6FA)`) which bleed behind `Scaffold` or in the corners of floating bars.

## Bottom nav bar (current spec, user-approved)
- **Full-width bar attached to the screen edges** (NOT a floating pill with side margins — the user rejected the pill-with-tile design). Rounded TOP corners only (~20dp), charcoal semi-transparent vertical gradient (`0x1A1A1A` → `0x141414`) + hairline border `0x26FFFFFF`; aurora/content shows through.
- Items: icon 24dp directly above label 11sp — **NO tile/box behind the icon**; the user rejected icon-in-box designs twice.
- Selected tab is colour-only: icon + label in AccentOrange, unselected TextSecondary. No background highlight, no underline.
- Row laid out with `Arrangement.SpaceEvenly`; first item is the drawer "Menu" hamburger. `NavTab.FLASH` is titled "Tuning" and sits in the bottom bar; the Info ECU tab was removed (merged into the Device screen).
- Do the frosted-glass background in a separate Box layer behind the icon Row — never apply a blur/graphicsLayer to the Row itself or the icons blur too.
- User reads small targets as a defect — keep these sizes on any rework.

## Build procedure
1. `flutter analyze` in the project — must report 0 errors (1 pre-existing unused-import warning in test/ is ignorable).
2. `flutter build apk --release` (builds via Gradle; ~3-6 min).
3. Verify: `/data/home/android-sdk/build-tools/<ver>/apksigner verify app/build/outputs/flutter-apk/app-release.apk`.
4. Copy to a fresh filename that encodes the version, e.g. `PATH-TO-WORKSPACE/iscan-tije-flutter-v3.apk`, then deliver (see "Delivering large APKs").

## Delivering large APKs
- `MEDIA:` delivery over Telegram fails for APKs above ~50 MB (the 62 MB native build was rejected — the user saw no file). Telegram document uploads also cap ~20 MB for inbound files the user sends. When a delivery fails, do not retry `MEDIA:` — go straight to the tunnel link.
- For large APKs, serve over the existing cloudflared tunnel instead:
  1. `mkdir -p PATH-TO-WORKSPACE/apk_share && cp <apk> PATH-TO-WORKSPACE/apk_share/`
  2. Start a file server as a BACKGROUND terminal (`python3 -m http.server 8777` in that dir) — a foreground run is refused as a long-lived process. Keep the copy in `apk_share` under ONE stable filename (`iscanner-aurora-ux.apk`) and overwrite it each build, so the tunnel link always serves the latest; verify the overwrite landed with `md5sum` on both copies (a stale duplicate under a different name has caused a stale download).
  3. `sudo python3 /root/add_subdomain.py apkdl DOMAIN-NENDI-MY-ID 8777` — adds DNS + tunnel ingress for `apkdl.DOMAIN-NENDI-MY-ID` (already registered; rerun only if ingress is missing).
  4. Verify before giving the link: `curl -s -o /dev/null -w "%{http_code}" --max-time 30 https://apkdl.DOMAIN-NENDI-MY-ID/<apk> -r 0-1000000` must return 206/200.
  5. Give the user the plain HTTPS link; they download and install from the browser (allow unknown sources).
- APK size is dominated by `core/src/main/assets` (~106 MB source: flashpro_maps ~74 MB = 162 decoded/decrypted ECU dumps, analist_ecu_maps ~32 MB = 154 ANALIST bins; code+dex only ~12 MB). When the user asks why the APK is big, explain this breakdown and offer a lite variant (~12 MB, strip map assets — Flash/Remap/MapEditor lose their reference data) versus keeping the full build; default recommendation is keep the full build unless download size is a real problem.

## Header text legibility
User found the header hard to read: subtitle "Honda PGM-FI K-Line" must be `TextPrimary` white, 14sp semibold — not a muted secondary colour. Keep title ≥20sp black weight. Muted greys are for metadata rows, never the connection subtitle the user reads first.

## Compose layout pitfalls (MapEditor class)
- Never nest `LazyColumn` inside a `Column` that has `verticalScroll` — the lazy list gets unbounded height constraints and the screen crashes on open. Give the lazy child `Modifier.weight(1f)` inside a height-bounded parent instead.
- Per-row `horizontalScroll(rememberScrollState())` inside a `LazyColumn` scrolls each row independently AND the lazy column swallows horizontal gestures (a swipe over the grid does nothing). Use ONE shared `val hScroll = rememberScrollState()` passed to the header row and every data row so they scroll in lockstep and the gesture reaches the rows.
- `androidx.compose.ui.graphics.RenderEffect` in this project's Compose version has no `createBlurEffect` (that signature belongs to `android.graphics.RenderEffect`, a type mismatch for `Modifier.graphicsLayer {}`). Real backdrop blur is unavailable — build the frosted-glass look from a translucent vertical gradient + hairline border + shadow, with icons in a separate sharp layer.
- Scrollable screens need a tall bottom Spacer (~80–120dp) so the last card is not covered by the bottom nav.
- The navigation drawer sheet must itself be scrollable: with 9+ `SidebarItem`s the last items (e.g. Log Komunikasi) sit below the viewport and cannot be tapped or screenshotted. Wrap the drawer `Column` in `verticalScroll(rememberScrollState())` whenever items are added.

## On-device UI testing (redroid on the VM-ANDROID VM)
The main sandbox has no KVM and the stock emulator cannot run (x86_64 images require KVM; ARM images are rejected cross-arch by modern emulator builds). Real UI testing happens on the companion VM `VM-ANDROID` (SSH `ssh -p 2222 SSH-KEY-REDACTED@ssh.instabox.sh`), which runs redroid Android 14 in docker (container `VM-ANDROID`, adb on 127.0.0.1:5555, binderfs mounted — no KVM needed):
1. Tunnel: `ssh -o StrictHostKeyChecking=no -f -N -L 5555:127.0.0.1:5555 -p 2222 ibssh_REDACTED@ssh.instabox.sh` — re-establish whenever adb reports `offline` or `connection refused`; the tunnel dies between sessions.
2. `adb connect 127.0.0.1:5555`; `adb devices` must show `device`.
3. Install: `adb install -r -t <apk>` — a 62 MB install takes minutes; run it with background=true, a foreground call times out and the install silently never lands. MUCH faster: push the file to the VM host with `scp -P 2222 <apk> user@ssh.instabox.sh:/tmp/x.apk`, `sudo docker cp /tmp/x.apk VM-ANDROID:/data/local/tmp/x.apk`, then `adb shell pm install -r -t /data/local/tmp/x.apk` — the 62 MB transfer no longer crawls through the SSH adb tunnel. Kill a stalled install by its session id before retrying this route.
4. Verify the install replaced the old build (`dumpsys package ... | grep lastUpdateTime` + compare md5 of the installed `base.apk` vs the new file) — a timed-out install leaves the old build in place and every "the fix didn't work" observation is then false.
5. Launch with an explicit component: `adb shell am start -n id.nendi.iscaner/id.nendi.iscan.MainActivity` — `monkey -p <pkg>` fails with "No activities found". After a reinstall run `am force-stop` first or the old process resumes on top.
5b. Debug and release builds have different signatures: `pm install -r` a debug APK over an installed release fails with `INSTALL_FAILED_UPDATE_INCOMPATIBLE`. `pm uninstall id.nendi.iscaner` before switching build types (and remember the app loses its data).
6. Drive UI: `uiautomator dump` then grep the XML for `text=`/`content-desc=` with `bounds="[x1,y1][x2,y2]"` to get exact tap coordinates; `input tap`/`input swipe`; screenshot via `adb exec-out screencap -p`. Verify a scroll actually moved with a PIL pixel-diff of before/after screenshots (`ImageChops.difference(...)` changed-pixel count) — a static screenshot fed to vision analysis cannot confirm motion, and taps/swipes guessed from a screenshot description routinely miss (a swipe must land inside the scrollable region's bounds).
7. Crash check after every interaction: `adb shell logcat -d | grep -E 'FATAL EXCEPTION|AndroidRuntime'`.

## Pitfalls
- Stale install is the #1 false bug report: bump versionCode + put the version where the user can see it, use a NEW apk filename each delivery, and tell the user to uninstall the old app first before reworking any UI.
- `write_file` refuses to overwrite files not fully read this task — `read_file` first, then `patch` for targeted edits.
- Kotlin plugin files live under nested package dirs; `cp` into `.../kotlin/id/nendi/iscan/ui/` fails if the dir doesn't exist — mkdir -p first.
- Main sandbox has no KVM and the emulator cannot run (see "On-device UI testing" for the redroid alternative); without that VM, hand the APK to the user for real-device testing.

## Antislop audit (v8, 2026-11-24) — design rules now enforced
After the antislop AFTER-mode audit (report: `PATH-TO-WORKSPACE/iscan_native/anti-slop/audit-001-2026-11-24.md`), these rules are locked in — keep them on any rework:
- **No fake data visuals**: RpmBarView has a `hasData` flag; when disconnected the segments render FLAT and neutral (#2A2525) — never draw the rising profile without real ECU data (R-38).
- **Empty-state consistency**: every no-data value is `--` (tachometer included), never `0`; tachometer value uses TextPrimary/Neutral, not accent colour.
- **Contrast (R-25)**: `TextSecondary` = #A8A19E, `TextMuted` = #8D8785, `Neutral` = #A8A19E, `NeonRed` = #FF6B6E, `NeonGreen` = #3DDC9A, `AccentOrangeText` = #FF7A50 for small text on dark — all ≥ 4.5:1 over charcoal. Never reintroduce darker greys for instructions or status text; values are the HIGHEST-contrast element in a sensor card.
- **Status dot semantics**: IDLE/dead = red dot, live = green dot, pending = amber. Never a decorative grey dot.
- **No redundant signals**: adapter card has NO status badge (heading says it); border only when state is active (green) or error (red), transparent otherwise. One state, one signal.
- **Monospace only for data values**, never for status sentences; section eyebrows use AccentOrangeText and form a real stepper (LANGKAH 1 · KONEKSI → LANGKAH 2 · DATA LIVE).
- **Empty states carry an inline CTA** (e.g. "Hubungkan Adapter" button inside the ECU empty card) and disabled buttons get a written reason line below them.
- **DTC has 3 distinct hint variants**: not-connected (white text), no-codes (green "Sistem normal"), error (red). Never render them identically.
- **Tuning tab icon = Bootstrap Wrench**, not lightning.
- Aurora glow alphas are dimmed (≤0.07) so text contrast holds — do not brighten them back.
- Sensor labels spell out acronyms: ECT (Suhu Coolant), IAT (Suhu Udara Masuk), O2 (Sensor Oksigen), STF (Short Term Fuel), COR (Compensasi O2).

## BIN/Map decoding — per-ECM profile addresses (XDF equivalent), user-critical
- **NEVER use static hex offsets (0x10/0x4C/0x7C) for all BIN files** — each ECM family stores tables at different addresses. Two layouts exist: `standard` (konversrpm=1.0, axis near end of file) and `R8C-legacy` (konversrpm=3.64086, axis at file start, no IAP axis).
- The per-ECM address table IS `core/src/main/assets/flashpro_profiles_full.json` (fields rpmh/tpsh/iaph/feul1-3/ig1-4/limit1-7/konversrpm/limiterStride per ecmId) — this is the project's XDF equivalent. `BinMapParser` loads it, indexes by ECM ID extracted from the BIN filename (`*_01037B0F01.bin`), and parses with those offsets. Files without a profile are skipped, never guessed.
- `flashpro_maps/DECODED/*.json` were REGENERATED (2026-11-24) from BIN/DECRYPTED sources using profile offsets — 293 files, sanity: fuel cells >12000µs only in the last (full-throttle) column. The old decoder read odd rows at wrong strides producing 20-56ms garbage; if grid corruption reappears, suspect the decode step, not the app.
- ECM ID inside a DECODED json can be wrong (was 'UNKNOWN (profil N01 dipakai)', '0104110F01' vs filename F11) — the FILENAME's ECM token is the source of truth; fix data files, don't add fallbacks in code.
- Map list dedupes by ECM ID (DECODED wins over raw BIN); duplicate DECODED files with identical fuel grids were deleted, differing ones renamed `-ALT`.
- When the user reports "wrong data" in a decoded table, verify the decode chain end-to-end OFFLINE first (python against the profile JSON + raw BIN: RPM axis strictly rising, fuel row in sane range) before touching any UI code — the UI was correct and the audit script below is the fast way to prove it.
- After touching profiles or DECODED data, run `scripts/verify-map-decode.py` (in this skill's scripts/, copy to the repo root and `python3` it) before building: it checks profile uniqueness, groups profiles into address families (proof offsets differ per ECM), validates every DECODED json's dimensions and filename-ECM match against its profile, and decodes sample BINs asserting a rising RPM axis + sane fuel row. A decode change is not done until this passes.

## Multi-table BIN structure (user-critical: 'parameter file bin beda-beda, isinya banyak')
- One BIN holds MANY tables, not just fuel1/ign1. Per-ECM profile (`flashpro_profiles_full.json`) lists offsets for: feul1/2/3 (uint16 ms grids, 162/139/24 ECMs), ig1/2/3/4 (uint8 deg grids, 162/103/16/16), limit1-7 (RPM pairs), iaph (uint8 kPa IAP axis), and scalar params o2/o2c/immo/mode0-4/bass/iacv/ect/iat/vss/mapp each with a mask.
- `DecodedMap.availableGrids()` returns every present 2D table; `EditableMap.tables/grids` hold them as mutable copies. Remap Studio renders one scrollable tab per table + LIMITER + PARAMETER (source-of-truth count shown in header, e.g. '35×25 · standard · 4 tabel'). Cell dialog converts via the table's divisor (fuel /1000 ms, ign /10 deg).
- DECODED json schema now includes fuel2/3, ign2/3/4, params{offset,value,mask}, rpm_divisor, axis_iap — regenerated for 156 files from BIN/DECRYPTED via profile offsets (2026-11-24). ECM ID in filename is authoritative; some DECODED files had wrong internal ecmId (fixed CBR150 F01->F11, SONIC F11->F01).
- Parameter panel is READ-ONLY with the raw value + hex address shown — editing scalar params is not allowed until hardware-verified (same safety rule as flash execution).

## FlashPro-style visuals (user requested, 2026-11-24)
- Heatmap palette is JET/rainbow (ui/theme/Heatmap.kt): navy→blue→cyan→green→yellow→orange→red by normalized value. Shared by the 2D grid AND the 3D surface so one colour always means one value. Empty cells stay dark, over-limit cells red. Text flips white on dark cells / near-black on bright ones (`heatTextColor(t)`).
- `Map3DSurface.kt` renders a 3D wireframe surface (iso projection, quad mesh + grid floor + TPS/RPM/Z labels) from the SAME grid the 2D editor uses. Remap Studio has a `3D` tab with sub-tabs to pick which table (FUEL 1/2, IGN 1...) to graph. Data is never invented.
- Pitfall: `drawText` on a Canvas with an x near the right edge throws `IllegalArgumentException: maxWidth(-N) must be >= minWidth(0)`. Always measure with `TextMeasurer.measure()` and clamp x into `0..(width - textWidth)`, y into `0..(height - 14)` before `drawText`. A 3D tab rendered fine in preview but crashed on tap until this was fixed — always click-test new tabs on redroid.
- Pitfall (Compose drag-edit on Canvas): a `mutableList` mutated in place never triggers recomposition, and keying `pointerInput` on a revision counter kills the gesture mid-drag. Pattern that works: pass `values = list.toList()` (fresh copy each recompose), use `rememberUpdatedState(values)` + `rememberUpdatedState(onChange)` captured in a `pointerInput(Unit)` `awaitEachGesture` loop reading ABSOLUTE `change.position` per event (not deltas), and bump a `mutableIntStateOf` revision in the callback only to force the Canvas redraw. Verified with pixel-diff after `adb input touchscreen swipe`.
- Point labels at the first/last data point must be inset toward the plot (first: x+4, last: x - textWidth - 10) — edge-anchored labels read as clipped even when the drawLabel clamp saves them from crashing.

## M-Pro style additions (2D graph, bulk edit, Smartkey, Features)
- `Axis2DGraph.kt`: 2D curve editor (red curve + white markers + area fill + grid) for axis breakpoints, tabs `2D RPM` / `2D TPS` in Remap Studio. Editing mutates axis via `EditableMap.setAxisValue(kind, index, value)` which coerces into `(prev+1)..(next-1)` so the axis stays strictly increasing.
- Bulk-edit toolbar above every grid tab (M-Pro "OFFSET (+/-) / JALANKAN / COMPARE"): `EditableMap.applyOffset(tableIdx, delta)` adds a display-unit delta to every non-empty cell (raw clamp 0–59999, divisor-aware), `snapshot(tableIdx)` stores a baseline and the COMPARE button diffs against it reporting changed-cell count + max delta. All in-memory only — never presents as an ECU write.
- `SmartkeyScreen.kt` is a 2-column M-Pro layout: left = ECM picker (badge SHINDENGEN/KEIHIN from `Algo`) + PIN assignment card + action buttons; right = status panel (STATUS: SIAP, 512 bytes, progress bar) + hex-input parser test + result card. BACA/RESET stay visible-but-disabled (handshake unverified); only BERSIHKAN DATA is active.
- `FeaturesScreen.kt`: feature checklist mirroring the M-PRO TUNER V6 listing, each item badged AKTIF / SEBAGIAN / TERKUNCI with a one-line honest reason. Rule: any feature list shown to the user must carry real implementation status — never copy a competitor's checklist as if all features worked.
- Every map table title must surface the definition that decoded it: `"${t.title} · ${t.unit} · XDF ${m.ecmId}"`, and the map list subtitle states "offset XDF per-ECM". The user audits decoding by checking the ECM id on screen against the file — a table shown without its definition id reads as guessed offsets.

## Typography (2026-11-25)
- App fonts are bundled in `app/src/main/res/font/`: Inter (regular/bold/black) for UI text, JetBrains Mono (regular/bold) for numeric/map/log text. `ui/theme/Type.kt` defines `AppSans` + `AppMono` and a full `Typography`; `Theme.kt` passes it to `MaterialTheme(typography=...)`. `FontFamily.Monospace` is banned — use `AppMono` so table/map/log digits get JetBrains Mono's tabular figures.
- Pitfall: raw `github.com/.../raw/master/...` links for Inter `.otf` files return HTML, not fonts (silent corruption — check with `file`). Use the Inter release zip (`releases/download/v4.1/Inter-4.1.zip`, fonts under `extras/ttf/`). JetBrains Mono raw TTF links work.

## FLASHPRO parity — codec & AutoMap (user-critical)
- **TPS axis = raw/10 (U16_DIV10)**, header label `TPS` (not `TPS°`). Do NOT convert to degrees (`v*90/max`) or percent — the user reported "Baca TPS Axis masih ngaco" twice; the DECODED `axis_tps` is already raw uint16. UI: `tpsDeg(v)` returns `(max>200 && max<=1100) ? v/10 : v`, one decimal below 10.
- **Fuel = raw/1000 ms** (MapLibrary divisor 1000.0). **Ignition**: 15 ECUs (SCOOPY/PCX/ADV160, BeAT, Click125 — ig1 offset 210634/219134) use IGNITION_255 → `(raw/255)*19.827-11.53` with unit `AFR`; all others raw/10 degrees. Detect AFR grids by `max > 300` (`MapLibrary.isAfrGrid`); MapTable carries `isAfr` + `ignDecode()`.
- **AutoMap** (`WebBridge.autoMapCell(isIgnition, useMap)`): reads live RPM/TPS-or-MAP/O2 volt → nearest cell (`findClosestIndex`) → O2 volt interpolated (`mapVoltageToValue` fuel 0-3.844V→+25..-75%, `mapVoltageToValueIg` ign 0-3V→±15%) → `newVal = init*(pct/100)+init`. Overrides stored per (row,col) in `EditableMap.autoMapOverrides`; UI highlights those cells with a green outline (`getAutoMapCells`) + CLR button; **APPLY BIN** writes overrides back into the asset `.bin` bytes at the table offset and returns base64 for flashing. Header toggle AM·TPS / AM·MAP picks the axis.
- **Multi-map**: `mapPool` in WebBridge keeps every loaded EditableMap for the session; a `mapSwitcher` dropdown appears in the editor header when >1 map is loaded (`switchMap(idx)`).
- Build pitfalls: `ctx.assets.open(...).readBytes()` returns `ByteArray` — do NOT `.toMutableList().toTypedArray()` (Array<Byte> mismatch). `mapPool` must be typed `MutableList<Pair<String, EditableMap?>>` because `loadMap` returns nullable editor. Asset-only edits can report BUILD SUCCESSFUL in ~1s without recompiling — touch the asset or use --rerun-tasks.

## Verification
- `flutter analyze` clean (Flutter path only); `apksigner verify` prints `Verifies`; delivered APK filename carries the bumped version.
- Gradle distributions under the scratch dir are pruned after 24h idle — if the gradle binary is gone, re-download per `references/kotlin-native-build.md` before building.

## Delivering over the tunnel (standing setup)
- `apkdl.DOMAIN-NENDI-MY-ID` ingress → port 8777 is registered; the file server is a background process that dies between sessions — restart it (`cd PATH-TO-WORKSPACE/apk_share && python3 -m http.server 8777` with background=true) and re-verify with curl (expect 206/200) before handing over the link.
- `sudo python3 /root/add_subdomain.py apkdl DOMAIN-NENDI-MY-ID 8777` re-registers ingress only if missing.
- Verify the served bytes match the local file (`md5sum` both copies, or a range request checking size) — a stale copy under the served filename has shipped an old build.