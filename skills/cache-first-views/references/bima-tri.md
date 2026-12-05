# Tri bimatri — x-imi-hash/oauth/uid + OTP session

Tri bimatri `bimaplus-api.ioh.co.id/api/v2` uses per-request derived headers; a captured fetch block expires within seconds.

## Endpoint

- Base: `https://bimaplus-api.ioh.co.id/api/v2`
- Dashboard: `POST /dashboard/get/v4` body `"{}"`, `Content-Type: application/json`
- Guest: `POST /token/guest` body `{}`
- OTP send: `POST /otp/send/v1` body `{"msisdn":"62...","action":"register"}`
- OTP validate: `POST /otp/validate/v1` body `{"transid":"...","otp":"123456"}`

## Required headers (all computed per-request)

`authorization: 642d1cc69d90666962726e`, `x-deviceid`, `x-devicename: Windows PC (Windows)`, `x-faiid`, `x-imi-app-os: BROWSER`, `x-imi-appversion: 5.2.0`, `x-imi-channel: PORTAL`, `x-imi-language: ID`, `x-imi-servicekey: FPi7ZP3Jy8Uv3KBd4QeG`, `x-imi-tokenid: <JWT 604>`, `x-imi-uid`, `x-imi-hash`, `x-imi-oauth`, `x-imi-version: 5.2.0`, `Origin: https://bimatri.ioh.co.id`, `Referer: https://bimatri.ioh.co.id/`

## Derivation (verified)

```
odd(s) = s[0::2]                          // every even-index char
bodyStr = "{}"                             // JSON.stringify({})
oauth   = SHA512("REQBODY=" + bodyStr + "&SALT=" + odd(tokenId))
hp      = "parent$BROWSER$5.2.0$" + tokenId
hash    = SHA512(hp + "&SALT=" + odd(uid))
uid     = YYYYMMDDHHMMSS + msec(3) + rand(100-999)  // 20 digits, e.g. 20261005235957477284
```

`tokenId` is the JWT from guest or OTP validate. `oauth` is stable for a given token+body; `hash` and `uid` change every request. Replay a static `x-imi-hash`/`x-imi-uid` pair succeeds only once if at all — recompute on every fetch.

## Enquota 1:1 defaults

`deviceId: 56826f1045584651bc499d268febea91`, `deviceName: EnQuota Terminal (Linux)`, `serviceKey: FPi7ZP3Jy8Uv3KBd4QeG`, `authorization: 642d1cc69d90666962726e`, `x-devicename` matches `deviceName`, `x-imi-app-os: BROWSER`, `x-imi-appversion/x-imi-version: 5.2.0`, `x-imi-channel: PORTAL`, `x-imi-language: ID`. `normalizePhone` strips non-digits then emits `national (08…)`, `international (628…)`, `clean (8…)` with `isValid = clean.startsWith('8') && 9 <= len <= 13`; `0896` is in `PREFIX_MAP`/`FRAGMENTLIST [895,896,897,898,899]`. OTP send uses `{msisdn: international, action: 'register'}`; `action: 'login'` rate-limits (`10011`). Distinguish `10005` (HLR rejects MSISDN — hangus/belum registrasi/porting, not a format bug) from `10001` (token) and `10011` (rate-limit).

## Enquota getQuota parsing

`dash = body.data`, `packages = dash.packdata.packageslist || []`; per `pkg` read `PackageName/ServiceName` + `EndDate/expMsg`, per `q in pkg.Quotas` compute `rem = remainingQuota ?? rawRemainingQuota`, `tot = quota ?? initialQuota ?? rawInitialQuota ?? rem`, emit when `rem>0 || tot>0` with `exhausted = !(rem>0)`, format `SMS` as `SMS`, `MIN`/`VOICE` as `min`, otherwise `MB/DATA` as `GB` when `>= 1024` else `MB` and append ` (habis)` when exhausted, emit `{name, type, category, remainingQuota: rem, quota: tot, quotaUnit, benefitType, remainingFormatted, exhausted, validUntil}`. `cek` writes `cache.json` only on `status:"0"` and returns `{provider: 'TRI', items, totalRemainingFormatted, raw: dash}`; `cache` derives the same `items` so both render exhausted as dimmed `opacity-60` cards.

## Session and storage

- `session.json` (600): `{phone, msisdn, authToken, userType: GUEST|SUBSCRIBER, deviceId, cookies, faiId, updatedAt}`
- `otp_pending.json` (600): `{msisdn, phone, transId, createdAt}` — prevents duplicate `/otp/send`
- `auth.json` compat mirror of the above for legacy `cek` paths; keep in sync on guest init and OTP success.
- `cache.json`: only write on `status:"0"`; never overwrite with `status:"1"`/`10001`/`Authentication failed`
- Expose `GET /api/tri/status`, `POST /api/tri/login`, `POST /api/tri/verify`, `POST /api/tri/logout`, `GET /api/tri/cache`, `GET /api/tri/cek` — all recompute headers via the same builder.

## Verification

- `SHA512(REQBODY={}&SALT=odd(token))` equals captured `x-imi-oauth` (e.g. `34fb1659...`).
- `SHA512(parent$BROWSER$5.2.0$token&SALT=odd(uid))` equals captured `x-imi-hash` for that `uid`.
- Replay exact captured block returns `200 {"status":"1","code":"10001"}` when the server has invalidated the token before `exp` — this confirms staleness, not a bad derivation.
- Two consecutive `cek` calls produce different `x-imi-uid`/`x-imi-hash` but identical `x-imi-oauth`.

## Pitfalls

- Computing `odd` incorrectly (step 1 vs 2) breaks both oauth and hash — keep `s[0::2]`.
- Using a stale `uid` with a fresh `hash` or vice versa — generate `uid` first, then derive `hash` from it in the same call.
- Sending OTP without a guest token — call `/token/guest` to seed `authToken` first.
- Treating chat-truncated `eyJ...5ilQ` (len 128 preview) as the full token — check `len 604` on disk.
