# LeakOSINT HTTP API contract

Endpoint: `POST https://leakosintapi.com/` (POST only, single URL, no path).

## Request

```json
{
  "token":   "<LEAKOSINT_API_TOKEN>",
  "request": "query — email, phone, NIK, name, username",
  "limit":    300,
  "lang":     "id",
  "type":     "json"
}
```

- `limit` must be in **100–10000**. A value below 100 returns
  `{"Error code":"The limit value is incorrect. Enter a number from the range 100 to 10000.","Status":"Error"}` —
  use `limit: 100` when probing; never probe with `limit: 1`.
- `lang` drives the human-readable `InfoLeak` blurbs (`id` for Indonesian).
- Timeout: allow 25–40 s; queries with a high `limit` return megabytes.

## Response

```json
{
  "List": { "<DatabaseName>": { "InfoLeak": "...", "Data": [ {"field": "value"} ] } },
  "NumOfDatabase": 40,
  "NumOfResults": 100,
  "free_requests_left": 96,
  "price": 0,
  "search time": 0.07
}
```

- `List` holds one key per breached database; each `Data` entry is a flat `{field: value}` record with **heterogeneous field names per database** — render generically (`for k, v in record.items()`), never against a fixed schema.
- No hits: `List` contains a `No results found` key (not an empty dict).
- Errors arrive as `{"error": "..."}` or `{"Error code": "...", "Status": "Error"}` — handle both keys.
- Rate limiting on garbage requests: `"You have made too many requests that have invalid data. You will be able to make requests again in N seconds."` Wait out N; for bulk work switch to the service's file-search mode.

## Telegram delivery shape that works

- One message per database page, chunked at ~3800 HTML chars, inline Prev/Next cached by `message_id`.
- Also send the full plain-text report as a `.txt` document (`=== HASIL PENCARIAN OSINT ===`, query line, then `Database:` sections), then delete the temp file. Users want the downloadable artifact, not only paged chat text.
- Keep a per-user ledger in SQLite (`user_id`, `username`, `full_name`, `requests`, `balance`) and decrement balance per search; it is the only visibility into abuse and remaining quota.

## Offline parse test (no quota spent)

Save one real response to a file once, then exercise every branch before restarting the service:

```python
import importlib.util, json
spec = importlib.util.spec_from_file_location('bot', 'bot.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
data = json.load(open('/tmp/leak.json'))
pages, full = m.parse_report(data)                       # success
m.parse_report({'error': 'bad token'})                   # error branch
m.parse_report({'List': {'No results found': True}})     # no-hit branch
```

Prefer this over live `/search` traffic: zero requests, and it catches the return-shape crashes that make a bot look dead.
