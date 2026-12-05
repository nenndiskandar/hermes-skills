# Auto-import & status report per provider (sync-models)

Use when the user wants "semua model provider X auto-import tiap N jam" plus a status report,
or the same for every provider at once.

## Endpoint

`POST /api/providers/{connectionId}/sync-models` with `{}` body — no restart needed.

- The id is a connection UUID (from `GET /api/providers` → `connections[]`); the prefix is not an id.
- Response carries the audit trail: `syncedModels`, `importedCount`, `updatedCount`,
  `modelChanges{added,removed}`, `importedModels[]`. Trust these numbers instead of diffing
  `/v1/models` yourself, but still diff before/after to name what changed.
- It both imports new upstream models **and** drops models the upstream no longer lists, so the
  local catalog follows upstream automatically. `syncedModels` (raw upstream list) is usually
  larger than what `/v1/models` exposes — non-chat entries are filtered out locally.

Context length for the report comes from `GET /api/models/catalog` → `catalog['<prefix>']['models'][].context_length`
(1048576 → `1M`, 200000 → `200k`).

`catalog_models()` reads ONLY `/api/models/catalog` — the fallback to `/v1/models` was removed at the
user's direction ("harusnya dari ini aja satu sumber"). The models under test must be exactly what the
catalog lists; never splice `/v1/models` back in as a fallback.

**`/api/models/catalog` requires a bearer key.** Without `Authorization: Bearer $OMNIROUTE_API_KEY` it
returns `{"error":{"code":"AUTH_001",...}}`, which parses to `catalog: {}` → "0 providers / 0 models" —
a false-empty read that looks like the gateway is wiped. Always pass the key; a bare `curl` needs
`-H "Authorization: Bearer $(grep -oP '(?<=OMNIROUTE_API_KEY=).*' /root/.hermes/.env)"`.

**Report count ≠ catalog count by design.** The sweep's `SKIP_PREFIX = {"auto","no-think","combo"}`
drops alias/combo entries that are not real upstream hulu. On this host the catalog holds 126 models /
16 providers, but `combo` alone carries 41 of them, so the tested/reported count is ~85. Before
diagnosing a "lost models" bug, reconcile: `catalog total − sum(skipped prefixes)` should equal the
report total; it is an expected filter, not a drop.

## Resolve the prefix first — `providerSpecificData.prefix` is often null

A sweep that keys only on `providerSpecificData.prefix` silently drops the OAuth-style providers
(`agy`, `antigravity`, `gemini`, `agentrouter`) because those connections carry no prefix at all —
four providers and ~43 models vanish with no error, and the report still looks complete.

Resolve in this order and intersect with the catalog keys:

```python
catalog_keys = {k.lower() for k in GET("/api/models/catalog")["catalog"]}
for c in GET("/api/providers")["connections"]:
    if not c.get("isActive", True):
        continue
    for pre in ((c.get("providerSpecificData") or {}).get("prefix"), c.get("provider")):
        pre = str(pre or "").lower()
        if pre and pre not in SKIP and pre in catalog_keys:   # SKIP = {"auto", "no-think", "combo"}
            out[pre] = c
            break
```

`c.get("provider")` is the provider-node id for custom upstreams (`openai-compatible-chat-<uuid>`),
so it only resolves via the catalog intersection — never map it to a prefix by string surgery.
Sanity check the plan before a real run: 9 providers / ~99 models on this host. A plan that lists
fewer providers than `catalog` keys is the bug above, not a missing connection.

## Pacing: serial by default, rate-limited when parallel

This user's standing rule: **one request at a time, with a pause — never a burst**. Bursts convert
into 429/503 and false "dead model" verdicts, which is worse than slow.

- Default serial with a 1s gap between models and ~3s between providers.
- `--workers N` is allowed only with a per-provider rate limiter that survives the pool:

  ```python
  RATE_LIMIT = {"kios": 13.0}   # 5 req/min upstream: 12s is the mechanical floor, use 13

  class RateLimiter:            # monotonic + lock, one instance per provider
      def wait(self): ...       # sleep until min_interval elapsed since the last call
  ```

  KiosAPI must stay limited even when the rest runs 6-wide; 6 concurrent kios probes return
  `503 No available channel` / `429` and every id looks dead.
