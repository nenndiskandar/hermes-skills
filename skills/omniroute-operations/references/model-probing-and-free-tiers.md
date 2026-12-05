# Model Probing & Free-Tier Verification (OmniRoute)

Use when the user asks "model apa saja yang aktif", "kenapa model X tidak muncul", or "carikan API key gratis untuk model Y". Answer from live probes, never from a synced catalog or a blog post.

## 1. What a key actually sees

```bash
K=$(grep -oP '(?<=OMNIROUTE_API_KEY=).*' /root/.hermes/.env)
curl -s http://127.0.0.1:20128/v1/models -H "Authorization: Bearer $K" -o /root/.hermes/cache/scratch/models.json
```

Write to a file and parse in `execute_code` — the `curl | python3` shape is blocked. Group by `owned_by` before printing; on this host the split is built-in providers individually (`gemini`, `antigravity`, `agy`, and `openai-compatible-chat-<connId>` for APINEX-style upstreams) versus combos (`omop-*`, `ox-*`, `kios-*`). Unauthenticated `/v1/models` returns `{"error":{"code":"invalid_api_key"}}`, so a 200 with no models means wrong key, not empty catalog.

Never quote a fixed total: it drifted 1906 → 98 as stale catalog rows were pruned.

## 2. Cross-check DB sync vs exposure

Two `key_value` namespaces explain every "tapi dashboard bilang ada 27 model":

- `syncedAvailableModels` — one key per provider (`<provider>:<connId>`, 10 keys on this host), value = JSON array of what the upstream advertised last sync. This is a CACHE, not truth.
- `customModels` — ~970 rows of `{providerAlias, id, type, name}`. Rows whose `providerAlias` no longer matches a live provider connection (aliases like `oc`, `uncloseai`, or a dead `openai-compatible-chat-<uuid>`) are dead weight and the usual cause of a catalog blow-up. Group the aliases before pruning and keep any alias a combo still references.

Prefix → connection mapping comes from `provider_nodes` (`name`, `prefix`, `id`), and each node's connection is the `provider_connections` row whose `provider` equals the node id. Read `is_active`, `test_status`, `last_error` there — `last_error` such as `[402]: Insufficient balance` or `Model ... rate_limited` is the fastest explanation for a model that lists but never answers.

## 3. Calling a model that is not in `/v1/models`

Custom-node models are addressable as `<prefix>/<model>` even when unlisted (`omop/deepseek-v4.1-flash`, `9r/oc/deepseek-v4.1-flash-free`, `kios/deepseek-v4-flash-free`). Probe each id with a 5-token `chat/completions` call against loopback and classify by response:

| Result | Meaning |
| --- | --- |
| 200 | Usable now |
| 404 `Model not found` | Not in that upstream's LIVE catalog — the synced array is stale |
| 402 `credits exhausted` | Provider account balance is dead, not a model problem |
| 400 `not available in the active live catalog` | Id synced but upstream dropped it |
| 503 / 429 | Upstream rate limit or hiccup — retry sequentially after ≥13s before declaring dead |

Budget time: a stalled upstream can burn 60-120s per probe. Run the batch with short per-call timeouts (30-45s) and report what answered instead of waiting on every id.

## 4. Verifying a "free API key" claim

Order of evidence, cheapest first:

1. Provider's own pricing page — "free tier" on aggregator blogs is routinely months out of date.
2. Public model listings that answer without a key: `https://openrouter.ai/api/v1/models` (count ids ending `:free`) and `https://integrate.api.nvidia.com/v1/models` (NVIDIA NIM lists its catalog unauthenticated). If the model family is absent from the free set, no amount of key hunting helps.
3. A real 5-token probe with whatever key the user already has, following the table in §3.
4. Only then recommend signing up somewhere new.

Never scrape or relay leaked keys from GitHub dumps, pastebins, or "free key" Telegram channels — they are stolen, get rotated or banned mid-use, and put the user's OmniRoute account at risk. Free-tier signup links are the deliverable; keys are the user's to obtain.

Snapshot from one check (re-verify before repeating, tiers change monthly): official DeepSeek API had no free tier and billed ~$0.30/$1.20 per 1M in/out; OpenRouter carried 17 `:free` models with none of them DeepSeek; APINEX `free/deepseek-*` returned 402 credits exhausted; NVIDIA NIM's free endpoint was the practical free DeepSeek path; locally `omop/deepseek-v4.1-flash`, Gonka `deepseek-ai/DeepSeek-V4-Flash-0731`, and 9router `oc/deepseek-v4.1-flash-free` answered.

