# Probing 9router models directly (bypassing Hermes)

Use when the user asks "test the 9router models" / "endpoint-nya mana" — i.e. verifying the
`9router-mibp` gateway itself rather than Hermes routing.

## Endpoint and auth

- Base URL: `http://127.0.0.1:20127/v1` (next-server process, cwd `/root/9router-mibp-version`).
  Its `.env`/`.env.local` say `PORT=20128`, but that is a dead default — `npm start` runs
  `node custom-server.js --port 20127` (hardcoded in package.json `scripts.start`), so the flag
  overrides `.env` PORT and the env value never takes effect. Trust `ss -ltnp | grep 2012` or
  `cat package.json` for the live port, not the env files. OmniRoute owns 20128.
- To sync an env value to the real port, edit BOTH `.env` and `.env.local` (each carries
  `PORT` + `NEXT_PUBLIC_BASE_URL`) — `read_file` refuses them (secret-bearing), so use a guided
  `sed -i` that rewrites only the `:20128`→`:20127` and `PORT=` lines, never a blanket file read
  dumped to chat. Note the change is cosmetic until `package.json`'s hardcoded port is also changed.
- Chat completions require an API key: without one you get
  `401 {"error":{"message":"Missing API key"}}` in ~4ms. `/v1/models` is unauthenticated, so a
  successful model list does NOT mean the gateway is usable.
- Keys live in the gateway's own sqlite DB, not in `.env`:

```bash
K=$(sqlite3 /root/.9router/db/data.sqlite "select * from apiKeys limit 1;" | cut -d'|' -f2)
```

`apiKeys` columns are `id | key | name | hash | enabled | createdAt | ...`; the key is field 2 and
starts with `sk-`. Never echo it back to the user — check `${#K}` (35) and pass it via a shell
variable. `read_file` refuses `.env` (secret-bearing), and terminal greps of `.env` should be piped
through a masking `sed` before printing.

## Probe all models

```bash
K=$(sqlite3 /root/.9router/db/data.sqlite "select * from apiKeys limit 1;" | cut -d'|' -f2)
curl -s http://127.0.0.1:20127/v1/models | python3 -c "import sys,json;[print(x['id']) for x in json.load(sys.stdin)['data']]" > /tmp/m9.txt
export K
cat /tmp/m9.txt | xargs -P 6 -I{} bash -c '
R=$(curl -s -m 45 -w "\n%{http_code}" http://127.0.0.1:20127/v1/chat/completions \
  -H "Content-Type: application/json" -H "Authorization: Bearer $K" \
  -d "{\"model\":\"{}\",\"messages\":[{\"role\":\"user\",\"content\":\"say OK\"}],\"max_tokens\":16}")
CODE=$(echo "$R" | tail -1); BODY=$(echo "$R" | sed "$d" | head -c 200)
printf "%s|%s|%s\n" "{}" "$CODE" "$BODY"
' > /tmp/r9.txt
sort -t'|' -k2 /tmp/r9.txt
```

`xargs -P 6` keeps the sweep under a minute; a serial loop over ~17 models can outlast the tool
timeout. `max_tokens: 16` is enough — you are testing reachability, not quality.

## Status codes are model-state, not gateway-state

The gateway is healthy while individual models fail. Read the code before debugging the service:

| code | meaning | action |
|------|---------|--------|
| 200 | usable | — |
| 400 `Model does not support this protocol` | model rejects the chat-completions wire format (wants the responses API) | not a gateway bug; skip the model |
| 400 `Upstream request failed: Model is unavailable` | upstream provider dropped it | skip |
| 402 `Upstream request failed: Endpoint is unavailable` | provider endpoint down / quota | skip |
| 410 `Model ... has been deprecated` | dead, still listed in `/v1/models` | skip, warn user the list is stale |
| 401 | wrong/missing key, not a model problem | re-read `apiKeys` |

`/v1/models` returns deprecated and unreachable models alongside live ones, so "17 models listed"
means nothing on its own. Always report the OK/dead split, never just the count.

## Reporting shape

User wants a monospace table, not prose: one fenced code block, `OK (n)` block listing the live
model ids, then `ERR (n)` lines with status code + truncated reason. Do not paste full JSON bodies
and do not print the API key.

## OmniRoute `/api/models/test` — nested model ids

The provider sweep (`/root/.hermes/scripts/provider-status.py`) probes through
`POST /api/models/test` with `{"providerId": <prefix>, "modelId": <id>}`, not through
`/v1/chat/completions`. Node-style providers store the upstream prefix inside the catalog id
(`9rlokal/oc/big-pickle`). Strip the first segment and the call becomes `providerId=9rlokal`
with `modelId=oc/big-pickle`; OmniRoute resolves `oc` as the provider and answers
`401 No active credentials for provider: oc` — every model on that connection reads as offline
while the same id via `/v1/chat/completions` returns 200.

Rule: when the remainder after the connection prefix still contains `/`, send the **full** id as
`modelId`. A single-segment remainder (`agy/gemini-3.1-flash-lite` -> `gemini-3.1-flash-lite`) is
accepted either way, so guarding on `/` in the remainder leaves normal providers untouched. The
same fix applies to every 9router-backed connection (`9rlokal`, `9r-out`).

When a connection reports `0 on / N off`, fire one real completion before diagnosing keys or the
gateway — the status table then reports the true split (e.g. 9/9 live, 4 of them slow).

## Output-field quirk

Some models (e.g. `oc/big-pickle`) put the answer in `message.reasoning_content` and leave
`message.content` empty. A probe that only reads `choices[0].message.content` will look like an
empty reply — parse both fields before calling a model broken.
