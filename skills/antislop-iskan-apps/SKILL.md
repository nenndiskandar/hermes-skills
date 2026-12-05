---
name: antislop-USER-apps
description: Anti-slop rules specifically for Iskan Apps (port 3008).
---
# Antislop for Iskan Apps

## Core Principle
- Strictly follow `USER-apps-pages/SKILL.md` for layout and design tokens.
- **NO EMOJI in UI**: Use SVG Lucide icons.
- **House Style**: Dark theme (`#000`), lime accent (`#c8ff00`), border/surfaces as specified.
- **Purpose-Gate**: Every visual decision must have a written purpose.
- **Accessibility**: WCAG AA contrast for all text, keyboard navigation, focus visible states.

## Workflow Pitfalls
- **SVG Stroke**: Always ensure `stroke="currentColor"` is set on SVG inline.
- **Cache**: Always append `?v=N` to CSS/JS includes when updating UI to bypass browser cache.
- **iOS Lightweight Design**: Use native Apple system font stack (`-apple-system`, `SF Pro`), true black `#000` canvas, iOS squircle icons (`#2c2c2e`), and App Store capsule GET buttons (`rgba(255,255,255,0.12)` with `#007aff` text). No heavy external webfonts (0 KB Google Fonts).
- **Global Header**: All subdomain/tool pages must share the identical global header (`✦ Iskan Apps`) with page-specific titles placed inside the content panel.
- **Grouping Rule**: Group cards into 3 categories (hosted `/`, subdomain `http`, private/no-url) separated by clean visual hairline borders (`0.5px solid rgba(255,255,255,0.12)`) without explicit text titles ("Private", "Hosted", etc.).
