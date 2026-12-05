# Bint9 AI provider (ai.bint9.com relay)

Public no-signup relay at `https://ai.bint9.com/v1`, OpenAI-compatible, run by
`t.me/rzkkkkkky`. Shared free key is printed on the landing page behind a
**Copy free key** button (clipboard only, never in the HTML source):
click it via `js(...)` with `Browser.grantPermissions(clipboardReadWrite)` then
`navigator.clipboard.readText()`.

| Field | Value |
|---|---|
| baseUrl | `https://ai.bint9.com/v1` |
| prefix | `bint9` |
| model id | `combo-bint9` (the ONLY model on the catalog) |
| context | 200,000 (NOT 1M — keep it out of 1M guard combos) |
| limits | free shared key 300 RPM, weekly private key Rp30k = 100 RPM |

**Current wiring (2026-11-22):** node
`openai-compatible-chat-UUID-EXAMPLE`, connection
`UUID-EXAMPLE` (active, test_status=active,
proxyEnabled=false), own combo `bint9` with the single entry. Free key format
`btg-<hex>-<rand>-<hex>` — rotated whenever the owner regenerates it; re-copy
from the landing page if calls start 401ing.

`combo-bint9` is itself a relay chain (DeepSeek v4.1 Flash -> GPT-6 Luna ->
Claude Opus 4.6 -> Gemini 3.8 Flash High -> Nemotron 3 Ultra), so the served
model always reports back as `combo-bint9`.

## Quirks

- `GET /v1/models` returns **403** without a `User-Agent` header or with the
  default python-urllib UA. Always send a real UA (`curl/8.5.0` or Mojang-style).
- The connection must be created with `proxyEnabled: false`; with the pool proxy
  on, Cloudflare rejects the request.
- OmniRoute creates the connection `isActive: false` even when the POST body says
  `isActive: true` — always follow up with `PATCH /api/providers/<id>`
  `{"isActive": true}`, then `POST /api/providers/<id>/sync-models`.

## Keeping it separate

It lives in its own `bint9` combo, not in `anti-error`: a 200K member would drop
the guard combo's advertised context to 200K.

## Related provider: PGSGrove (api.pgsgrove.com)

`https://api.pgsgrove.com/v1`, key prefix `pgsk_plan_…`. Key is VALID (33 models
listed, incl. deepseek-v4.1-flash, glm-5.3-flash, nemotron-3.5-super-vl,
kimi-k2.6) but the Taster plan's weekly allowance was spent — every completion
answers **HTTP 402** until refill at 2026-11-25T10:38Z. NOT registered in
OmniRoute yet; register only after it refills (and probe first — the same 402
risk applies to any `pgsk_plan_` key).
