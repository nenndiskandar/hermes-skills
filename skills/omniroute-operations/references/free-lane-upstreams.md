# Distinct free-lane projects — do not conflate the upstreams

Three separate projects feed this host's free models; a repo study of one says
nothing about the others:

- **dsh-our-free-model** (github.com/Ebony-Vinyl/dsh-our-free-model) — a DSH
  plugin whose free lanes are OpenCode (`opencode.ai/inference`) and Kilo
  (`api.kilo.ai/api/gateway`). It is also the canonical source for OpenCode
  client fingerprints (`src/o2a/version.js`, `src/o2a/headers.js`) — re-clone and
  copy the current version string when OpenCode probes start 403-ing. Its
  standalone gateway (`packages/standalone`, port 18900) is a separate runnable:
  see `references/our-free-model-standalone.md` (deployment currently paused).
- **freepi** (`:8787`, freepi-bridge binary) — upstream `api.freepi.ai`, OAuth
  account via free-pi-cli. Not in the dsh registry at all.
- **bansos** (`:17070`, bansos-router) — its own repo and pool.

When the user asks whether a studied repo shares an upstream with these, answer
by naming each project's actual upstream, not by pattern-matching model names.