- On `429` / `rate limit` in the body: sleep ~20s and retry that id once, then record it — do not
  retry in a loop, and never reclassify the whole provider from one throttled batch.
- State the wall clock before starting: `models × (gap + ~3s latency) ÷ workers`, plus the kios
  lane. On this host 99 models ≈ 7.5 min serial, ≈5.2 min at `--workers 6` — the plan is dominated
  by kios (16 × 13s ≈ 3.5 min), so parallelism buys little unless kios runs on its own lane.
- Build the script and STOP. Do not run a multi-minute sweep, and do not touch crontab, until the
  user says go — this user asks for the code first and answers "gas" separately.

### Removing the pause does not buy speed — it buys false verdicts

Dropping the kios limiter fires all 16 ids in ~1s against a 5 req/min upstream: ~5 answer, ~11
return `429`/`503 No available channel`, and a single retry leaves roughly 6 models marked 🔴 while
they are healthy. A false dead model poisons every later report and outlives the run. When the user
pushes for speed ("kalau ga di jeda?", "bisa dipercepat?"), the honest answers are, in order:
per-lane parallelism, a retry queue that re-enqueues throttled ids until they pass, or sampling N
models per run on a rotation — never "just remove the sleep".

## Measured per-provider headroom (7-day `call_logs`)

Before assigning workers/lane widths, read what actually throttled. This is the only provider-limit
data the gateway holds — `GET /api/rate-limits` reports the rate-limit-protection feature (mostly
`enabled: false`), not upstream RPM, and `provider_connections.rate_limit_overrides` is empty.

```python
# provider column holds the node id for custom upstreams; map it to a name first
import sqlite3, json
con = sqlite3.connect('PATH-TO-OMNIROUTE-SQLITE')
for r in con.execute("""
    select provider, count(*) total,
           sum(status=429) r429, sum(status in (502,503)) err5
    from call_logs where timestamp > datetime('now','-7 day')
    group by provider having total > 50 order by r429 desc"""):
    print(r)
# map node ids via provider_nodes: id, name, prefix
```

Measured on this host (7 days):

| provider | %429 | 5xx | reading |
|---|---|---|---|
| kios | 5.4% | 186 | hard 5 req/min; 503 `No available channel` is the usual shape, not 429 |
| antigravity | 17.5% | 2 | account quota (Google AI Pro) — cap this lane at ~2 |
| gemini | 15.4% | 42 | API key quota — cap this lane at ~3 |
| omop | 1.1% | 281 | 429 rare; hulunya labil (502/503), so retest before calling a model dead |
| 9r | 1.5% | 28 | local `127.0.0.1:20127`, no external RPM |
| olm / gonka / agentrouter | ≈0 | 0-108 | safe at 6-wide |

Treat the percentages as headroom, not as configuration: report them with the window they came from,
and re-read before promising a wider lane.

## Two-lane run when one provider dominates the clock

With `--workers 6` the unthrottled providers finish in ~1.3 min while kios alone needs ~4 min at
12.5s spacing, so the total is just the kios time and parallelism looks useless. Run the throttled
provider on its own thread instead of serialising it behind the fast lane:

- one thread per lane: fast providers (workers N, no limiter) + each `RATE_LIMIT` provider;
- lanes are independent, so wall clock = max(lane), not sum — measured plan 1.3 / 4.1 → ~4.1 min;
- merge per-provider results into a shared dict under a `threading.Lock`, then build the reports
  after `join()` so a slow lane cannot interleave writes into the state file;
- each lane keeps a ~3s gap between providers; the plan mode must print per-lane estimates, since
  "total" hides that one provider is the whole runtime.

The floor is arithmetic: 16 kios models × 12s = 3.2 min and no amount of concurrency changes it —
5 req/min is the constraint. Only sampling or a retry queue moves that number.

## Cron script

One self-contained python3 script per provider, run by system cron (not a Hermes cronjob — it must
survive gateway restarts and needs no LLM):

```
0 */3 * * * /usr/bin/python3 /root/omop-sync/omop_status.py >> /root/omop-sync/cron.log 2>&1
```

Script shape: load env from `/root/.hermes/.env` (key + `TELEGRAM_BOT_TOKEN`), find connection by
prefix, `sync-models`, test every model with `POST /api/models/test` (`{providerId: <prefix>,
modelId: <rest>}`, 25s timeout), write `history.jsonl` + `last-state.json` + `last-report.txt` +
`last-report.json`, then notify.

