# Telkomsel MyTelkomsel — CIAM OTP + TDW native (no binary)

Port of the Go Telbot Core Engine to TypeScript/Node, same pattern as Tri: CIAM login then TDW data.

## Endpoints

- CIAM base: `https://ciam.telkomsel.com`, realm `tsel`
- Request OTP: `POST /iam/v1/realms/tsel/authenticate?authIndexType=service&authIndexValue=phoneLogin` with empty body
- Submit OTP: same URL with `{authId, callbacks: [PasswordCallback, ConfirmationCallback]}`
- Authorize: `GET /iam/v1/oauth2/realms/tsel/authorize?client_id=...&nonce=true&redirect_uri=https://my.telkomsel.com/web/callback&response_type=code&scope=profile openid phone identifier` (`redirect: manual`, read `Location: ...?code=`)
- Token: `POST /iam/v1/oauth2/realms/tsel/access_token?client_id=...&client_secret=...&code=...&grant_type=authorization_code&redirect_uri=...` with empty body
- TDW base: `https://tdw.telkomsel.com`
- Profile: `GET /api/attributes/getprofile`
- Loyalty: `GET /api/subscriber/loyalty-info`
- Balance: `GET /api/subscriber/profile-balance`
- Quota: `POST /api/subscriber/v5/bonuses` body `{isPrepaid: true, location: '', roaming: false}`
- Offers: `POST /api/offers/recommended/v2` body `{isPrepaid: true, page: 'dashboard', isCorporate: false, fetchSpecialAreaPackage: true, isRoaming: false}`

## Required request-OTP headers (all of them)

`User-Agent: Mozilla/5.0 Chrome/145`, `Accept: application/json`, `Dnt: 1`, `Sec-Ch-Ua-Mobile: ?0`, `Origin: https://my.telkomsel.com`, `Referer: https://my.telkomsel.com/`, `Sec-Fetch-Site/Mode/Dest: same-site/cors/empty`, `Am-Phonenumber: +<international>`, `Am-Clientid: <app client id>`, `Am-Send: otp`, `Content-Type: application/json`, `Sec-Ch-Ua`, `Sec-Ch-Ua-Platform: Windows`, `Accept-Language: id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7`, `Priority: u=1, i`. Submit OTP uses the same set plus `Cookie: amlbcookie` and `Am-Clientid` (no `Am-Phonenumber`/`Am-Send`).

## Flow

```
1. POST authenticate (+international, Am-Send otp) -> {authId} + set-cookie amlbcookie -> save otp_pending {msisdn, transId: authId, amlb}
2. POST authenticate {authId, callbacks: [{PasswordCallback: IDToken1=otp}, {ConfirmationCallback: IDToken2=0}]} -> {tokenId} + iPlanetDirectoryPro
3. GET authorize (Cookie: amlbcookie; iPlanetDirectoryPro=tokenId, redirect manual) -> Location code
4. POST access_token (code, client_secret) -> {access_token, id_token}
5. Derive accessAuth/authorization -> save session -> prime cache (profile+loyalty+balance+bonuses)
```

## Crypto (EVP + AES-128-OFB)

```
 evp(password='production', keyLen=16, ivLen=16): MD5 loop over (prevHash + password) until 32 bytes
 enc(payload): AES-128-OFB(key, iv) -> base64
 ts = ISO8601 truncated to seconds + 'Z'
 accessAuth  = 'Bearer ' + enc(JSON {accessToken, timestamp: ts})
 authorization = 'Bearer ' + enc(JSON {token: id_token, timestamp: ts})
```

## TDW headers (per request)

`accept/accept-language`, `accessauthorization: Bearer <accessAuth>`, `authorization: Bearer <authorization>`, `authserver: 2`, `channelid: WEB`, `content-type: application/json`, `dnt: 1`, `hash: <28 hex>`, `language: id`, `mytelkomsel-web-app-version: 2.0.0`, `origin/referer: my.telkomsel.com`, `sec-ch-ua*`, `sec-fetch-*`, `transactionid: A<yyMMddHHmmss>000000148700`, `user-agent: Chrome/145`, `web-msisdn: <international>`, `x-device: <uuid>`. Retry 3x with backoff; 401 means token expired (re-login via OTP), 429 means back off.

## Quota parsing

`data.userBonuses[]` -> per `class` read `bonusList[]` -> emit `{name: class + ' - ' + (name || bucketdescription), remainingFormatted: remainingquota, validUntil: expirydate}`. Prime `cache.json` on verify success with `{fetchedAt, phone, msisdn, profile, loyalty, balance, quota: {groups}, items, totalRemainingFormatted}` so tab open renders without upstream.

## Session and storage

- `session.json` (600): `{phone, msisdn, fullPhone, provider, brand, userType: PENDING|SUBSCRIBER, accessAuth, authorization, accessToken, idToken, xDevice, hash, webAppVersion, cookies, pendingAuthId, pendingAmlb, updatedAt}`
- `otp_pending.json` (600): `{msisdn, phone, transId, amlb, createdAt}`
- `auth.json` compat mirror (msisdn, xDevice, hash, accessAuth, authorization, tokens)
- `cache.json`: only overwrite on TDW `status 00000`; surface `WAUB02008`/401 as amber re-login, never as empty quota.
- Endpoints: `GET /api/telkomsel/status|cache`, `POST /api/telkomsel/login|verify|logout`, `GET /api/telkomsel/cek` (native when session has accessAuth/authorization, legacy Halo cookie fallback otherwise).

## Verification

- `npx tsc -p tsconfig.json` clean and `dist/providers/telkomsel.js` imports (`TelkomselProvider` truthy).
- `node dist/index.js detect 0811xxxxxxx` reports Telkomsel SUPPORTED.
- `GET /api/telkomsel/status` shows `{hasToken, hasCache, pending}`; no `spawn telbot` string remains in source.

## Pitfalls

- Sending a minimal header set gets `432` while the same call via curl with full headers gets `200` — always replay the full set above.
- `authorize` must use `redirect: manual` — following the redirect loses the `code` in `Location`.
- Generating `authorization` from the wrong token shape (`{token}` vs `{accessToken}`) breaks every TDW call — keep the two payloads distinct.
- Forgetting `web-msisdn`/`x-device`/`hash` on TDW yields auth-shaped errors with valid tokens.
