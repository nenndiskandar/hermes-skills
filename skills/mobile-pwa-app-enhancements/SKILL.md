---
name: mobile-pwa-app-enhancements
description: Use when building mobile PWAs with fixed viewports.
---

# Mobile PWA & App Enhancements

## Core Guidelines
- **Viewport Constraints:** Enforce `maximum-scale=1.0, user-scalable=no` in the viewport meta tag for fixed-layout PWA/audio apps to prevent accidental zooming that breaks player shells.
- **Global Navigation Bar:** On mobile portrait viewports, ensure navigation bars (e.g. `NavBar`) are positioned fixed at the bottom viewport layer outside left/right swipeable scroll panels so they remain visible even during player or active audio playback views.
- **Back-Button Trap (Anti-Exit):** Intercept `popstate` and maintain an active history stack (`history.pushState`) to prevent the device back button from accidentally exiting the PWA app, redirecting back to the home/search root safely instead.
- **Install Entry Point:** Put an install control next to the Settings control (header on phones, rail footer on desktop), not only in a settings sub-page; hide it when `isStandalone()` so the installed app never shows an install affordance. Treat the in-app control as the primary install path — Chrome's address-bar install icon is browser-controlled (hidden after a dismiss, on some versions, and until usage heuristics pass), so instructions that only point at it leave desktop users stuck.
- **Install Offer:** Offer the install dialog once per browser (delay ~6s, flag it in `localStorage`, skip on the `appinstalled` event and inside the desktop/Electron build) — a silent install path means most users never install.

## Install Prompt Plumbing

Small module (`lib/pwa.ts`) + dialog component; keeps `beforeinstallprompt` out of component state so any surface can open it.

```ts
// lib/pwa.ts
let deferred: (Event & { prompt(): Promise<void>; userChoice: Promise<{outcome:string}> }) | null = null;
const listeners = new Set<() => void>();
const standalone = () =>
  window.matchMedia("(display-mode: standalone)").matches ||
  (window.navigator as { standalone?: boolean }).standalone === true;
export const isStandalone = standalone;
export const canInstall = () => deferred !== null;
export async function promptInstall(): Promise<boolean> {
  if (!deferred) return false;
  const p = deferred; deferred = null;                 // one-shot: the event cannot be reused
  await p.prompt();
  return (await p.userChoice).outcome === "accepted";
}
export function onInstallAvailabilityChange(fn: () => void) { listeners.add(fn); return () => listeners.delete(fn); }

if (!desktop) {
  window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); deferred = e; listeners.forEach((f) => f()); });
  window.addEventListener("appinstalled", () => { deferred = null; listeners.forEach((f) => f()); });
}
```

Dialog behaviour: if `canInstall()` → accent button firing `promptInstall()`; else → the manual steps for the DETECTED platform only — iOS via UA (`/iPad|iPhone|iPod/`, or MacIntel + `maxTouchPoints > 1`) gets `Share → Add to Home Screen`, Android gets the Chrome ⋮ menu → "Install app", desktop gets the address-bar icon; if `isStandalone()` → an "already installed" line with no button. A combined "On iPhone… On Android…" paragraph reads as a bug on the device it doesn't apply to. Register the dialog once near the app root alongside the other global modals.

**Pitfalls**
- Do NOT gate the install button on `canInstall()` alone: `beforeinstallprompt` never fires on iOS Safari, so the control disappears exactly where users most need the share-sheet instructions. Gate the *button* on `!isStandalone()` and let the dialog branch between native prompt and manual steps.
- `beforeinstallprompt` can fire after first paint — subscribe via the listener instead of reading the availability once at module init, or the button stays hidden until a reload.
- The reverse is worse on Android: Chrome commonly fires `beforeinstallprompt` BEFORE the app bundle has run and never replays it, so the bundle-side listener misses it and the native prompt path never arms. Catch the event in a plain inline script in `index.html`, stash it on `window`, and have the module adopt that stashed event (and mirror `appinstalled` through the same channel).
- The prompt event is single-use (`deferred = null` before awaiting `prompt()`); a second click with a stale reference throws or silently no-ops.
- The one-time offer flag must be keyed per browser (`localStorage`), not per session, or the dialog reappears on every visit and reads as nagging.

## Install size on the button

Users decide on a download they can size. Measure the **precache set** (what an install actually downloads), not `dist/`
— the service worker already excludes runtime-cached media (artwork, streams), so reading its generated manifest is both
cheaper and more honest than summing the output directory.

Keep the number out of the source: emit a placeholder constant, then replace it in the built assets at the end of the build.

```ts
// src/lib/pwa.ts — empty in dev, filled by the build
export const INSTALL_SIZE_MB = (
  () => { const RAW = `__APP_SIZE__`; return RAW.startsWith("__") ? "" : RAW; }
)();

// label: t.dialogs.installWithSize(INSTALL_SIZE_MB) when set, else the plain "Install"
// i18n:   installWithSize: (size) => `Install · ${size} MB`
```

```ts
// vite.config.ts plugin: sum the precached files the service worker lists, then inject
function appSize(): Plugin {
  const PLACEHOLDER = "__APP_SIZE__";
  return {
    name: "app-size", apply: "build", enforce: "post",
    closeBundle: { order: "post", sequential: true, handler() {
      const dist = "dist";
      let urls: string[];
      try { urls = [...readFileSync(join(dist, "sw.js"), "utf8").matchAll(/url:"([^"]+)"/g)].map((m) => m[1]!); }
      catch { return; }                                   // no service worker (native build)
      let bytes = 0;
      for (const u of urls) { try { bytes += statSync(join(dist, u)).size; } catch { /* runtime-generated */ } }
      const mb = Math.max(0.1, bytes / 1_000_000).toFixed(1);
      for (const name of readdirSync(join(dist, "assets"))) {
        const f = join(dist, "assets", name);
        const code = readFileSync(f, "utf8");
        if (code.includes(PLACEHOLDER)) writeFileSync(f, code.replaceAll(PLACEHOLDER, mb));
      }
    } },
  };
}
```

**Pitfalls**
- A build plugin that reads `dist/sw.js` must run **after** the PWA plugin writes it: register it with `enforce: "post"`
  **and** a postponed `closeBundle` (`{ order: "post", sequential: true, handler }`). Plain registration order does not
  save you — the output directory is emptied at build start, so at the plugin's turn the file is either absent or one build
  stale, `readFileSync` throws, and an early `return` leaves the placeholder unreplaced with **no error and exit 0**.
- Verify the injected **value in the emitted bundle**, not the absence of the placeholder: a constant that no live code
  references is tree-shaken away, so the replace step matches nothing and the check passes while the button shows a raw
  `__APP_SIZE__` (or nothing). Grep the built asset for the expected number (or read the minified constant), and confirm
  the label source actually reads it.
- Decimal MB with one decimal is what users and stores compare against (`bytes / 1_000_000`), not MiB — `KiB`-based math
  under-reports by ~5% and reads as a made-up number.
- Say (or imply) that the figure covers the **app shell only** when the app streams media: an audio app that downloads no
  tracks shows a sub-1 MB install, and a user who just played an hour-long mix will not believe the number otherwise.
