# OmniRoute Proxy Pool and Free Proxy Sources

Egress proxies for upstream calls. Distinct from provider/model routing: a proxy pool changes the source IP the gateway calls upstream FROM; it never changes which model answers.

## The three mechanisms

| mechanism | API | what it stores |
|---|---|---|
| Registry + scoped pool | `/api/settings/proxies*` | individual proxies; assignments bind them to `global/provider/account/combo/key`; several members per scope = rotation pool |
| Free-proxy import | `/api/settings/free-proxies`, `omniroute oneproxy` | scraped/public proxies with `qualityScore`, `countryCode`, `latencyMs`, `anonymity`, `inPool` |
| Proxy subscription | `/api/v1/management/proxy-subscriptions` | a subscription URL parsed into nodes, bound into scope pools, auto-refreshed |

Rotation (`proxy_scope_rotation` table): strategy `round-robin` (default) | `random` | `sticky`, cursor persisted per scope, `stickyWindowMinutes` default 30. Health sweep defaults: interval 10 min, relay rows (deno/vercel/cloudflare) 6 h because each probe wakes a billed serverless isolate; `PROXY_AUTO_DISABLE=true` marks dead rows `status=dead` instead of deleting, and they are re-activated automatically when they answer again.

Env switches for the built-in free sources (`src/lib/freeProxyProviders/*.ts` in the global package):

- `FREE_PROXY_1PROXY_ENABLED` / `FREE_PROXY_1PROXY_API_URL` / `_MIN_QUALITY` (default 50) — upstream is a third-party API; verify it still serves proxies before trusting the source.
- `FREE_PROXY_PROXIFLY_ENABLED`, `_QUANTITY`, `_ANONYMITY` (default `elite`). Free tier is credit-capped per day and per month; the sync result carries the 429 text when it runs out.
- `FREE_PROXY_IPLOCATE_ENABLED=true` (opt-in, GitHub raw `ip:port` lists, no country/quality data).
- `FREE_PROXY_WEBSHARE_API_KEY` (account API, `https://proxy.webshare.io/api/v2/proxy/list/`, `Authorization: Token <key>`). This is the only source backed by an accountable provider.

## External lists worth scraping

Only sources that answer with a machine-readable list, no signup:

- `https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=5000&country=all&ssl=all&anonymity=all` — one `ip:port` per line, ~500 rows.
- `https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt` — plain `ip:port`, ~2.5k rows; sibling files for socks4/socks5.
- `https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt` — ~400 rows.
- `https://api.proxifly.dev/proxy?format=json&quantity=N&anonymity=elite&protocol=http` — JSON with `geolocation`, `score`; credit-capped (4 calls/day on the free bucket, 100/month).

Dedupe across sources before probing; overlap is large.

## Probe recipe (the only validation that counts)

Two verdicts per candidate: answers at all, and answers with a DIFFERENT egress IP. A transparent proxy returns this host's own IP and is worthless.

```python
import urllib.request, concurrent.futures, time

def probe(hostport, timeout=8):
    start = time.time()
    try:
        ph = urllib.request.ProxyHandler({"http": f"http://{hostport}", "https": f"http://{hostport}"})
        op = urllib.request.build_opener(ph)
        op.addheaders = [("User-Agent", "Mozilla/5.0"), ("Connection", "close")]
        with op.open("https://api.ipify.org", timeout=timeout) as r:
            ip = r.read().decode().strip()
        return hostport, ip, round(time.time() - start, 2)
    except Exception as e:
        return hostport, None, str(e)[:60]
```

- Run the HTTPS probe first: failures there are fatal for this gateway.
- Re-run the plain-HTTP probe (`http://ip-api.com/json/?fields=query,country,hosting,proxy`) only to classify survivors: an answer whose `query` equals the host's own IP means transparent relay, discard.
- `CONNECT` failures show up as `Tunnel connection failed: 403/502` — the proxy exists but refuses TLS.
- Keep 12-16 workers; the whole point is cheap rejection.

Measured shape on this host: ~3000 unique scraped proxies → 15 with a genuinely different egress IP → ~4 still answering when re-probed minutes later. Treat any free public pool as a perishable cache, not an asset.

## Webshare free tier (10 datacenter proxies, 1 GB/month, no card, no expiry)

The only no-card free pool with an accountable operator, and it is a **user handoff**, not an automation target:

- `dashboard.webshare.io/register` is a client-rendered SPA whose register chunk carries a reCAPTCHA gate (`no recaptcha present on register page when signing up`), so a temp-email headless signup dead-ends there regardless of mailbox choice.
- Handshake for the user: register with their own email (no card), then either paste the **API key** into `FREE_PROXY_WEBSHARE_API_KEY` (needs a gateway restart before `sync` sees it), or copy the 10 proxy rows (`proxy_address:port` + username/password) and `bulk-import` them — bulk-import needs no restart and no env change, so prefer it for a one-off pool.
- Free tier is datacenter/shared, 1 GB/month, HTTP + SOCKS5. Say the bandwidth cap out loud before recommending it for heavy traffic.

## What a proxy cannot fix

An egress proxy answers exactly one question: "what IP does the upstream see?". Before building a pool, read the refusal body to see whether the limit is even IP-based.

| refusal | IP-based? | proxy changes it? |
|---|---|---|
| `FreeTierError: … can only be used from within OpenCode` | no — client attestation + injected session headers | no |
| `410 freebuff_update_required`, `countryBlockReason: country_not_allowed` | no — client build / account flag | no |
| `429 model_cooldown` / `FreeUsageLimitError` | no — quota already burned | no |
| `400 Model does not support this protocol` | no — wrong endpoint for that id | no |
| `429 … per-IP`, geo block, datacenter-IP block | yes | yes |

Measured evidence: `POST https://opencode.ai/zen/v1/chat/completions` (`deepseek-v4.1-flash-free`, `x-opencode-client: desktop`) answered `403 {"type":"FreeTierError",…}` from this host and the identical 403 through `IP-PROXY:8087`, whose egress IP differs. The successful calls come from the gateway's own client headers/session, so routing the same request through a pool only adds latency.

Second measured trap: OmniRoute cools down per model. The same `oc/*` id reported `All credentials for model … are cooling down` on both the local connection (`127.0.0.1:20127`) and the outward one at the same time — waiting or switching model is the fix, not a new IP.

Where a 9router egress proxy really belongs (OmniRoute's registry is not read by 9router): table `proxyPools` in `/root/.9router/db/data.sqlite` (`id, isActive, testStatus, data`) plus per-connection `connectionProxyEnabled` / `connectionProxyUrl` / `connectionNoProxy`, consumed by `fetchWithConnectionProxy` (`src/app/api/providers/[id]/test/testUtils.js`) → `open-sse/utils/proxyFetch.js`. Never enable it on a connection whose baseUrl is loopback (`9router-lokal` → `http://127.0.0.1:20127/v1`): the proxy would be asked to reach `127.0.0.1`.

## Reporting

Answer "apa fungsi proxy pool" as: egress rotation per scope, health-checked, fail-closed — then the state (registry count, pool members, subscriptions, whether anything is assigned). When a pool is built, report how many candidates were tested, how many passed the egress-change test, how many were imported, and that no scope was assigned until the user names one.