Flags worth keeping: `--plan` (resolve providers + model counts + time estimate, GETs only, no
model calls — the cheap way to prove the sweep is complete), `--no-sync`, `--no-notify`,
`--force`, `--delay`, `--workers`.

Pitfalls:
- Prove it runs in a bare cron environment: `env -i /usr/bin/python3 <script>` before trusting the
  schedule. A script that only works with your interactive `PATH` fails silently at 03:00.
- Keep `last-state.json` (id → ok/fail) so status flips can be reported; recomputing from
  `history.jsonl` alone loses the previous verdict after the file is rotated.
- Retest a failing model once before publishing it as dead: on this host `claude-opus-5.5*` failed in
  the batch and answered `ok` seconds later, and `mimo-v2.5-pro`/`glm-5.3-flash-UNSENSORED` flip
  ok↔fail between runs. A flip between two runs is upstream flakiness, not a broken model.
- Editing the script in place: targeted `patch` calls work; a full `write_file` overwrite can be
  refused as "last read with pagination" even after a re-read — if that happens, write the new
  version under a second filename and point cron at it rather than retrying the same write.

- Report format the user expects: see **Final Telegram shape** below (monospace `<pre>` table, MODEL · CTX · LAT only). The long emoji list was the earlier fallback and is no longer used for Telegram.

```
⚡ <PREFIX>
━━━━━━━━━━━━━━━━━━━━
🩺  Status Model
Pantauan layanan · pembaruan otomatis

🟢  model-a · 1M
🟡  model-b · 200k
🔴  model-c · 128k

🟢  Normal
🟡  Lambat atau tidak stabil
🔴  Offline
⚪️  Belum ada data

🔄 Tekan Segarkan untuk data terbaru
📊  14/19 online · 17 live · 1h live
```

- 🟢 ok & ≤6s · 🟡 ok but slower · 🔴 failed · ⚪️ never tested.
- `online` counts green only; `live` = succeeded at least once in 24h; `1h live` = within the hour.
  Keep the denominator equal to the models actually listed, not the raw upstream count, or the
  fraction contradicts the list above it.
- Send to Telegram via Bot API `sendMessage`. Default to notifying **only on change** (models
  added/removed, or ok↔fail flips); offer `--force` for an every-run digest. Eight pushes a day
  with no change is noise.
- Same file also feeds a portal page: write `last-report.json` with per-model `ok`/`latency_ms`/`ctx`
  so a dashboard can render it without re-probing.

### Final Telegram shape: two groups, one `<blockquote>`, HTML parse_mode

The long emoji list above is the plain-text fallback. The shape this user settled on (after
rejecting numbered lists, per-model `✓`/`✕`, and legend lines) is:

```html
<b>⚡ OMOP</b> · 20:15 WIB

<blockquote><b>✓ Online (6)</b>
big-pickle · 200k · 2.8s
cat-jam · 1M · 1.1s

<b>⌛ Timeout (13)</b>
claude-opus-5.5 · 200k · —
step-5-preview · 128k · —</blockquote>

📊  6/19 online · 6 live
```

- `parse_mode: HTML`, glyphs `✓ ~ ✕ ·` instead of 🟢🟡🔴⚪ — the user asked for the **smaller**
  symbols ("ganti emojinya yang kecil"); keep the emoji only in the plain-text `.txt` artifacts.
- Both group labels sit **inside** the single `<blockquote>`, bold, separated by one blank line —
  labels outside the quote get flagged and moved in. Header and `📊` summary stay outside.
- Per line `model · ctx · latency`; failures print `—` (a 502 returns in ~0.3s and quoting that as
  latency reads like a healthy fast model).
- No numbering: numbers were added, then removed on request. Do not re-add them.
- Group names are exactly `✓ Online (N)` and `⌛ Timeout (N)`. Everything not ok lands in the second
  group, so it also holds 502/404 — if the split must be literal, add a third `✕ Error` group instead
  of renaming Timeout.
- Telegram renders no `<table>`, no CSS, no font size — `<b> <i> <code> <pre> <blockquote>` is the
  whole vocabulary. When the user asks for "tabel HTML", clarify whether they mean the chat message
  (impossible) or an `.html` file (build it, attach as `MEDIA:`).
