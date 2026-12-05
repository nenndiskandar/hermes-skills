# agy CLI native authentication & account transplant

Status legend: ✅ = verified working on this host; ⚠ = open gap — do not assume, do not retry blind.

## Auth modes (the `agy` login menu)

1. **Google OAuth** — interactive browser flow (PKCE), redirect `https://antigravity.google/oauth-callback`, client `1071006060591-tmhssin2h21lcre235vtolojh4g403ep.apps.googleusercontent.com`. Needs a real browser session per Google account.
2. **Use a Google Cloud project** — client `884354919052-36trc1jjb3tguiac32ov6cod268c5blh.apps.googleusercontent.com`; same browser requirement. ✅ tested to FAIL for the Antigravity free-tier accounts: it routes to Agent Platform (aiplatform), which answers "Agent Platform API has not been used in project aicode-consumers". Don't pick this mode for these accounts.
3. **API-key mode** (`modelProvider: "gemini"` + `GEMINI_API_KEY` + `GOOGLE_GEMINI_BASE_URL`) — ✅ the working path on this host; see SKILL.md for the config.

## Token storage (⚠ the transplant blocker)

- agy reads its OAuth token from the **gnome-keyring Secret Service** (`/org/freedesktop/secrets/aliases/default`).
- On a headless server the default collection does not exist and gnome-keyring refuses to create one without a GUI prompter (`PromptDismissedException` / "Prompt dismissed"). agy then logs `composite_token_storage.go: Failed to load stored token from keyring, falling back to file storage` and proceeds to file storage.
- The file-fallback path and format are **not yet identified**: `PATH-TO-AGY-AUTH` holding a standard `{access_token, token_type, refresh_token, expiry}` JSON is NOT picked up (verified — agy still reports "authentication required"). Don't retry that shape; find the real path first (the `PATH-TO-AGY-CONFIG/` directory is a candidate area — `plugin-secrets.json` for plugin auth already lives there).
- Consequence: moving the 5 OmniRoute agy accounts into native agy login requires either (a) one interactive `agy` login per account with a real browser, or (b) identifying the file-storage path/format. Until then the OmniRoute /v1beta bridge is the only working agy path.

## Token transplant recipe (validated up to the storage step)

1. **Decrypt OmniRoute tokens** ✅ — `provider_connections.access_token` / `refresh_token` are `enc:v1:<iv_hex>:<ct_hex>:<tag_hex>`, AES-256-GCM, key = `scryptSync(STORAGE_ENCRYPTION_KEY, "omniroute-field-encryption-v1", 32)` with `STORAGE_ENCRYPTION_KEY` from `PATH-TO-OMNIROUTE-ENV`. Decrypt with Node's crypto (createDecipheriv, authTagLength 16) — a Node one-liner in scratch is the fastest path.
2. **Refresh with the CLI client** ✅ — the OmniRoute-stored refresh token works against agy CLI's own embedded client: `POST https://oauth2.googleapis.com/token` with `client_id=1071006060591-tmhssin2h21lcre235vtolojh4g403ep.apps.googleusercontent.com`, `client_secret=GOCSPX-REDACTED`, `grant_type=refresh_token`. The other secrets embedded in the binary (`GOCSPX-REDACTED`, `GOCSPX-REDACTED`) belong to other clients and return `invalid_client` with this id.
3. **Store into agy** ⚠ — open; see the storage section above.

## Recovering embedded OAuth client creds from a Go binary

Google CLI tools embed public native-app OAuth clients (public by design, PKCE). Recover them with `strings` over the binary: search `GOCSPX-REDACTED` for secrets and `\d+-[a-z0-9]+\.apps\.googleusercontent\.com` for ids. Pair id↔secret empirically — test each secret against the target client_id with a refresh-token call; `invalid_client` = wrong pair. String-table proximity is unreliable for pairing (verified: nearest-string matching pointed at the wrong secret).
