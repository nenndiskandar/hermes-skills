# Enumerating OmniRoute's free providers (and validating a donated key)

## 1. List the free-tagged providers from the installed catalog

There is no `omniroute providers --free` command. The catalog is TypeScript data
under the install dir; enumerate it directly instead of guessing or asking the
dashboard:

```bash
cd /root/.nvm/versions/node/v22.23.3/lib/node_modules/omniroute
python3 - <<'EOF'
import re, glob
for f in glob.glob('src/shared/constants/providers/*.ts'):
    s = open(f).read()
    for b in re.split(r'\n  (?="[a-z0-9._-]+": \{)', s):
        if 'hasFree: true' not in b:
            continue
        i = re.search(r'id:\s*"([^"]+)"', b)
        n = re.search(r'name:\s*"([^"]+)"', b)
        k = re.search(r'serviceKinds:\s*\[([^\]]*)\]', b)
        note = re.search(r'freeNote:\s*"((?:[^"\\]|\\.)*)"', b)
        print(' | '.join([i.group(1), n.group(1) if n else '',
                          k.group(1).replace('"', '') if k else '',
                          note.group(1)[:110] if note else '']))
EOF
```

Catalog files split by auth model: `noauth.ts`, `web-cookie.ts`,
`web-cookie-notrack.ts`, `apikey`, `oauth.ts`, `local.ts`, `audio.ts`,
`search.ts`, `cloud-agent.ts`, `upstream-proxy.ts`, `system.ts`. A provider can
be free and live in any of them — scan them all, not just `noauth.ts`.

Two different flags mean two different things:

- `hasFree: true` → real free tier exists.
- `FREE_APIKEY_PROVIDER_IDS` in `providers.ts` → accepts an API key even though it
  sits on the no-auth list (`qoder`, `dahl`, `auggie`, `zcode`, `aihorde`,
  `veoaifree-web`). No-auth does **not** imply `hasFree`.

`hasFree`-tagged families seen in this catalog: codex-app-server,
cloudflare-playground, duckduckgo-web, veoaifree-web, muse-spark-web, t3-web,
adapta-web, yuanbao-web, tencent-aistudio-web, zenmux-free, tinycms-web,
zai-web, notrack-web, grok-cli (plus rev-ai in `audio.ts`). Re-run the script for
the current list rather than trusting this snapshot.

## 2. A key that authenticates is not a key that has quota

When a donor hands over a batch of keys, the batch being "fresh" and the batch
being *spent* look identical until you send a completion. Probe in this order:

1. `GET /v1/models` with the key → `200` with a model list proves the key is real
   and in scope. `401/403` proves it is dead. Nothing else.
2. `POST /v1/chat/completions`, `max_tokens: 5`, one word of input → this is the
   only call that reveals quota. `402 insufficient_quota` ("available tokens
   exhausted") means the key authenticates perfectly and can still serve nothing.
3. Loop the whole batch and tag each key OK / QUOTA / AUTH before touching the
   DB. Do this with `curl -w '\n%{http_code}'` from `execute_code` so 10–20 keys
   take one call, not twenty.

Do not register an all-`402` batch into `provider_connections`. A combo whose
candidate keys all return quota errors buys nothing except retry latency on every
request that falls through to it; report "keys valid, quota exhausted, waiting for
a fresh batch" instead.

## 3. Providers rarely expose a quota endpoint

Do not invent `/v1/usage`, `/v1/credits`, `/v1/quota`, `/v1/me`, `/v1/key` on an
OpenAI-compatible relay — most answer `404 not_found`. The completion probe in
step 2 is the quota check. Likewise a bare `GET /v1` returning 404 is normal and
proves nothing about the endpoint being down.

## Apinex (`apinex`, verified 2026-12-04)

- Node: `openai-compatible-chat-apinex`, prefix `apinex`, base_url `https://api.apinex.bond/v1`, auth `apikey` (`sk-apx…`).
- Connection rows: the inserted `openai-compatible-connection-apinex` (`Apinex Key`, key `sk-apx…`, `testStatus: active`) **plus** an auto-created keyless sibling (`Free`, empty `access_token`) — the keyless row is what makes the family look invalid; delete or fill it.
- Row metadata worth reading: `errorCode: "402.0"`, `lastErrorType: quota_exhausted`, `validationModelId: free/deepseek-v4-pro-0813` — the **account balance** is empty, not the key.
- Free lane (all probed 200, 2–4.5 s): `free/glm-5.3-flash`, `free/glm-5.3`, `free/glm-5.3-flashx`, `free/deepseek-v4.1-flash`, `free/deepseek-v4-flash-0731`, `free/deepseek-v4-pro-0813`, `free/gemini-4-hydrogen`, `free/qwen-3.8-max`, `free/minimax-m3.1-flash`, `free/gpt-6-luna`.
- Paid SKUs (`claude-opus-5.5`, `claude-sonnet-5.5`) → 403 "top up your balance" (`https://apinex.bond/billing`).
- Free models still work even while the row shows `402 quota_exhausted` — the 402 comes from the paid balance probe, so do not disable the connection over it. Call as `apinex/<model>`; bare ids 404.
