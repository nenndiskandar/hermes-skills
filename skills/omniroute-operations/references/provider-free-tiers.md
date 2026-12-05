# OmniRoute Provider Free-Tier Classification

## Two different "provider" queries

| What user asks | Endpoint / command | Returns |
|---|---|---|
| Configured connections | `GET /api/providers` or `omniroute providers list` | credentials already registered |
| Supported catalog (web `/providers?cat=apikey`) | `omniroute providers available --category api-key` | every connectable provider + `hasFree` flag |

Answering the catalog question with the connection list (or vice versa) is the wrong answer — confirm which question is being asked before querying.

## Catalog enumeration

```bash
omniroute providers available --category api-key --json > /root/.hermes/cache/scratch/apikey.json
omniroute providers available --json                # whole catalog, all categories
omniroute providers available --search kimi         # filter id/name/alias/category
```

Shape: `{count: N, categories: [...], providers: [{id, name, alias, category, website, hasFree, deprecated, passthroughModels}]}`. Trust the `count` field — `len(providers)` is smaller when the terminal tool truncated stdout, and the truncated run still parses cleanly.

**Parsing pitfall**: the CLI prints `📋 Loaded env from …` banners to STDOUT, so both `json.load(file)` and `curl | python3 -c 'json.load(sys.stdin)'` die on `Invalid control character`. Always slice from the first brace and relax strictness:

```python
raw = open(path, encoding='utf-8').read()
d = json.loads(raw[raw.find('{'):], strict=False)
```

Category counts drift by version — quote the run. Observed on 3.8.52: api-key 250 | web-cookie 35 | oauth 27 | search 18 | local 14 | audio-only 12 | noauth 9 | cloud-agent 3 | upstream-proxy 2 | system 1 → 371.

## Reading `freeNote` from the readable bundle

`hasFree` is a bare boolean; the actual free-tier description (`freeNote`, `authHint`, `deprecationReason`) lives in the unminified server bundle:

```
/root/.nvm/versions/node/<ver>/lib/node_modules/omniroute/dist/src/mitm/chunk-PAZPVXJG.js
```

Apikey definitions sit between the `apikey/gateways.ts` and `providers/search.ts` section markers; entries are `      <id>: {` with fields at 8 spaces. Extract them:

```python
import re, json
f = "/root/.nvm/versions/node/v22.23.3/lib/node_modules/omniroute/dist/src/mitm/chunk-PAZPVXJG.js"
lines = open(f, encoding='utf-8').read().split('\n')
start = end = None
for i, l in enumerate(lines):
    if 'apikey/gateways.ts' in l and start is None: start = i
    if 'providers/search.ts' in l and i > (start or 0): end = i; break
seg = lines[start:end]
entries, i = {}, 0
while i < len(seg):
    m = re.match(r'^      ([\w.-]+): \{$', seg[i])
    if not m:
        i += 1; continue
    key = m.group(1); i += 1; depth = 1; block = []
    while i < len(seg) and depth > 0:
        l = seg[i]; depth += l.count('{') - l.count('}')
        if depth > 0: block.append(l)
        i += 1
    fields = {}
    for fm in re.finditer(r'^\s{8}(\w+): ?(.*?),?$', '\n'.join(block), re.M):
        nm, rest = fm.group(1), fm.group(2).rstrip(',')
        if rest.startswith('"'):
            fields[nm] = rest[1:-1].replace('\\"', '"').replace('\\u2014', '—').replace('\\u2019', "'")
        elif rest in ('true', 'false'):
            fields[nm] = rest == 'true'
    entries[key] = fields
json.dump(entries, open('/root/.hermes/cache/scratch/omniroute_api_providers_full.json', 'w'), ensure_ascii=False, indent=1)
```

Only ~185 of the 250 catalog ids are defined in that one chunk; the rest come from other chunks (`_0lq0bos._.js`, `open-sse_02myrp6._.js`), so a missing `freeNote` means "not in this bundle section", not "no free tier" — fall back to the `hasFree` flag plus the vendor's own pricing page for those.

## Classification tiers (from freeNote text)

### A — Truly free, no card, just register
Signals: `no credit card`, `no payment method`, `permanently free`, `keyless`, `no signup`, `free forever`.
Strong picks: Groq (200K tok/day/model, no payment method), Mistral (free experiment, all models), Gemini/AI Studio (free tier), DeepSeek (5M tokens), Agnes (permanently free), SEA-LION (permanently free 10 RPM), Typhoon (5 rps/200 rpm), FriendliAI, Pollinations (keyless), Nomic, Mixedbread, HuggingFace, Dahl (auto-generates token).
Generous router quotas: xKiro 5M tok/day, NaraRouter 7M tok/day, BazaarLink 4M tok/day, NavyAI 150K/day, AINative ~10M/month, Aion ~20K/day, plus `:free`-suffix routers (Routeway 5 RPM, LiteRouter, UnoRouter 1 RPM, FastRouter 10 req/day), ZenMux, TokenRouter, OpenAdapter, BluesMinds, DGrid, Logfare (no limit but logs every request), LLM7 (no signup at all).

