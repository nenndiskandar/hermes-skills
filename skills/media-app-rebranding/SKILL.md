---
name: media-app-rebranding
description: Use when rebranding Android media streaming apps.
---

# Media App Rebranding Procedure

## Procedure
1. Update backend configurations and `.env` / `local.properties` with the new domain URL.
2. Replace project strings and text labels across all modules and resources.
3. Update brand assets (wordmark logos, banners, launcher icons) ensuring solid dark backgrounds (#121216) for opaque splash/launcher layers and transparent backgrounds for in-app headers.
4. Clean rebuild and sign release APKs (`./gradlew assembleRelease`).

For the sandbox build environment (JDK/SDK paths, cached Gradle distribution, Compose plugin setup, build pitfalls), see the `android-app-build` skill.
