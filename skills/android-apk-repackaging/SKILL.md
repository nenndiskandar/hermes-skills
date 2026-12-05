---
name: android-apk-repackaging
description: Translate and repackage third-party Android APKs.
metadata:
  hermes:
    tags: [android, apk, apktool, flutter, translate, repackage, resign]
---
# Android APK Repackaging & Translation

Modifying a third-party APK you do not have source for — translating UI strings, patching resources, re-signing — then shipping the result to the user (Telegram thread 21974 via `/root/tg-upload/kirim.sh <apk> "<desc>" 21974`).

## Tools (all present on this sandbox)

- `java -jar /root/.hermes/cache/scratch/<dir>/apktool.jar` — decode/rebuild (`apktool.jar` fetches from iBotPeaches releases; ~23MB).
- `/opt/jadx/bin/jadx` — decompile to Java for reading logic (use `--no-res` to skip resources).
- `/opt/android-sdk/build-tools/34.0.0/{apksigner,zipalign,aapt,aapt2}`.
- Debug keystore `/root/.android/debug.keystore` (pass `android`, alias `androiddebugkey`).
- `r2`/`radare2`, `rabin2`, `objdump`, `nm` for binary inspection.

## Procedure

1. **Decode**: `java -jar apktool.jar d APP.apk -o decoded -f`. Inspect `AndroidManifest.xml` (note `extractNativeLibs`, launcher activity, package), `res/values*/strings.xml` (native string resources — translate `values-in/` for Indonesian), and `lib/<abi>/*.so`.
2. **Classify the app**: native (Kotlin/Java smali) vs Flutter (`assets/flutter_assets/` + `libapp.so` AOT + `libflutter.so`) vs React Native (`index.android.bundle`). The translation technique differs per class — see references.
3. **Translate** the appropriate layer (native `strings.xml`, JS bundle, or AOT binary — see references/flutter-aot-string-patching.md).
4. **Rebuild**: `java -jar apktool.jar b decoded -o out.apk -f`. Delete any stray files first (e.g. `libapp.so.patched`) — see pitfalls.
5. **Align + sign**: `zipalign -p -f 4 out.apk aligned.apk` then `apksigner sign --ks /root/.android/debug.keystore --ks-pass pass:android --ks-key-alias androiddebugkey aligned.apk`. Verify: `apksigner verify --verbose aligned.apk` must print `Verifies`.
6. **Publish**: copy to `/root/tinyfilemanager/`, `md5sum`, send via `kirim.sh`. Report the md5.

## Pitfalls

- **"Aplikasi paket tidak valid" (invalid package) after rebuild** — two causes, both from apktool: (a) a stray file left in the tree (e.g. `libapp.so.patched`) gets bundled; delete it before `b`. (b) `extractNativeLibs="false"` in the manifest requires `.so` files STORED (uncompressed) and 4KB-aligned — apktool defaults to Deflate. Fix: add `- so` under `doNotCompress:` in `apktool.yml`, rebuild, then `zipalign -p -f 4` before signing. Verify with `unzip -v aligned.apk | grep libapp.so` shows `Stored`.
- **Sign v1-only APKs fail on modern Android** — always sign so `apksigner verify` shows v2 (and v3) true; debug-keystore v2/v3 signing is fine for sideload.
- **Do not leave the `.patched` intermediate inside the decoded tree** — write patched binaries to a scratch path, or delete before rebuild.
- **Flutter login/auth gates live in Dart AOT state, not SharedPreferences** — injecting `flutter.logged_in`/`user_accepted` prefs does NOT bypass them, and prefs injection at `MainActivity.onCreate` is doubly broken because `onCreate` is `final` in the parent (FlutterActivity subclass, obfuscated `fd`) → override = verify error = crash on launch. Injecting into `fd.onCreate` smali directly compiles and launches but still does not bypass the gate. Do not present prefs injection as a working bypass. Bypassing an AOT gate needs real reverse engineering (blutter or manual AOT xref); blutter may not support the app's Dart version (3.14 unsupported at time of writing) — check `libflutter.so` for the Dart version string first. blutter manual cmake fails when run from repo root: `CMakeLists.txt` lives in the `blutter/blutter/` subdir — run `python3 blutter.py <libdir> <outdir>` from the `blutter/` dir, or `cmake -B build` from `blutter/blutter/`. blutter also fails to compile against Dart 3.14 (`ArrayWriteBarrierStub` removed) and needs `#include <format>` (GCC 12 lacks it) + `libcapstone-dev` — treat blutter as a dead end unless the app's Dart version is older.
- **Report honestly when a step is unverified** — the user tests on their own phone; never claim a bypass/translation works without their confirmation. Ship the translate build, state what is done and what is not.