### B — Quota-limited free (daily/monthly cap)
Signals: `tokens/day`, `requests/day`, `free plan` with an explicit numeric cap and no card language. Requesty ~200 req/day, AnyAPI 100K tok/day, Speka $1/month, Lyceum monthly credits, TokenReply per-model daily limits.

### C — One-time trial credit (runs out)
Signals: `trial credits`, `signup credit`, `$N free`, `validity`, `one-time`. AI21 $10/3mo, Fireworks $1, Nebius $1, SiliconFlow $1, Hyperbolic $1-5, SambaNova $5/30d, nScale $5, Bytez $1/4 weeks, Novita $0.5, Segmind, NLP Cloud, LongCat 10M (KYC required), Sarvam ₹1000 (never expires).

### D — hasFree but billing/card is effectively required
Vertex AI, Modal ($30/mo credits on a cloud account), Scaleway, Baseten ($30 GPU trial), Cerebras (`one-time $5 signup credit; a payment method is required`).

### E — Free but China real-name / ToS-gated
Baidu ERNIE, Tencent Hunyuan, iFlytek Spark, SparkDesk, Baichuan, StepFun, Coze, Doubao, SenseNova, Qwen Cloud, Minimax-CN, HCNSec. Free lite models exist, but registration needs a CN phone/real-name and several ToS forbid programmatic access or relaying — flag the friction instead of recommending them as first picks.

```python
import re

def classify_free(note, has_free, deprecated):
    if deprecated: return 'deprecated'
    if not has_free: return 'E-no-free'
    if note is None: return 'unknown'
    if re.search(r'payment method|credit card required|billing', note, re.I) and not re.search(r'no (credit )?card|no payment method', note, re.I):
        return 'D-billing-needed'
    if re.search(r'trial|one-time|signup credit|free starter|\$\d+.*(credit|signup|valid)', note, re.I):
        return 'C-trial-once'
    if re.search(r'no (credit )?card|no payment method|permanently free|keyless|no signup|free forever', note, re.I):
        return 'A-truly-free'
    return 'B-quota-limited'
```

## Reporting rule

Answer in the user's terms: "free alias sign up" means tier A, with B mentioned as "still free but capped" and C explicitly labelled as credits that expire. Never let the bare `hasFree` count (122/250) stand as "free" — that is the number that produces a disappointed signup. Close with the freeNote caveat: it is OmniRoute's own description and the upstream can change policy.

## Dahl: model id drift (free but rotating ids)

Dahl keeps its key (`dahl_…`) working while the model ids behind it change. Symptom: chat answers `400 This model is not currently offered: <id>. Other models available now: …` even though the connection is `active`. Fix in the DB, not the dashboard: rewrite the `key_value` row `namespace='customModels', key='dahl'` as a valid JSON array of `{id, name, source:"manual", apiFormat:"chat-completions", supportedEndpoints:["chat"], endpointCapabilitySource:"operator", isHidden:false}` using the ids the upstream names (2026-10: `MiniMaxAI/MiniMax-M2.7`, `deepseek-ai/DeepSeek-V4-Flash-0731`, `zai-org/GLM-5.3-Flash`), then `PRAGMA wal_checkpoint(TRUNCATE)`.

`DELETE /api/cache` answers `{"ok":true,"cleared":N}` but does **not** re-render `/v1/models`; the gateway holds a catalog cache of ~50s (`cache.modelCatalogCacheTtlMs` = 50000). Wait a minute and re-read `/v1/models` instead of restarting. Finish by re-warming Hermes `provider_models_cache.json` (`custom:omniroute` + `custom:http://127.0.0.1:20128/v1#<fp>`), otherwise `/model` keeps the old id for up to 1h.

## Bonus: zero-credential free (noauth category)

`GET /api/providers/free-onboarding` (bearer `OMNIROUTE_API_KEY`) returns the keyless/anonymous set: AI Horde (volunteer workers, no tool calling, slow queue), DuckDuckGo AI Chat (anonymous, browser-backed), Cloudflare AI Playground (reverse-engineered WebSocket, needs Chromium), UncloseAI (any non-empty string as key). Useful when the user wants free access with no signup at all.
