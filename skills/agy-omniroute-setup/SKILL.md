---
name: agy-omniroute-setup
description: Route Antigravity CLI (agy) through OmniRoute /v1beta.
version: 1.0.0
author: USER (USER), Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [agy, omniroute, antigravity, gemini]
---

# agy CLI → OmniRoute

Antigravity CLI (`agy`) speaks ONLY Gemini-native API (`/v1beta/models/:streamGenerateContent`), not OpenAI-compatible. OmniRoute serves that natively on :20128, backed by the 5 rotated `agy` OAuth accounts.

## Setup (done 2026-12-02, agy 1.5.21 at /root/.local/bin/agy)

- `~/.gemini/antigravity-cli/settings.json`: `modelProvider: "gemini"` + `customModelsConfig.customModels` with `modelName: "gemini-api://agy/<model>"` (short form — host in URL breaks path) + `permissions.allow: [command, read_file, write_file, glob, grep, edit_file]`.
- Env (already in PATH-TO-BASHRC): `GEMINI_API_KEY=test123`, `GOOGLE_GEMINI_BASE_URL=http://127.0.0.1:20128` (NO /v1beta suffix).
- Install: `curl -fsSL https://antigravity.google/cli/install.sh | bash`; update with `agy update`.

## Working models (verify before use)

- `agy/gemini-3.1-flash-lite` — ✅ only model confirmed 200 via generateContent AND streamGenerateContent.
- `agy/gemini-3.8-flash-*`, `gemini-3.1-pro-low`, `gemini-pro-agent`, `gemini-3.7-flash-tiered`, `claude-*`, `gemini-4-argon-*` — ❌ 400 "not available in active live catalog" (the /v1beta model list shows them but upstream rejects). Recheck after OmniRoute/Antigravity catalog changes.

## Usage

```bash
cd <project> && agy -p "task" --model agy-flash-lite            # headless one-shot
agy -p "..." --model agy-flash-lite --dangerously-skip-permissions  # auto-approve tools
```
Interactive TUI: just `agy` (env vars from .bashrc needed).

## Native login & account transplant

agy's native auth stores tokens in gnome-keyring (Secret Service `aliases/default`), which cannot be created or unlocked headlessly — native login needs an interactive browser session per Google account. Decrypting OmniRoute's stored agy tokens and refreshing them against agy's own embedded OAuth client WORKS; the open gap is agy's file-token-storage path/format (keyring fallback), which is not yet identified. Recipe, status of each step, and the client-cred recovery method: `references/agy-native-auth.md`. Until that gap closes, the /v1beta bridge above is the only working agy path on this host — do not promise native migration.

## Pitfalls

- agy rewrites settings.json at startup in its own format (keeps unknown keys, may reorder) — re-read before editing.
- Headless `-p` auto-denies unallowed tools with "no output produced" — add to permissions.allow or use --dangerously-skip-permissions.
- 503 "No capacity available for gemini-3.1-flash-lite" = upstream Google capacity, OmniRoute rotates accounts automatically; retry.
- Verify endpoint health: `curl -s -H "x-goog-api-key: test123" http://127.0.0.1:20128/v1beta/models | head -c 300`.

## Verification

`agy -p "say hi" --model agy-flash-lite` returns text; call_logs table (provider=agy) shows 200s from agy traffic.
