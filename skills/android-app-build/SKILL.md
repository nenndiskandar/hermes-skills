---
name: android-app-build
description: Use when building Android apps or APKs on this sandbox.
tags: []
related_skills: []
---

# Android App Build on This Sandbox

## When to Use
Load this skill whenever the task is to create an Android application module, build an APK, fix a Gradle/Android build, or deliver an APK to the user on this sandbox.

## Environment & Build Rules
- Set `JAVA_HOME=/data/home/.jdks/jdk-21.0.5+11` and add `bin` to `PATH`.
- Android SDK is at `/data/home/android-sdk`.
- AGP 9.x requires Gradle ≥9.3.1 (use scratch `gradle-9.6.0/bin/gradle`).
- Always sign release APKs with `apksigner` using the debug keystore and verify before delivery.

## Pitfalls & Layout Rules
- **Floating Bottom Nav Width**: When the user complains that a floating bottom nav / capsule "still spans full width", ensure items are NOT given `weight(1f)` inside a `Row` that fills the width. Give items a fixed width (e.g. `56.dp`) or wrap the `Row` with `wrapContentWidth()` and add sufficient horizontal padding so it stays a compact capsule in the center instead of stretching across the screen.
- **Stale Installs**: A screenshot showing an old layout almost always means a stale install. Bump version code, copy to a new APK filename, and tell the user to uninstall the old app first.
- **Compose Canvas**: Use `.toPx()` for dp-to-pixel conversions; `Size(Dp, Dp)` is invalid.
- **Unbounded LazyColumn**: A `LazyColumn` inside a `Column` without `weight(1f)` causes layout clipping and makes the page look "hard to open". Always give lists `Modifier.weight(1f)`.
- **Database Overlay vs Tab**: Never put a secondary view as BOTH a full-screen overlay (which traps touches and blocks other tabs) and a tab. Pick one home; tabs are preferred for main navigation.
