# Agent-workspace / orchestrator landscape

Use when the user asks "OpenBot itu apa", "aplikasi sejenis apa", "yang banyak dipakai", or names a competitor (Vibe Kanban, MausBot, Claude Squad, kero, …). Do not answer from memory: this category turns over fast and one of its leaders already shut down mid-life.

## Check before recommending (this is the whole rule)

1. `curl -s https://api.github.com/repos/<org>/<repo>` for `stargazers_count`, `license.spdx_id`, `pushed_at`, and **read the README top**. A "sunsetting" banner sits above the feature list and is easy to miss when you only skim.
2. Read the company blog/news line if it exists — a product can keep shipping community releases while its hosted features (boards, relays, mobile pairing) are already dead.
3. Check mobile support in the docs, not the marketing table: "remote access" often depends on a relay the vendor has since retired.
4. Quote adoption numbers as "per pengecekan terakhir" — never as a standing fact.

Pitfall that already cost a session: Vibe Kanban still shows 28k+ stars, two 2026 releases and an active repo, yet bloop shut down, the hosted board/issue tracker is gone, and the project page now reads "Project functionality has been retired". Star count is not liveness.

## Shapes (what the user is really choosing between)

| Shape | Examples | Fits when |
|---|---|---|
| Desktop workspace, per-agent threads + embedded browser + server mode | OpenBot (PolyForm-NC), MausBot/OpenMausBot (Apache-2.0) | Many agents, phone access, one account across several machines |
| Kanban / task board with per-task git worktree | Vibe Kanban (sunset, community), Vibe Kanban look-alikes, Agentastic, Emdash | Planning and diff review dominate; phone irrelevant |
| Terminal multiplexer for agents | Claude Squad (AGPL), kero (MIT) | User lives in tmux and does not want a GUI |
| Chat-app roster of bots | MausBot (rooms, Chief of Staff, automations, Composio apps) | Delegation across non-code jobs; bots handing work to each other |

## MausBot / OpenMausBot specifics

- Apache-2.0 apart from an `enterprise/` folder; free, bring-your-own agent subscription, data in `~/.openmausbot`.
- 16 engines including Hermes; one harness on `127.0.0.1` normalizes each provider into one event stream; bot model switchable mid-thread.
- Self-hosts on a VPS via Docker/Podman service; desktop builds for macOS/Windows/Ubuntu; **Android and iOS are sideload companions distributed through their Discord**, not the Play Store, and pair to a running host over HTTPS/Tailscale.
- Unique capability: USB Android control through a Phone Harness skill (ADB: tap, swipe, type, screenshot). No equivalent in OpenBot.

## Answering style for this user

- Lead with the axis he cares about: **does it have an Android/phone path**, then license, then self-host on his own VPS.
- Give a ranked list with star counts and one-line "fits when", not a feature dump.
- Flag dead/sunsetting projects explicitly and name live alternatives in the same breath.
- Close by offering the concrete next step (install it on the VPS, or expose an existing instance through a tunnel) instead of ending on the comparison.