## 4b. Reseller gateways (KiosAPI-shaped) — classify before recommending

"Carikan apikey gratis" almost always means this shape: one OpenAI-compatible base URL, a `-free` model family, signup without a card. Classify every candidate with two unauthenticated probes — no key needed, fast enough to run 10-20 in parallel:

```bash
curl -s -o /dev/null -w '%{http_code}\n' --max-time 12 https://<host>/v1/models   # 401 alive, 200 public catalog, 000 dead/proxy
curl -s --max-time 12 https://<host>/v1/free-tier | head -c 400                   # some expose the free list + min_topup_quota
```

- `401` proves the gateway is up and key-gated; it says nothing about free models. Useful only as a liveness filter.
- `200` — parse ids: `-free` suffix (beatapi, aihubmix, orcarouter) or `:free` (openrouter, 4allapi) marks the subsidized free family. Then check whether the *family the user asked for* is inside it — AIHubMix publishes 53 `-free` ids and none are DeepSeek.
- `/v1/free-tier` answering `{"enabled":true,"min_topup_quota":0}` means a zero-balance account can call those ids — the strongest pre-signup signal.
- DNS/`000` on the API host while the marketing site loads usually means the wrong host (`router.<domain>` vs `api.<domain>`) — resolve the real base before declaring the service dead.
- A published free roster is not proof of a usable model: `-free` ids can be credit-exhausted (`402 All 1 connection(s) credits exhausted`) or dead upstream (`503`), and both look identical to a healthy id in `/v1/models`. After signup, send one 5-token chat per shortlisted id before telling the user it works.

Find candidates from maintained lists instead of blog search, then probe: `freellm.net` (per-model RPM/RPD/TPD), GitHub `kirito8/free-newapi` (中转站 + daily check-in), `1sh1ro/ai-api-zhongzhuan` (per-site free model ids), `open-free-llm-api/awesome-freellm-apis` (official free tiers). Treat their status columns as leads only — the HTTP probe is the evidence.

Quota shapes and how to state them:
- Per-request windows: `30 call / 5 jam per akun` (~144/day), `1 req/menit sebelum top-up → 10/menit sesudahnya`, `20 RPM / 20 RPD / 200K TPD`.
- `$0/token` unlimited while the id stays in the free roster (orcarouter gates this behind a GitHub account with history, not a card).
- Credit-based (`daftar dapat $N`, daily check-in `$0.2–$1`): convert at DeepSeek pricing — `$1 ≈ 3.3 jt token input / 0.83 jt output`, call it an estimate explicitly.

## 5. Reporting

Indonesian, bullets, no tables. Per provider: name, prefix, count, then ids one per line — a 100-id list as one comma-separated paragraph is unreadable. State which ids were verified live versus merely listed, and name the failing ones with their HTTP code so the user knows what to fix (balance, rate limit, or dropped model).

When the user says "yang gratisan aja", drop trial-credit, top-up-required, and paid-tier options entirely — a single free-only list beats a complete one. Lead with the 2-3 verified options ranked by quota; answering with one provider reads as "cuma dapet itu doang". Batch-probe every candidate in one call and reply once, rather than reporting them one message at a time.

Each follow-up narrows exactly one constraint; answer only the rows that satisfy every stated one, because re-listing excluded options burns the turn:

- `yang tanpa syarat` — no card, no minimum top-up, no GitHub-account-history gate, no daily check-in, no forum-level requirement. Pure sign-up-with-email gateways only.
- `yang web nya bahasa indonesia` — Indonesian copy and docs, e.g. anoman.io (`/id/...` paths), balitechsolution.com, modelrouter.id, flaz.id, api.co.id; Indonesian directories to mine are aigratis.my.id/provider, tokengratis.id, modalnol.id, marketai.web.id.
- `gausah deepseek` — drop the model-family filter and rank by free-model count instead (aihubmix 53 `-free`, onomeo 17, orcarouter 7, beatapi 6).

If the user cuts the hunt short (`gausah, kelamaan`), stop, delete any scratch creator/provider node created during the attempt, and report the final state in one line.
