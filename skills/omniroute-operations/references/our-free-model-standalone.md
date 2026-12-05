# Our Free Model standalone gateway (dsh-our-free-model repo)

A local OpenAI- **and** Anthropic-compatible gateway from
`github.com/Ebony-Vinyl/dsh-our-free-model` (`packages/standalone`). **The user
paused its permanent deployment — do not wire it into OmniRoute or systemd
without an explicit go-ahead.** The recipe below is verified by live runs.

## Run and verify

```bash
# from a clone of the repo (Node ^22.19 or >=24)
node packages/standalone/cli.mjs --port 18900 --data-dir /root/our-free-model
```

- The API key is auto-generated as `forwardKey` in `<data-dir>/settings.json`;
  `/v1/models` and inference require `Authorization: Bearer <forwardKey>`.
- Endpoints: `/v1/chat/completions` (OpenAI), `/v1/messages` +
  `/v1/messages/count_tokens` (native Anthropic framing — Claude Code can point
  straight at it), `/health` (no auth), plus a web management UI whose login
  link is printed once at startup.
- Catalog ≈27 free ids (`big-pickle`, `deepseek-v4.1-flash-free`,
  `nemotron-3.5-*-free`, `hy4-flash-free`, `tidepool-alpha-free`,
  `kilo-auto/free`, ...).
- One instance per data dir (`service.lock`); remove a stale lock only after
  confirming the old PID is gone.

## Lane behaviour (probed from mainhost)

- **Kilo lane works keyless** — `kilo-auto/free` answered 200 through the
  gateway. This duplicates the direct `kilo/*` provider already wired into
  OmniRoute via kilo-bridge, so the gateway only adds value for the OpenCode
  lane or the Anthropic `/v1/messages` surface.
- **OpenCode lane shares the host's per-IP daily free bucket** — when the bare
  probe (`Bearer public` + v2 headers, see `opencode-free-tier.md`) answers
  `429 FreeUsageLimitError`, every OpenCode-lane model fails here too until the
  bucket resets, and the gateway additionally opens a ~30 min local cooldown on
  the lane that must be lifted on its settings page.
