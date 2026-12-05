---
name: local-llm-gateway-maintenance
description: Use when updating OmniRoute or Bansos Router.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [omniroute, bansos, upgrades, gateway]
    related_skills: [hermes-agent]
---

# Local LLM gateway maintenance

## When to Use

- The user asks to check for, or apply, an OmniRoute update.
- The user asks to check for, or apply, a Bansos Router update.
- A gateway daemon needs a restart or its version/health verified after a change.
- The user asks which models or providers (AGY, Gemini, Claude, freepi, combos) are available in OmniRoute.
- The user asks to reorder, extend, or otherwise edit a routing combo (e.g. `anti-error`).

Two self-hosted gateways live on this sandbox. Both are long-running daemons; upgrading
means replacing files and restarting, which interrupts live requests.

| Service | CLI | Port | Install location | Supervised by |
|---|---|---|---|---|
| OmniRoute | `omniroute` | 20128 | `/usr/local/lib/node_modules/omniroute` (root-owned) | `systemctl restart omniroute.service` |
| Bansos Router | `bansos` | 17070 | `PATH-TO-BANSOS-NODE` -> symlink to `PATH-TO-BANSOS-ROUTER` | `bansos restart` |

## Always-on rules

- **Never apply an update unprompted.** Check first, report the version delta and what changed,
  then ask. Restarting drops in-flight requests.
- **Offer the two paths explicitly** when a repo checkout exists: (1) release/npm install, (2) build
  from the git repo (newer than the latest tag; catches unreleased work). The user picks by number.
- **Report in one short block**: version before->after, build result, service/port state, HTTP
  checks, then any caveats (dirty files, symlinked installs). Casual Indonesian-English, `bray`,
  no filler.
- **Never trust only one version source.** Package version, engine version, and daemon-reported
  version can disagree by design (see OmniRoute below).
- **Do not block a reversible gateway edit on a question.** For combo/provider changes that
  are one `PUT` away from being undone, take the safest reversible interpretation, apply it,
  report the new order/state and where the backup went, and offer the revert. A `clarify`
  prompt that the user does not answer inside a minute reads as stalling — they reply "cepat
  bro" and the round-trip costs more than the edit. Reserve questions for destructive or
  ambiguous-scope work (deleting a provider, changing strategy semantics).
- **Edit only the resource the user named.** Reordering one combo does not license touching its
  siblings: apply the change to the named combo, and if a sibling has the same defect, report it and
  wait rather than fixing it unasked — the revert costs a round-trip and erases trust in the edit.
- **Model availability comes from `/v1/models`, not from cached catalog files.** Provider health,
  exclusions and hidden flags are separate facts; see
  `references/inspecting-models-and-connections.md` for the read-only procedure.

## OmniRoute: check and upgrade

Main host specifics: installed via nvm node v22.23.3 at
`/root/.nvm/versions/node/v22.23.3/node_modules/omniroute` (NOT /usr/local/lib).
Plain `npm install -g` fails with EEXIST on the bin symlink — use `--force`.
After install the CLI reports the new version immediately; `systemctl restart
omniroute.service` picks it up. Verify with `omniroute update --check`
(exit 0 = latest) and `curl http://127.0.0.1:20128/api/health`.

1. Check what is installed and what the registry has:
   ```bash
   export PATH=/root/.nvm/versions/node/v22.23.3/bin:$PATH
   omniroute update --check          # prints Current version and Latest version; exit 0 = up to date
   omniroute update --changelog      # often just a placeholder URL - no real notes
   ```
   Do **not** hardcode `/usr/local/lib/node_modules/omniroute/package.json` for the version: the
   working install lives under the nvm prefix on this host. Use the CLI output, or derive the path
   from `readlink -f "$(command -v omniroute)"`.
   Also read `ps aux | grep omniroute`: the engine prints its own version, e.g. `omniroute (v16.4.2)`,
   which uses a different scheme from the npm package (`3.8.x`). Both are true; report both.
2. `omniroute update --apply` **fails with EACCES** - it runs `npm install -g` as the unprivileged
   user against the root-owned `/usr/local/lib/node_modules`. Do not retry it; go straight to:
   ```bash
   npm install -g omniroute@latest --force --include=optional --legacy-peer-deps
   systemctl restart omniroute.service
   ```
   A backup is written to `/data/home/.omniroute/backups/omniroute-<id>` before the built-in
   attempt; use it for rollback if the new build misbehaves.
3. Verify: `systemctl is-active omniroute.service`, the `ps` line for the new engine version, and
   `curl -s -o /dev/null -w '%{http_code}' http://localhost:20128/api/health` -> `200` with
   `{"status":"ok"}`. `/` -> `307` is also healthy.
   Do **not** verify via `/api/status` or `/api/version`: they answer `AUTH_001` without a key.

