---
name: openbot-operations
description: Use when installing or pairing an OpenBot server.
version: 1.0.0
author: USER
license: MIT
metadata:
  hermes:
    tags: [openbot, agents, electron, acp, self-hosted, qr]
    related_skills: [vps-service-deployment, hermes-agent, cloudflared-tunnel-operations]
---

# OpenBot server operations

## When to Use

- User asks how [nightly-labs/openbot](https://github.com/nightly-labs/openbot) works, or wants it installed on a VPS/home server.
- An OpenBot server needs signing in, renaming, updating, or pairing with a phone.
- User runs several VMs and wants them all reachable from one account.
- User asks how OpenBot compares to alternatives (Vibe Kanban, MausBot, Claude Squad, kero…) or which ones are widely used — see `references/agent-orchestrator-landscape.md` for the decision table and the liveness check. Star counts are not liveness: read the README banner and the vendor blog before recommending any of them.

## What it is (in one breath)

Electron desktop app that acts as a **local-first multi-agent workspace**: every agent is a real provider session (Codex, Claude Code, Grok, Gemini, OpenCode, Cursor, Cline, Kimi, Devin, Copilot, Mistral, or **Hermes Agent over ACP**) with its own workspace folder, SQLite-backed thread, FIFO queue, and an embedded browser. A Linux box with no screen runs the same app in server mode and becomes a **host** in the account's server list; phone/browser are thin clients. Source layout: `src/main` (Electron lifecycle, IPC, host server), `src/backend` (agent runtime, providers, `openbot.db`), `src/renderer` (SolidJS), `packages/contracts` (boundary types), `apps/*` + `remote/api` (account API, mobile, relays).

## Install on a headless Linux host

```bash
curl -fsSL https://raw.githubusercontent.com/nightly-labs/openbot/main/scripts/install-server.sh | sudo bash
```

Check before running: `uname -s` = Linux, `/run/systemd/system` exists, `apt-get` present. The script needs a **release build** with the `openbot-server-setup` payload; very old releases stop with "no setup file".

**Debian is supported, not just Ubuntu, and this is the part people get wrong twice:**

- The script only *warns* ("tested on Ubuntu 24.04 … the install continues") on any other apt distro — it does not refuse. Do not tell the user Debian is unsupported; read the script instead of trusting the docs line.
- Debian has no `t64` package suffix (that rename landed in Debian 13). The upstream package step falls back via `${package%t64}` — checked live on Debian 12: `libasound2`, `libgtk-3-0`, `libcurl4`, `libglib2.0-0`, `libssl3` all resolve. If a `*t64` name ever fails, install the unsuffixed twin by hand.
- On Debian 12 the shipped AppArmor profile fails to load: `AppArmor parser error … Could not open 'abi/4.0'`. That abi file only exists in newer AppArmor. **Non-fatal** — the service still starts; only that extra sandbox layer is missing. Say so plainly instead of treating the install as broken.

After install the unit is `/etc/systemd/system/openbot.service` (enabled), payload in `/opt/OpenBot`, and it runs as the **`openbot`** service user. Confirm with `openbot status` (version, account state, server state, memory, concurrent-turn limit).

## Fleet status in this lab

**OpenBot is fully uninstalled from every host — main host and all Instabox VMs — app, service user, and data included (user-ordered removal).** Any reinstall needs the installer plus a fresh login (emailed code or one-time claim); sessions are not recoverable and were not preserved.

Former install points (SSH strings live in the `vm-credentials` skill):

| Host | App server name it used |
|---|---|
| SERVER-NAME (main host) | SERVER-NAME |
| VM Utama | VM UTAMA |
| VM Nenzhxm | NENZHXM-OLD |
| VM Nendi.1996 | VM-NAME |
| VM-NAMED-USER | never installed — `VM-NAME` is VM Nendi.1996, a different VM |

- Over SSH to a VM always use `sudo openbot …`; as a normal user every subcommand answers `Run this with sudo, or as the user openbot.`, which reads like "not installed" if you only glance at it. On the main host (root, no sudo binary) run `openbot …` directly — `sudo openbot` fails there with `sudo: command not found`.
- An app server name can resemble a different VM's name (`VM-NAME` ≠ VM-NAMED-USER). Before acting on a host by name, run `hostname` over that host's own SSH key — each key authenticates to exactly one VM, and the key that answers is the host you are on, not the one the name suggests.
- Bulk update (if ever reinstalled): `ssh … 'sudo openbot update 2>&1 | tail -5'` per host, prints `Updated OpenBot from X to Y`. The running process keeps the **old** version until the unit restarts, so `openbot status` immediately after an update can still show the old number — re-check after the restart.
- Bulk update: `ssh … 'sudo openbot update 2>&1 | tail -5'` per host, prints `Updated OpenBot from X to Y`. The running process keeps the **old** version until the unit restarts, so `openbot status` immediately after an update can still show the old number — re-check after the restart.
- `openbot status` printing `Account:` + `Server: <name> (online)` means the **account** is signed in. It says nothing about agent providers — a "belum login" complaint is almost always about providers.

## Per-host provider state (codex / claude / opencode …)

`openbot status` never lists providers. Extract their last transition from the journal:

```bash
sudo journalctl -u openbot.service --since "<service start>" --no-pager \
  | grep -oE '"provider":"[a-z]+".*"to":"[a-z-]+"' \
  | grep -oE '"provider":"[a-z]+"|"to":"[a-z-]+"' | paste - - | sort -u \
  | grep -vE 'checking|not-started'
```

Typical lab result: `codex` and `claude` = `sign-in-required`, `opencode` = `available`, everything else `not-installed`. Those provider sign-ins only happen in the app UI (Connect ChatGPT / Connect Claude) — there is no CLI path, so never promise to fix it over SSH.

Sign-in evidence on disk: `/var/lib/openbot/.config/OpenBot/openbot-team-server-v2.json` holds just `version` + `activeAccountId` (a filled id = session account exists) and `/srv/openbot-hosted/keyrings/login.keyring` (~891 B) is its keyring. `403 TURN CreatePermission` and `code 1006` WebRTC lines in the journal are normal relay noise, not auth failures.

## Sign in

```bash
sudo openbot login          # email + code from the inbox
sudo openbot login --claim  # one-time claim, no email code
```

When the emailed code does not arrive for the CLI but works in the browser, do not re-debug SMTP: sign in at https://openbot.run/app first, then use **Add server → Other options → New server on another computer** and run the printed claim command (claim is single-use, 15 minutes, `sudo openbot logout` first if already signed in).

Server names are 6–32 chars: `openbot name <name>`.

## Providers live in the service user's environment

Provider CLIs are resolved from the `openbot` user's `PATH` / `~/.local/bin`, so a Hermes or Codex install owned by `root` shows up as "Hermes Agent is not installed" in the logs. That is expected, not a broken install. Fix by pointing the service at it (`OPENBOT_HERMES_PATH`, per-provider `OPENBOT_*_PATH` overrides) or by installing the CLI as the `openbot` user; managed CLIs can also be downloaded from the app's provider settings.

Inspect state with `openbot logs -f`, `journalctl -u openbot.service`, and watch for `[provider-runtime]` lines that name the missing provider.

## Running as root: refused, and broken when forced

`--user root` is **hard-refused** by `openbot-server-setup` (`[[ $SERVICE_USER != root ]] || fail "The service user is not valid."`), so the install aborts before writing anything.

Forcing it works only on paper. A drop-in with `User=root`, `HOME=/var/lib/openbot` (pointing HOME at `/root` makes the server die with "The keyring exists, but its password file is missing") and a `--no-sandbox` sed on `/opt/OpenBot/hosted/openbot-hosted-server` does start the process — but the app is **unusable**: the renderer is launched with `--enable-sandbox`, so Chromium's network service dies on spawn and loops, filling the journal with thousands of `FATAL:… Running as root without --no-sandbox` / `network_service_instance_impl` lines while `openbot status` sits on "the account server does not answer". Do not present root mode as a working configuration; state the breakage and revert.

Class rule for the recurring "why can Hermes run as root but OpenBot not" question: Electron-based orchestrators (OpenBot and similar hosted-desktop apps) refuse or break as root because of two root-hostile components — the Chromium sandbox and the gnome-keyring session store. Pure CLI agents (Hermes, OpenCode, Codex CLI) are plain Node/Python processes with file-based state and run fine as root. Answer with that architecture distinction, never with a per-app apology.

What the user actually wants in that request is the root-owned Hermes/Codex CLI visible as a provider. Solve it inside the supported user: install the CLI for the `openbot` user, or point `OPENBOT_HERMES_PATH` / `OPENBOT_*_PATH` at a binary that user can read. A wrapper inside `/root/.hermes` will not help — that tree is 0700, so the path itself must be readable by `openbot`.

Reverting: delete `/etc/systemd/system/openbot.service.d/`, drop the `--no-sandbox` flag from the launcher, then re-run the installer. `openbot uninstall` also signs the host out, so a fresh claim or emailed code is needed afterwards — say that before starting.

## Session cannot be copied between hosts

Do not try to transplant a login from one server to another by copying `openbot-team-server-v2.json`, `/srv/openbot-hosted/keyrings/*` or `keyring-password`. The session is bound to the host's own `serverId` + keypair; a copied file pair produces either "the account server does not answer" or `EACCES` / "The team host is not configured" and the app rewrites the file back to signed-out. Only two supported ways exist: the emailed code, or a one-time claim. Say this instead of experimenting on a live host.

## Pairing a phone

Two routes, cheapest first:

1. **Browser**: https://openbot.run/app — email sign-in, picks the first available host. No pairing needed, works on any phone.
2. **Native app**: `openbot mobile-connect` prints a QR (`openbot://mobile-connect?api=…&ticket=…&host=…&fingerprint=…`). The link is **single-use and expires after ~2 minutes**, so a QR quoted from an earlier turn is worthless; regenerate immediately before sending.

The terminal QR is ANSI half-block art and unreadable in chat. Render it as an image instead:

```bash
sudo openbot mobile-connect > qr.txt
python3 scripts/ansi-qr-to-png.py qr.txt openbot-qr.png
```

`scripts/ansi-qr-to-png.py` parses the ANSI stream (tracking `30`/`37` foreground so white half-blocks are not mistaken for dark modules), emits a PNG with a 4-module quiet zone, and verifies the result with `zbarimg` when available. Installing `zbar-tools` is worth it — a QR that fails to decode looks identical to a working one until the user scans it. Treating every `█` as two columns produces a ~118-module "QR" that no scanner reads: width must equal glyph columns and height 2× glyph rows.

## Control socket (scripting without the CLI)

`/run/openbot/control.sock`, owned by the service user, mode 0600, HTTP with form bodies — `curl` is enough:

```bash
curl -s --unix-socket /run/openbot/control.sock -X POST http://localhost/v1/status
curl -s --unix-socket /run/openbot/control.sock -X POST http://localhost/v1/mobile-connect
```

Routes: `status`, `login/start`, `login/verify`, `login/claim`, `name`, `mobile-connect`, `logout`. `mobile-connect` answers `qr=<base64 of the ANSI art>` plus `expires_at=<epoch ms>` — decode and render rather than screenshotting a terminal.

## Many VMs

- One account, many servers: install on each VM, all appear in the server rail; name them by role (`build-01`, `gpu-01`).
- Each host keeps its own `openbot.db`, workspaces and provider sessions — nothing is shared.
- Claims are single-use/15 min with a **20 claims per 15 min** account limit: batch large rollouts, never loop 50 VMs at once.
- Agents cannot message across hosts (teammate messaging is per server). Cross-VM work needs SSH/webhooks or Hermes-side orchestration.
- Hosted-site quota is per account, not per server; adding VMs gives no extra sites.

Bulk install recipe: loop the hosts over SSH in parallel, one log per host (`curl -fsSL …/install-server.sh -o /tmp/i.sh && sudo bash /tmp/i.sh`), then check `systemctl is-enabled openbot.service` per host. Budget ~600 MB and a few minutes per host.

`openbot name <name>` works while the host is **signed out**, so name every host right after install — otherwise each one is called `OpenBot` and the server rail shows duplicates. Names are also settable at login: `openbot login --name <name>`.

`openbot uninstall` is a logout plus service removal (data stays in `/var/lib/openbot`), so any user-switching or reinstall plan costs one re-login per host.

### Full wipe (app + service user + data) — verified sequence

```bash
# main host (root, no sudo):
openbot uninstall
# each Instabox VM:
ssh -p 2222 <key>@ssh.instabox.sh 'sudo openbot uninstall'
# then on EVERY host that had it:
userdel --remove openbot && rm -rf /srv/openbot-hosted /var/lib/openbot
```

Verify per host: `systemctl is-active openbot.service` → `inactive`; `which openbot` → nothing; `ls /var/lib/openbot /srv/openbot-hosted` → `No such file`. A `userdel: openbot mail spool not found` line is harmless — it only means there was no mail file to remove. `openbot uninstall` also signs the host out of the account, so a wiped fleet needs one fresh login per host on reinstall.

## Tell the user these two things before they commit

- License is **PolyForm Noncommercial 1.0.0** — not usable for commercial work.
- Default posture is `danger-full-access` with `approvalPolicy: never`: agents can read/write files, run commands, and drive the browser without per-action confirmation. Recommend only trusted tasks and backups.
