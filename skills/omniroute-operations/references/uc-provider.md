# UC (uncensored.com) Web-Cookie Provider

## Provider Identity

- OmniRoute provider id: `uc`
- Prefix in model ids: `uc/` and `ucn/` (non-uncensored variant)
- Catalog category: `web-cookie`
- Add command: `omniroute providers add uc` — but this starts an OAuth flow that does not exist for `uc`.
- OmniRoute also ships `uc-direct` (category `api-key`) — a separate entry with a bare API key, not the cookie version.

## The Three Required Credentials

Unlike a standard API-key provider, `uc` requires three pieces:

1. **`__client` cookie** — a long Clerk session cookie from `app.uncensored.com`.
2. **`sessionId`** — the Clerk session id (`sess_...`).
3. **`uid`** — the Clerk user id (UUID, e.g. `UUID-EXAMPLE`).

All three come from the same Clerk cookie set obtained by logging into `app.uncensored.com` in a browser.

## Installation: Write Directly to SQLite (NOT via PATCH API)

The OmniRoute REST API encrypts `provider_specific_data` values via `STORAGE_ENCRYPTION_KEY` before
writing them to the DB. Since `__client` must be stored plaintext for the gateway to read it as a
cookie header, the PATCH API will encrypt the value and the gateway will never read it correctly.

Therefore the ONLY supported installation path is a direct SQLite write:

```python
import sqlite3, json

K = open('/root/.hermes/.env').read()
import re
omni_key = re.search(r'OMNIROUTE_API_KEY=(.+)', K).group(1).strip()

con = sqlite3.connect('PATH-TO-OMNIROUTE-SQLITE')
cur = con.cursor()

# 1. Get the UC connection id
conns_req = requests.get('http://127.0.0.1:20128/api/providers',
    headers={'Authorization': f'Bearer {omni_key}'}).json()
uc_conn = next(c for c in conns_req['connections'] if c['provider'] == 'uc')
uc_id = uc_conn['id']  # e.g. 'UUID-EXAMPLE'

# 2. Write __client + uid + sessionId directly to DB (no API PATCH)
psd = json.dumps({
    "__client": "<full cookie string from browser devtools>",
    "uid": "<uid from __session JWT payload>",
    "sessionId": "<sess_... from __session JWT payload>",
    "autoSync": True,
    "autoFetchModels": True,
    "connectionTestModel": "claude-opus-48-uncensored"
})
cur.execute("UPDATE provider_connections SET provider_specific_data=? WHERE id=?", (psd, uc_id))
con.commit()

# 3. Verify
cur.execute("SELECT provider_specific_data FROM provider_connections WHERE id=?", (uc_id,))
psd_loaded = json.loads(cur.fetchone()[0])
assert '__client' in psd_loaded, "__client not written!"
print("OK — __client present in DB, length:", len(psd_loaded['__client']))
```

**Restart is required** (`systemctl restart omniroute`) after the DB write for the gateway to re-read the credentials.

## How to Extract the Credentials from Browser Cookies

1. Log into `https://app.uncensored.com` in a real browser.
2. Open DevTools → Application → Cookies → `app.uncensored.com`.
3. Copy these three values:

   | Cookie name | Where it's used |
   |---|---|
   | `__session` | Decode the JWT payload (base64url) to extract `uid` (field `uid`) and `sid` (field `sid`, format `sess_...`). Paste the FULL cookie string (all `__session=eyJ...`) into `__client`. |
   | `__client_uat` + `__client_uat_<hash>` | Append to the `__client` value as additional cookie lines. |
   | `clerk_active_context` | Also append as a cookie line. |

4. Decode the JWT: split on `.`, take the middle segment, add `=` padding, `base64.b64decode()`, `json.loads()`.
5. Pass the full cookie string as a single `__client` value in the DB write above.

**User sends cookies in chat**: when the user pastes cookies into Telegram chat, treat them as transient input
— decode the `__session` JWT to get `uid` and `sessionId`, construct the full `__client` string, then write
directly to SQLite. Never echo the cookie value back to the user.

## Verify After Install

After DB write + restart, test with one real chat completion:

```python
r = requests.post('http://127.0.0.1:20128/v1/chat/completions',
    headers={'Authorization': f'Bearer {omni_key}', 'Content-Type': 'application/json'},
    json={'model': 'uc/claude-opus-48-uncensored',
          'messages': [{'role':'user','content':'Reply one sentence. 2+2=?'}],
          'max_tokens': 80},
    timeout=120)
print(r.status_code, r.text[:300])
```

If still `401 uc_unconfigured` after the DB write, the credentials have likely expired
(the `__session` JWT has an `exp` field; OmniRoute revalidates on every request).
The user must log in again and re-extract the cookies.

## Known Issues

- `POST /api/providers/{id}/test` returns `{"valid":true}` even when chat returns
  `401 uc_unconfigured` — it only tests the credential handshake, not the actual cookie freshness.
- `POST /api/providers/{id}/test-message` is excluded for `uc` type:
  `{"error":"Skipped: web-session providers are excluded from chat probes"}`.
- The CLI test (`omniroute providers test <id>`) may say `valid: true` while chat still 401s — always
  verify with a real chat completion.
- Cookie TTL is short — the `__session` JWT typically expires in hours. Long-term use requires
  periodic re-authentication via browser.
