# Inspecting OmniRoute models and provider connections

Use when asked which models (e.g. AGY, Gemini, Claude, freepi) are actually available, or whether a
provider is healthy. The authoritative answer is the gateway's own `/v1/models`, cross-checked against
`provider_connections`; the cached catalog in `key_value` alone is not enough (it contains hidden and
stale entries).

## 1. Get a usable API key without printing it

`api_keys.key` stores an encrypted value; the `Default Key` row with `manage` scope is sufficient.
OmniRoute encrypts stored fields as `enc:v1:<iv_hex>:<ciphertext_hex>:<authTag_hex>` (AES-256-GCM).
The AES key is derived from `STORAGE_ENCRYPTION_KEY` (in `PATH-TO-OMNIROUTE-ENV`) with scrypt:
salt `omniroute-field-encryption-v1`, 32-byte output, n=16384, r=8, p=1. Append the 16-byte auth tag
to the ciphertext before GCM decryption. Use a short Python one-liner/script that keeps the plaintext
token in a variable and passes it directly as the `Authorization: Bearer` header to
`http://127.0.0.1:20128/v1/models`.

Never echo the token into logs, chat, or a shell command line; never write it to a file.

## 2. Cross-check provider health from SQLite (read-only)

`provider_connections` has the per-account truth: `provider`, `name`, `test_status`, `is_active`,
`expires_at`, `last_tested`, `synced_models_at`, and `provider_specific_data` (JSON). That JSON carries
`excludedModels` and `antigravityFamilyRateLimitedUntil`; a model can be absent from `/v1/models`
because the provider excluded it or its family is in a rate-limit window, not because the account is
broken. Report both the connection state and those exclusions/limits when asked about a provider.

`key_value` holds catalogs under provider-named keys (`gemini`, `agy`) and per-connection model data
under `<connection_id>:<provider>`. Useful for explaining *why* a model is hidden (`isHidden` /
`hiddenModalities`) — do not use it as the availability answer by itself.

## 4. Cooldown and rate-limit semantics

A live `429` whose body says `All credentials for model X are cooling down` (code `model_cooldown`,
plus `credentials_cooling: N`) means every credential serving that model is in a local cooldown window —
not that the account is dead. `provider_connections.rate_limited_until` / `backoff_level` stay `0`/`NULL`
in that state, so do not diagnose from those columns alone; the count of active connections for the
provider is what tells you whether the pool can ever recover (`credentials_cooling: 1` with one
connection = the model is unavailable until the window ends).

AGY (Antigravity) rate-limits are tracked **per family**, not per model: `provider_specific_data`
`antigravityFamilyRateLimitedUntil` holds separate `claude` and `gemini` timestamps, so a Gemini
family window can be open while Claude models still work. Adding a second account for the same
provider is the real fix for a single-credential pool; a cooldown on one account does not imply the
same limit on a direct Gemini API key, because they are different endpoints and different quotas.

## 5. Read prefixes correctly

- `agy/…` = Antigravity account, `gemini/…` = direct Gemini API key, `freepi-*/*` = local bridge VMs,
  `auto/…` = virtual combos, `no-think/…` = variant wrappers.
- A model excluded on one provider is often still served by another (e.g. `gemini-4-*` / `*argon*`
  excluded on AGY but present under `gemini/`). Check the whole `/v1/models` list before saying a
  model is unavailable.
- Report compactly: total model count, then the requested provider's model names grouped, then any
  active exclusion or token expiry caveat. No narrative.
