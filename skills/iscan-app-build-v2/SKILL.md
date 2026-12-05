---
name: iscan-app-build-v2
description: Build and restyle the iScan Flutter APK on this sandbox.
version: 0.2.0
author: USER, Hermes Agent
license: MIT
platforms: [linux]
---

# iScan App Build Skill v2

## When to Use
Load when building, updating, or fixing the iScan Flutter hybrid OBD app (`PATH-TO-WORKSPACE/iscan_flutter`).

## Hybrid Architecture Rules
- **Native Kotlin Engine**: Keep `HondaProtocolEngine`, `ScannerViewModel`, USB transport, and communication protocol wrappers in `android/app/src/main/kotlin/id/nendi/iscan/`. Do not rewrite protocol logic in Dart.
- **Flutter UI**: All screens and components (`lib/main.dart`, `lib/core/engine_bridge.dart`) use Flutter with Liquid Glass / Tije theme.
- **MethodChannel & EventChannel**: Use `id.nendi.iscan/engine` for request/response (`connect`, `disconnect`, `readDtcs`, `clearDtcs`, `identifyEcu`) and EventChannels (`live`, `session`) for streaming telemetry data.

## Hybrid Bridge Contract (Flutter UI + native Kotlin engine)
- MethodChannel `id.nendi.iscan/engine`: connect, disconnect, identifyEcu, readDtcs, clearDtcs, queryLiveDataOnce. EventChannels `id.nendi.iscan/live` (push telemetry, never poll from Dart — GC pauses break K-Line timing) and `id.nendi.iscan/session` (phase + adapter + message + log sniffer).
- Data travels as JSON (Gson). Dart side uses model classes + fromJson, never raw Maps.
- USB permission flow stays in Kotlin; result forwarded to Dart.
- `EnginePlugin` collects `vm.state` (StateFlow) in a coroutine and re-emits the full telemetry map on every update — map the native sensor key names to the UI labels in the Dart grid.
- DTC status (NO_RESPONSE / NEGATIVE_RESPONSE / EMPTY) must remain three distinct states end-to-end; do not collapse them into "empty".

## Build Workflow & Pitfalls
- **Disk Space**: The sandbox `/data` partition has limited size. Always clean up Gradle/Flutter caches and large build artifacts (`rm -rf android/.gradle build/`) if disk usage approaches 100%.
- **Gradle Version**: Match Gradle wrapper version (e.g. 8.5) to Java 21 (`JAVA_HOME=/data/home/.jdks/jdk-21.0.5+11`).
- **Native Kotlin preferred for hardware builds**: Native Kotlin + Jetpack Compose is the recommended stack for the iScan diagnostic app — ~5.6 MB baseline APK (grows to ~62 MB once ECU map/database assets are bundled) vs ~41 MB Flutter, and no MethodChannel JSON latency on the 10400 bps K-Line timing. Keep the Flutter hybrid only if an iOS target is actually needed. Native workflow lives in the `iscan-app-build` skill (its `references/kotlin-native-build.md`).
- **State Initialization**: Never populate telemetry data with dummy/mock values in `_telemetry` on startup. Keep state empty `{}` so missing/disconnected states correctly display `--`.
- **Layout Structure**: Use `Column` + `Expanded` for tab body layouts so content does not collapse to zero height above bottom navigation.
- **APK Delivery**: Bump `versionCode` and `versionName` in `build.gradle` on every build. Deliver signed APKs with unique versioned filenames (`iscan-tije-flutter-vN.apk`) and instruct the user to uninstall previous versions to avoid stale build confusion.
- **Flutter APK size**: a universal `flutter build apk --release` is 20-40 MB because it bundles arm64 + armeabi-v7a + x86_64 engines. Shrink with `--split-per-abi` (arm64-only ~8-10 MB) or `--target-platform android-arm64` for single-ABI delivery; mention this whenever the user flags the APK as too large.
