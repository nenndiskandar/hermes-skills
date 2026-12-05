# On-device WebView app verification loop (adb)

Proven sequence for verifying a WebView-based Android app build on an attached
USB device. Use it every time a build is delivered — do not hand over untested.

## 1. Install and launch

```bash
adb install -r <apk>                 # 'Success' expected; INSTALL_FAILED_UPDATE_INCOMPATIBLE → adb uninstall <pkg> first
adb logcat -c
adb shell am force-stop <pkg>
# wake ritual (phone sleeps constantly over adb):
adb shell input keyevent KEYCODE_POWER; sleep 1
adb shell input keyevent KEYCODE_POWER; sleep 1
adb shell input keyevent KEYCODE_WAKEUP; sleep 1
adb shell input swipe 540 2200 540 600 200; sleep 1
adb shell am start -n <applicationId>/<activityClass>   # class path may differ from namespace — read it from dumpsys
```

- The activity class comes from `dumpsys package <pkg>` under
  `android.intent.action.MAIN` — the applicationId and the Java namespace
  differ (e.g. package `id.nendi.iscaner`, activity `id.nendi.iscan.WebActivity`).
- If focus is stuck on `NotificationShade`, toggle power twice (lock/unlock) —
  `cmd statusbar collapse` alone often does not release it.
- Verify the installed APK is the built one: compare `md5sum` of the path from
  `adb shell pm path <pkg>` against the local artifact.

## 2. Read state via uiautomator (WebView console does NOT reach logcat)

```bash
adb shell uiautomator dump /sdcard/ui.xml >/dev/null
adb shell cat /sdcard/ui.xml | python3 -c '...extract text="..." attributes...'
```

Check for:
- the in-app error toast (`JS ERROR: ...`) — the primary runtime signal;
- content unique to the target page (page titles, button labels);
- a specific metric value (e.g. map count) that proves data loaded.

`logcat` is only a sanity check (`--pid=$(pidof <pkg>)`, no FATAL EXCEPTION =
healthy); WebView JS errors do not appear there.

## 3. Drive the UI by dumped coordinates

- Parse `bounds="[x1,y1][x2,y2]"` for the element's text and tap the center.
- Elements hidden by CSS (collapsed sidebar) dump as `bounds="[0,0][0,0]"` —
  open the toggle first, re-dump, then tap.
- Text may be concatenated with an icon glyph (`▦Remap Studio`) — match by
  substring/regex, not exact equality.
- After a nav click that auto-hides the sidebar, the OLD coordinates become
  stale: re-open the toggle, re-dump, re-extract coordinates before the next
  sidebar tap — a tap at stale bounds lands on whatever page element now sits
  there (observed: intended "Fitur Aplikasi" tap opened Seed-Key instead).
- The toggle itself toggles: two taps in a row close the sidebar again. When a
  tap misses, check the toggle glyph (`▶` hidden / `◀` open) in the dump before
  tapping again.
- After each tap: sleep 2–3s, re-dump, assert the expected page/content.

## 4. Screenshot as evidence

```bash
adb exec-out screencap -p > /tmp/ss.png
```

- A ~15 KB PNG means the screen slept mid-test — re-run the wake ritual, not a
  render-bug investigation. A real UI screenshot is 100 KB+.
- Deliver screenshots through the Telegram upload endpoint when asked ("ss"),
  never as a local path alone:
  `/root/tg-upload/kirim.sh <file.png> "caption" <thread_id>`.
- Treat `vision_analyze` findings on dark-glass screenshots as hypotheses only:
  confirm each claimed defect against the uiautomator dump before patching code
  (phantom "double-rendered title" and "missing button" reports happen; the
  dump shows the true DOM). Its layout critique (spacing, status colors, glow
  strength) is still useful — verify, then fix what is real.

## 5. Regression loop for WebView JS fixes

Before building, run the script against a DOM stub in node (faster than an
install cycle):

1. Extract the `<script>` body from `assets/web/index.html`.
2. Stub `document` (getElementById returning dummy elements),
   `window.NativeBridge` (Proxy returning `{}`-ish JSON), `$`.
3. `eval` the script; then call the page-switch function for each target page.

This catches TDZ (`Cannot access 'X' before initialization`) and
null-property errors in seconds. `node --check` alone is NOT enough — it
validates syntax only, not the TDZ/undefined-reference class.

Then build, install, and repeat step 2 on-device to confirm the fix landed in
the APK (grep the asset inside the APK for the new ordering/strings).

## 6. When the device blocks UI driving, verify the logic OFF-device

The stale-a11y-tree problem (sidebar bounds `[0,0][0,0]`, taps not firing) can
persist across several restart attempts and burn the whole session. When that
happens, stop fighting the device and verify the DATA/LOGIC layer in Python
against the real asset files instead — e.g. simulate a parser's read over each
BIN and check the values vary plausibly per model. A logic-level proof plus a
clean build is a deliverable; tell the user plainly which UI step still needs
their manual check on the phone, and run `adb shell svc power stayon true`
early in the next session (screen stays on while USB is plugged) to stop the
mid-test sleep cycle. See also `references/map-editor-data-coverage.md` for
the per-feature simulation recipes (limiter/flag coverage checks) and the
tab-structure contract for the map editor.

## Browser-side render check when adb is unavailable

When no device is attached (user's phone unplugged), render `index.html` in the local
browser-harness (CDP) instead of shipping blind:

1. `new_tab("file:///root/<repo>/app/src/main/assets/web/index.html")` + `wait_for_load()`.
2. Inject a fake `mapData`/`flagMode`/`limMode` and call the render function directly via
   `js(...)` (e.g. `drawGrid()`), then `capture_screenshot()` and inspect with vision_analyze
   or by reading the returned text.
3. This catches layout/canvas-math errors (wrong axis offsets, zero-size canvases, TDZ on
   page-open) before a build — it does NOT replace the on-device uiautomator pass for touch
   and bridge behavior. CDP quirk: `Emulation.setDeviceMetricsOverride` needs `mobile=True`
   for a realistic phone viewport; call `page_info()` before injecting state so the DOM is
   parsed and `$`-targets exist.

Hard-won details for the blocked-device path:

- `svc power stayon true` only helps while the cable is plugged; the user may
  unplug the phone mid-session (`adb devices` shows an empty list). When the
  device disappears, do NOT keep retrying adb — finish the build, deliver the
  APK through the Telegram thread, and list the manual checks the user should
  do on the phone.
- The stale-tree pattern worsens with repeated `uiautomator dump` calls:
  sidebar item text still appears in the dump but with `bounds="[0,0][0,0]"`,
  and blind taps at previously-valid coordinates do nothing. A fresh
  `force-stop` + `am start` restores valid bounds ONCE; after a few more
  dumps it degrades again. Budget one fresh restart per verification pass and
  front-load the taps right after it.
- Write multi-step adb test flows as a Python script file (helpers: `sh()`,
  `dump()`, regex extraction of `bounds`) instead of chained shell one-liners —
  a heredoc with quotes inside shell quotes gets flagged/mangled, and the
  script file is re-runnable after a re-wake without retyping.


