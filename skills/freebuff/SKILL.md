---
name: freebuff
description: "Use when running, logging in, or upgrading the Freebuff CLI."
version: 1.0.0
author: Hermes Agent + USER
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [freebuff, codebuff, cli, coding-agent, upgrade]
    related_skills: [omniroute-operations]
---

# Freebuff CLI

Freebuff (Codebuff's free coding agent) ships as an npm **wrapper** that downloads a ~50 MB standalone binary on first run. Two different version numbers exist and they drift apart: the wrapper version from npm, and the binary version actually running. Almost every "out of date" or "won't start" report comes from that gap.

For Freebuff as an OmniRoute *provider* (authToken, country gate, `fb/*` models) see `omniroute-operations`; this skill is the CLI itself.

## When to Use

Any codebuff/freebuff CLI work on this host: launching a session, checking why it will not start, `410 This version of Freebuff is out of date`, an upgrade that `npm install -g` claims is unnecessary, a binary/wrapper version mismatch, or driving it to prove a fix landed.

## Layout

```
$NVM/.../lib/node_modules/freebuff/     wrapper: index.js + launcher.js (update logic) + http.js
/root/.config/manicode/freebuff         the real binary (what actually runs)
/root/.config/manicode/tree-sitter.wasm sibling asset, must match the binary's release
/root/.config/manicode/freebuff-metadata.json   {"version": "<bin version>", "target": "linux-x64[-baseline]"}
/root/.config/manicode/credentials.json         default.authToken (36-char UUID)
/root/.config/manicode/cpu-features.json        AVX2 verdict + evidence, written by launcher
/root/.config/manicode/settings.json, analytics-id.json, projects/
```

`npm ls -g` only reports the wrapper. `freebuff --version` reports the binary. When they disagree, the binary is what the server judges. Read `launcher.js` when the update path misbehaves — it decides everything below.

## Login (fresh host or rotated token)

There is no password form: `freebuff.com/login` offers Google / Apple / GitHub / email magic-link only, so the agent cannot complete the sign-in — the user must open the URL. `freebuff login` prints one and then blocks, so run it in the background and paste the link back to the user:

```bash
export PATH=/root/.nvm/versions/node/v22.23.3/bin:$PATH
freebuff login                     # background; prints freebuff.com/login?auth_code=…&cli_flow=…
# user signs in, then:
python3 -c "import json;print(json.load(open('/root/.config/manicode/credentials.json'))['default']['authToken'])"
```

The command exits by itself once the browser flow completes and writes `~/.config/manicode/credentials.json` (`default.authToken`, a 36-char UUID, plus id/name/email). Confirm success from the log tail (`✓ Logged in as <name>`) rather than from the user's word alone. A token can go stale — a later `401/403` or `session_superseded` means run this flow again; do not try to mint one by replaying the REST handshake.

## Run and Verify

`--version` and `--help` never start a session and cost no quota; the **first message** does. Drive the TUI over a PTY, no tmux needed:

```python
terminal(command="export PATH=/root/.nvm/versions/node/v22.23.3/bin:$PATH; cd /root && freebuff --cwd <dir> --trust-agents",
         background=True, pty=True)          # returns session_id
process_manage(action="write", session_id=S, data="reply with exactly: OK")
process_manage(action="submit", session_id=S, data="")   # Enter
# wait ~20-25s, then
process_manage(action="log", session_id=S, limit=2)
process_manage(action="kill", session_id=S)
```

The TUI is a full-screen redraw: `log` returns one enormous line with escape noise. Do not paste it back to the user — extract the reply and the status bar (`<model> Fast · ~/dir`, `N/5 hours remaining`) and report those.

## Upgrade When npm Lags (the `410` fix)

Symptom: `[410] This version of Freebuff is out of date. Update to the latest version to keep coding`, while `freebuff --version` and `npm view freebuff version` print the same number.

Cause: `launcher.js` resolves updates from the **npm registry** only. The release CDN (`codebuff.com/api/releases/download/<version>/`) publishes builds before npm's `latest` moves, so the launcher never sees the build the server requires — and `npm install -g freebuff@latest` answers "already up to date" and changes nothing.

1. Compare npm against the CDN. `freebuff.com` serves no release assets at all; only `codebuff.com` does.
   ```bash
   export PATH=/root/.nvm/versions/node/v22.23.3/bin:$PATH
   npm view freebuff dist-tags --json
   for v in 0.2.30 0.2.31 0.2.32 0.2.33; do
     printf '%s ' "$v"; curl -sI -o /dev/null -w '%{http_code}\n' \
       https://codebuff.com/api/releases/download/$v/freebuff-linux-x64-baseline.tar.gz
   done
   ```
2. Download the highest version that returns 200 (baseline build on any CPU without AVX2 — check `cpu-features.json` first; the AVX2 build crash-loops there), extract, back up, install:
   ```bash
   cd /tmp && curl -sSL -o fb.tar.gz \
     https://codebuff.com/api/releases/download/<VER>/freebuff-linux-x64-baseline.tar.gz
   tar -tzf fb.tar.gz     # expect: freebuff, tree-sitter.wasm
   tar -xzf fb.tar.gz
   cp -a /root/.config/manicode/freebuff{,.bak}
   cp -a /root/.config/manicode/freebuff-metadata.json{,.bak}
   install -m 755 freebuff /root/.config/manicode/freebuff
   install -m 644 tree-sitter.wasm /root/.config/manicode/tree-sitter.wasm
   printf '{"version": "<VER>", "target": "linux-x64-baseline"}\n' \
     > /root/.config/manicode/freebuff-metadata.json
   ```
3. Verify in two layers: `freebuff --version` both direct and through the wrapper, then one real prompt in a PTY. The version banner alone does not prove the 410 is gone — only a server round trip does.

Preserve the `target` the machine already uses. Writing `linux-x64` metadata on a no-AVX2 box makes the launcher hand out a binary that dies with SIGILL on every launch.

A hand-installed binary *newer* than the npm wrapper is stable, not a hack that gets clobbered: `ensureBinaryReady()` only downloads when the installed binary is null or older than `wrapperVersion`, and the background updater compares the same way — so a CDN build ahead of npm is kept and never rolled back by a later `npm install -g`. The inverse matters too: hand-install the binary **and** rewrite `freebuff-metadata.json`, because `getCurrentVersion()` reads the metadata (and checks the binary exists) rather than asking the file.

## The Version Gate Is Not a Header Check

A non-CLI caller cannot satisfy `freebuff_update_required` by imitating the CLI. The REST handshake splits cleanly: `POST /api/v1/freebuff/session` → 200 with `instanceId`, `POST /api/v1/agent-runs {action:"START", agentId:"base2-free-…"}` → 200 with `runId`, then `POST /api/v1/chat/completions` → `410 {"error":"freebuff_update_required"}`. Supplying `User-Agent: codebuff/<version> (linux-x64)`, `x-freebuff-client: cli` (or `cli:<version>`), `x-freebuff-client-version: <version>`, `x-freebuff-env`, `x-freebuff-multi-session`, `x-freebuff-purchase-continuity`, `x-freebuff-catalog-protocol`, and a full `codebuff_metadata {run_id, cost_mode, client_id, freebuff_instance_id}` body changes nothing — every combination still 410s.

So when a gateway/third-party client fails while the CLI works, the local upgrade is already done and the remaining gap is the binary's own handshake. Options: capture the binary's real request (local CA + `/etc/hosts` → loopback TLS proxy that logs headers/body), or keep using the CLI and drop the provider path. Do not iterate on guessed headers — that consumes a session's patience and changes nothing.

**A third-party bridge in front does not close that gap either.** `freebuff2api` (npm, `engines: bun` — needs `npm i -g bun` first because the bin shebang is `#!/usr/bin/env bun`; defaults to `127.0.0.1:8787`; reads `~/.config/manicode/credentials.json` automatically or `FREEBUFF_TOKEN`) serves a healthy `/v1/models` and then answers the first chat with `503` wrapping `HTTP 410 freebuff_update_required` — the same split as the raw calls (session 200, agent-runs 200, chat 410). So "put an OpenAI-compatible proxy in front of Freebuff" is not a fix to reach for; before wiring any such proxy into a gateway, send it one real chat completion and read the body, not just the model list.

**Every public bridge sits behind the same gate — survey them, do not clone them one at a time.** `pingmike2/freebuff2api-wokers` (most-starred; its commits are model-list refreshes), `wintopic/FreeBuff2API`, `IMROVOID/Freebuff2API`, `Quorinex/Freebuff2API` and `0xgetz/freebuff-9router` (the only one wired to a gateway — 9router — and the stalest) all speak the legacy handshake. Running the most-starred one directly (clone, `npm i`, `FREEBUFF_TOKEN=<authToken> PORT=8899 node server.js`) gives `/v1/models` → 60 ids and then, on every chat, its own log line: `ModelUnavailableError: model unavailable upstream (paused/withdrawn): … {"error":"freebuff_update_required"}`. That "model unavailable" wording is the wrapper's label for the 410, not a model problem — retrying other ids just burns the turn. Code search for the attestation headers (`x-freebuff-device-sig`, `x-freebuff-client-version`, `/freebuff/device-keys`) returns nothing, so no repository replays the current handshake.

**The catalog moved to opaque handles.** `GET /api/v1/freebuff/models` with `x-freebuff-catalog-protocol: 1` returns `{protocol:1, version:"v0.g1.<n>.limited.<n>", rows:[{key:"m-…", handle:"fbm1.…", displayName, access:"open"|"locked", premium, legacyDigests}]}`. Legacy ids (`deepseek/deepseek-v4-flash`) are no longer the currency; the `handle` is. Sending the handle, the `key`, or the legacy id in the chat body — with the catalog headers set — still ends in 410, so the handle is necessary but not sufficient: the remaining layer is client attestation, and only the signed binary has it.

## Quota Discipline

Freebuff sessions are metered in hours (`N/5 hours remaining`) and this host runs on metered kuota. One short prompt proves a fix; every extra turn burns a session minute. Kill the PTY session when the test is done. Do not start a multi-turn Freebuff task without the user asking for one.

## Pitfalls

- `npm install -g freebuff@latest` is the wrong reflex for a 410 — it is a no-op whenever npm's `latest` has not caught up with the CDN. Probe the CDN before concluding anything.
- Three different bodies wear a 410: `freebuff_update_required` (version gate — the caller is older than the server minimum), a plain upstream 410 after a session that reported `countryCode:"ID"`, and `session_superseded`. Read the body before naming a cause.
- `countryCode:"ID"` / `countryBlockReason:"country_not_allowed"` in the session payload is **not** proof of a block: the 0.2.32 CLI answers prompts from this host while the payload still reports it. Prove or disprove egress with one real chat call, never from the session field alone.
- The metadata file is the launcher's source of truth. Editing the binary without rewriting `freebuff-metadata.json` leaves the launcher thinking the old version is installed, and it will re-download or “repair” over the hand-placed build.
- `tree-sitter.wasm` must come from the same release as the binary; the CLI loads it at startup and a mismatched/missing file looks like a crash, not an upgrade error.
- Killing the wrapper mid-download leaves staging dirs under `~/.config/manicode/.freebuff-download-temp*`; the next launch adopts or removes them, so do not hand-edit binaries while one exists unless the launcher is stopped.
- Freebuff replies can carry upstream promo lines (`@panel_api_bot` etc.) injected by the provider — not a config problem, do not chase it.
- `POST /api/v1/freebuff/session` answers `409` while a session is already live — one global session per account. Kill the PTY CLI before probing the REST path, or the 409 reads as a dead token.