### Post-install executable bit (mandatory)

After `npm install -g ... --force`, check the CLI symlink target before restarting systemd. The new
`bin/omniroute.mjs` can be written mode `644`; `systemctl restart` then fails with `203/EXEC` and
"Permission denied" in an auto-restart loop even though `omniroute update --check` (run as root)
reports the new version. Fix first:
```bash
chmod +x "$(readlink -f "$(command -v omniroute)")"
systemctl restart omniroute.service
```

After a large dependency change, allow up to five minutes for the first boot: the daemon can sit in
`D` state (disk-bound native rebuild / DB load) with port 20128 already listening while
`/api/health` returns `000`. Do not roll back prematurely; wait for `200` and a settled `Sl` process.

## OmniRoute: model/provider inspection

For "cek model agy/Gemini" style requests, follow
`references/inspecting-models-and-connections.md`: decrypt a manage-scoped key in memory, call
`/v1/models`, cross-check `provider_connections` and `provider_specific_data`, then report the
requested group's model IDs compactly with any exclusion or token-expiry caveat.

## OmniRoute: editing routing combos

Combos live in the `combos` table (`id`, `name`, `data` JSON with `strategy` + ordered `models`) and are
edited over the authenticated REST API, not by writing SQLite — the daemon caches them in memory and
rewrites the row from that cache. Procedure, the cache-revert pitfall and the verification step are in
`references/editing-routing-combos.md`.

## OmniRoute: sync Hermes provider model catalog

When the user asks to "update models" for the Hermes `omniroute` provider, sync the provider's `models:` map in `~/.hermes/config.yaml` to the live `/v1/models` list. Do NOT hand-edit via `hermes config set` per model (hundreds of calls) and do NOT use `python3` with `import yaml` — the host python lacks the yaml module and `hermes`' bundled python is awkward to invoke. Use a surgical text edit:

1. Fetch the live list: `curl -s -H 'Authorization: Bearer <key>' http://127.0.0.1:20128/v1/models` → collect `data[].id` sorted.
2. In `~/.hermes/config.yaml`, find the `custom_providers:` entry with `name: omniroute` (it is a LIST, not a dict — the entry looks like `- name: omniroute` then `base_url:`, `key_env:`, `models:`). Note the line index of `models:` and the line index where the models block ends (next line at indent ≤ 4 that is a new key, or the next `- ` list item, or EOF).
3. Replace the lines between `models:` and that end with one `      <model-id>: {}` line per model id (6-space indent to match the existing block).
4. Verify: `hermes config get custom_providers` parses without error and the omniroute block shows the new count; `hermes doctor` reports config OK.

Pitfall: the omniroute provider's `key_env` is `OMNIROUTE_API_KEY` on the main host but `HERMES_CUSTOM_OMOAPICALL_WEB_ID_API_KEY` on VMs — when syncing on a VM, make sure that env var holds a valid main-host key (the `Default Key` from `/root/.hermes/.env` `OPENAI_API_KEY` on the main host, prefix `sk-02aaa2fd5`), not the `test123` passthrough (which only works for local `/v1/models` on the main host, not through the tunnel).

## Bansos Router: build from repo

The repo is `PATH-TO-BANSOS-ROUTER` (remote `USER/bansos-router`); the global
install is a symlink to it, so one build serves both.

1. Compare local to upstream:
   ```bash
cd PATH-TO-BANSOS-ROUTER
git fetch origin && git rev-list --left-right --count origin/main...HEAD   # left = behind
git log --oneline v<local>..v<remote> | head -15                           # what is coming
```
2. **Clear dirty tracked files before pulling** - `package-lock.json` is routinely modified by
   installs and blocks a fast-forward. Copy it aside first, then `git checkout -- package-lock.json`,
   so the user can be told where the backup went.
3. `git pull --ff-only origin main`, then `npm install --legacy-peer-deps`, then `npm run build`
   (build = vite UI bundle + esbuild CLI bundle into `dist/`).
4. Install into the right prefix. **`npm prefix -g` reports `/usr/local`, but the working install is
   `/data/home/.local`** - a bare `npm install -g .` hits the same EACCES wall as OmniRoute:
   ```bash
npm install -g --prefix /data/home/.local .
```
   Installing from a directory path makes the global entry a symlink to the repo, so later builds
   take effect without reinstalling. Mention that to the user.
5. `bansos restart`, then verify with `bansos status` (prints version, model count, liveness) and
   `curl -o /dev/null -w '%{http_code}' http://127.0.0.1:17070/` and `/v1/models` - both expect 200.
   `bansos` may not be on PATH in a fresh shell: `export PATH=PATH-TO-LOCAL-BIN:$PATH` first.
