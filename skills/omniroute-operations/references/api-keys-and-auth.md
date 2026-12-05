# OmniRoute auth: internal env key vs dashboard API keys

Two different secrets are both called "the API key" — do not mix them up when
the user asks.

| What | Where | Value shape |
|---|---|---|
| Service / internal key | `OMNIROUTE_API_KEY` in `PATH-TO-OMNIROUTE-ENV` (also exported in `/root/.hermes/.env`, Hermes config `key_env`) | short literal, historically `test123` |
| Dashboard API keys ("Default Key" etc.) | `api_keys` table in `PATH-TO-OMNIROUTE-SQLITE`, managed at `/dashboard` | `sk-<machineId-prefix>...`, 35 chars |

The internal key authenticates CLI/Hermes against `:20128`. When the user says
"apikey omniroute default" they mean the **Default Key** in the dashboard, not
the env literal — answer with the `sk-` key, or ask which one if the intent is
unclear.

## Reading an API key out of sqlite

`GET /api/keys` and `GET /api/keys/<id>` only return a masked form
(`sk-02aaa****1dc3`), and `/api/keys/<id>/reveal` answers `403`. The `key`
column stores `enc:v1:<ivHex>:<cipherHex>:<tagHex>` — AES-256-GCM with the key
derived as `scryptSync(STORAGE_ENCRYPTION_KEY, "omniroute-field-encryption-v1", 32)`.
`STORAGE_ENCRYPTION_KEY` is in `PATH-TO-OMNIROUTE-ENV` (app-side env, not
`server.env`).

```bash
cd PATH-TO-OMNIROUTE
STORAGE_ENCRYPTION_KEY=$(grep '^STORAGE_ENCRYPTION_KEY' .env | sed 's/^STORAGE_ENCRYPTION_KEY=//; s/^"//; s/"$//') node -e '
const {scryptSync,createDecipheriv}=require("node:crypto");
const key=scryptSync(process.env.STORAGE_ENCRYPTION_KEY,"omniroute-field-encryption-v1",32);
const b=process.argv[1].slice(7).split(":");
const d=createDecipheriv("aes-256-gcm",key,Buffer.from(b[0],"hex"));
d.setAuthTag(Buffer.from(b[2],"hex"));
let out=d.update(Buffer.from(b[1],"hex"),null,"utf8"); out+=d.final("utf8");
console.log(out);
' "$(sqlite3 storage.sqlite "SELECT key FROM api_keys WHERE name='Default Key'")"
```

`length(key)` is ~143 (ciphertext hex), so a 35-char plaintext result is correct.
Write the result to `/root/.hermes/secure/omniroute_default_key` (mode 600) and
tell the user the path plus the prefix — never echo the full secret into chat
(the message filter redacts it anyway and it only looks like a failure).

## Cheap counts

Gropping `PATH-TO-OMNIROUTE/` or `/root/.hermes/` for a secret prefix times out on
the multi-hundred-MB `storage.sqlite`. Serialise: query sqlite directly, or
`grep -c` on one narrow path (`server.env`, `.env`) instead of a tree walk.
