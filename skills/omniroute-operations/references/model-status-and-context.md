# Model status, context length & cooldowns

Reference for answering "model aktif apa", "kenapa context-nya bukan 1 jt", and "cek cooldown" questions.

## "Model aktif apa?" — verify what actually served

- Source of truth is `call_logs` in SQLite, not config.yaml (`model: freepi` only names the combo; the resolved model is invisible there):
  ```sql
  SELECT timestamp, requested_model, model, combo_name, status, tokens_in, tokens_out
  FROM call_logs ORDER BY timestamp DESC LIMIT 5;
  ```
  `requested_model` shows the combo/prefix the client asked for; `model` shows what the upstream actually served.
- Log timestamps are UTC; host `date` is WIB (+7). Convert before saying "request terbaru".
- After the user switches models mid-session, re-check call_logs before describing the new setup — a switch note alone does not tell you which combo member won.

## Context length: three different numbers, know which one you are quoting

1. `/v1/models` `context_length` per id = the **advertised** value (upstream claim or override).
2. `model_context_overrides` table = discovery-written "real" context per `(provider, model_id)`. The VM fleets differ: bansos VM connections have discovery rows (1048576 for the 1M models), freepi VM connections have **zero rows**, so they fall back to the upstream advertisement — 1000000 for deepseek-v4-flash/glm-5.3-flash, but only 128000 for deepseek-v4.1-flash, hy4-flash, particle, ling, qwen, solar on freepi. A provider showing a different ctx "di tempat lain" is usually this override-vs-advertised split.
3. A combo's advertised ctx = **min over its members**.

- Observed tokens can sit far below the label: OmniRoute's compression engine truncates context before dispatch (check `tokens_compressed` in `call_logs`). When the user questions a context number, report the label AND the observed max `tokens_in` for that combo — e.g. label 1M but real traffic peaked lower.
- To normalize dashboard labels, INSERT rows into `model_context_overrides` for the missing providers — but say plainly that this changes the label only, not real upstream capacity. Ask before writing.

## AGY vs Gemini: different endpoints, different quotas

`agy/*` and `gemini/*` are two independent connections that happen to serve
overlapping model names — never treat a 429 on one as a 429 on the other.

| | `agy` | `gemini` |
|---|---|---|
| Auth | OAuth Google account (`provider_connections.email`, project `aicode-consumers`) | API key (`auth_type=apikey`) |
| Upstream | Google internal Antigravity (`daily-cloudcode-pa.googleapis.com/v1internal`, `aiplatform.googleapis.com`) | `generativelanguage.googleapis.com/v1beta` |
| Quota | `provider_specific_data.plan` / `subscriptionTier` (e.g. "Antigravity Starter Quota", free-tier) | the API key's own quota |

Consequences worth stating to the user:

- A model name that exists under both prefixes (`gemini-3.8-flash`) is billed against
  whichever prefix the caller used; `agy/` spends the Google account's starter quota,
  `gemini/` spends the key's.
- **AGY rate limits are per-family, not only per-model.**
  `provider_specific_data.antigravityFamilyRateLimitedUntil` carries separate
  `claude` and `gemini` timestamps; while one is in the future every model of that
  family answers 429 regardless of per-model cooldown state. Read that field before
  concluding "the account is dead".
- The fix for a saturated single account is **more credentials, not a config change**:
  each added AGY Google account or Gemini API key is a separate quota bucket that
  OmniRoute rotates over. Say this plainly when the user asks whether a new account
  raises the ceiling — it does, and it is the only lever that does.

## Cooldown / resilience state

- `GET /api/resilience/cooldowns` (Bearer internal key): per-connection `status`, `rateLimitedUntil`, `backoffLevel`, `errorCode`, `cooldownRemainingMs`.
- `GET /api/resilience/model-cooldowns`: per-model `reason` (usually `rate_limit_exceeded`), `remainingMs` (÷3.6e6 = hours), `failureCount`.
- **Standing user decision: cooldowns stay ON.** Never disable connection or model cooldowns; when asked, explain the tradeoff (router skips limited providers vs hammering them into 413/429 and burning free-tier quota/ban risk) instead of touching config.
- Dominant 530 spread across many models = upstream proxy outage, not a per-account limit. Check whether errors cluster on one connection via the cooldowns endpoint before rotating accounts or keys.
- **Do not "test" a 429 model by retrying it.** Each attempt against a cooling credential re-arms the cooldown, so a loop of retries returns 429 with a fresh short `reset_seconds` forever and proves nothing. Read the state instead: `GET /api/resilience/model-cooldowns` for per-model `remainingMs`, and `antigravityFamilyRateLimitedUntil` in `provider_specific_data` for the AGY family window. Report the reset time and stop.
- A probe that returns `200` with empty `content` is a live model, not a dead one — reasoning models spend a tiny `max_tokens` budget on `reasoning_content`. Use `max_tokens: 2000+` when the verdict matters.
