---
name: iscan-flutter-app-build
description: Build and restyle the iScan Flutter APK on this sandbox.
version: 0.1.1
author: USER, Hermes Agent
license: MIT
platforms: [linux]
---

# iScan Flutter Hybrid App Build Skill

## When to Use
Load this skill when building, testing, or updating the iScan Flutter hybrid app (`PATH-TO-WORKSPACE/iscan_flutter`) which wraps the native Kotlin OBD diagnostic engine.

## Environment
- Flutter SDK path: `export PATH="/data/home/flutter/flutter/bin:$PATH"` (Flutter 3.19.6 stable).
- Android SDK path: `/data/home/android-sdk`.
- Java home: `export JAVA_HOME=/data/home/.jdks/jdk-21.0.5+11 && export PATH=$JAVA_HOME/bin:$PATH`.

## Hybrid Architecture Rules
- UI is written in Flutter (`lib/`), while the low-level K-Line OBD engine (`HondaProtocolEngine`, `ScannerViewModel`, `usb`, `protocol`) resides in native Kotlin (`android/app/src/main/kotlin/id/nendi/iscan/`).
- Communication bridge relies on `MethodChannel` (`id.nendi.iscan/engine`) for actions (`connect`, `disconnect`, `readDtcs`, `clearDtcs`, `identifyEcu`) and `EventChannel` (`id.nendi.iscan/live`, `id.nendi.iscan/session`) for real-time telemetry streaming.
- Data sent across channels uses JSON strings (via Gson on Kotlin side, `jsonDecode` on Dart side).

## Build Procedure
1. Run `flutter analyze` — ensure 0 analysis errors.
2. Run `flutter build apk --release`.
3. Sign the APK with sandbox debug keystore:
   ```bash
   /data/home/android-sdk/build-tools/35.0.0/apksigner sign --ks /data/home/android-sdk/debug.keystore --ks-pass pass:android --ks-key-alias androiddebugkey build/app/outputs/flutter-apk/app-release.apk
   /data/home/android-sdk/build-tools/35.0.0/apksigner verify build/app/outputs/flutter-apk/app-release.apk
   ```
4. Copy to a numbered version filename (e.g. `iscan-tije-flutter-v5.apk`) and deliver via `MEDIA:` with a brief summary.