- HTML mode needs every model id escaped (`html.escape(..., quote=False)`) — a raw `<` or `&` in a
  name makes Bot API answer 400 and the whole run's notification is lost.

### Final Telegram shape: monospace `<pre>` table (settled preference)

After trying the grouped HTML, numbered lists, emoji lists, and the full `✓ Online / ⌛ Timeout` blockquote, the user settled on the **simplest** shape: one `<pre>` block per provider with three columns only — `MODEL · CTX · LAT`. No STATUS column, no per-model verdict glyphs, no legend, no numbering.

```html
<b>⚡ OMOP</b> · 21:00 WIB
<pre>
MODEL                    CTX    LAT
beam-UNSENSORED          1M     4.6s
big-pickle               200k   5.9s
deepseek-v4.1-flash-late 131k   5.0s
mimo-v2.5-pro            1M     9.8s
</pre>
📊  9/10 online
```

- Column widths: MODEL 24 chars (truncate with `[:24]`), CTX 6, LAT unpadded. Header row `MODEL  CTX  LAT`.
- `online` = green + slow (ok models), denominator = models actually listed.
- One message per provider (not one combined message) — 9 providers = 9 messages, sent with 2s gap.
- `parse_mode: HTML`, `<pre>` is the only formatting tag inside; no escaping needed for model ids inside `<pre>` (Telegram treats `<pre>` content as literal text, but escape `<`/`&` anyway to be safe).
- Latency prints `—` (em dash) when null/missing, never `0.0s` — a 502 returns in 0.3s and quoting that looks like a healthy fast model.

**Delivery target**: this user moved Telegram delivery from DM to a **group chat**. Set `TG_CHAT` to the group chat ID (negative number, e.g. `TG-GROUP-ID`), not the user's DM. The bot (`iskan_server_bot`) must be added to the group first; `can_join_groups: true` is required. Cron still runs as system cron (not Hermes cronjob) so it survives gateway restarts.

**Do not make extra API calls for examples.** When the user asks to "send an example" or "show the format", reuse data already on disk (reports/*.json, last-state.json) — do not re-probe models or re-sync just to generate a demo message. The user explicitly flagged this as wasteful ("jangan get request makan token buat contoh").

`--skip kios` keeps the `sync-models` call (catalog still updates) but drops the per-model tests; those
rows must render as ⚪️/“no data”, never 🔴. It trades detection for time (4.1 → 1.6 min here) and the
user should be told what stops being monitored. `--only <prefix,...>` is the cheap counterpart for
debugging one provider's format without spending the whole sweep.

## Cron digest is SUMMARY-ONLY — no model names (current preference)

The 15-min Hermes cron (`provider-status.py --tg-quote-full` → `to_tg_full()`) now sends **one ringkasan
per provider**, no model rows — the user asked to drop model names ("Edit hanya ringkasan saja, tanpa
menampilkan nama model"). The `MODEL CTX LAT` per-provider `<pre>` tables above are the OLD shape; the
cron digest is now:

```html
<b>📡 Provider status</b> · <i>13:51 WIB</i>
<blockquote><pre>
  PROVIDER       ON ALL OFF
  omop           5   9   4
  agy            8  20  12
  kios           5  18  13
  ...
--------------------------
  TOTAL            84 144  60
</pre></blockquote>
📊  16 provider · 144 model · 84 online
</pre></blockquote>
<p>Per-model latency/health still lives in `/root/omop-sync/reports/*.txt` + `*.json`; the Telegram digest
is deliberately summary-only so a full sweep (~7 KB) fits under Telegram's 4096-char cap in one message
without the `split_html()` chunker. The provider's `OFF` count = offline + no-data; a provider with
0 online (e.g. `oc/*-free`) is usually upstream quota, not a config error — verify with one real
`POST /api/models/test` before claiming the provider is dead.

### `--tg-quote-full` sends the ringkasan; test it offline first

Test a digest change by importing the module and rebuilding from `/root/omop-sync/reports/*.json` —
never by firing the live sweep (it costs minutes of upstream quota). A quick offline probe:
```python
ns = {}; exec(open('/root/.hermes/scripts/provider-status.py').read().split('if __name__')[0], ns)
# build fake results dict {prefix: {"models","tests","counts"}} then print(ns['to_tg_full'](results, ts, changed))
```
