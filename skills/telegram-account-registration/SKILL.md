---
name: telegram-account-registration
description: Use when registering or verifying Telegram accounts/numbers.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [telegram, otp, phone-number, userbot, account]
    related_skills: [telegram-userbot-multimodule, telegram-userbot-relay]
---

# Telegram Account Registration & Number Acquisition

How to create / verify Telegram accounts (including accounts destined for a server-side Telethon session) without wasting time on methods that are structurally dead.

## When to Use

- The user asks how to register a Telegram account, get an OTP, or find a free/virtual number.
- A registration hits the paid-SMS wall ("must buy Premium to receive the code").
- A new account is needed for a server-side Telethon userbot or bot.

## Ask this first

"Daftar telegram tanpa bayar" is ambiguous. Pin the goal in one clarify call before answering:

- new account without a phone number,
- free Telegram Premium (vs the Rp75k/mo subscription),
- a bot/userbot without OTP cost,
- an extra account on the server.

Each has a different answer, and the wrong one reads as "you did not understand the question". Default reading in Indonesia: gratis OTP / verify without paying.

## Paid-verification reality (do not deny it)

Telegram returns the constructor `auth.sentCodePaymentRequired` when it judges SMS cost in the user's country/provider too high — the user must buy Premium before the code is sent. Indonesia hits this on some providers. It is official API behaviour, not a myth or a scam, so never answer "Telegram is free, that does not exist".

Escape hatches, in the order worth trying:

1. **Call me** — the voice-call option appears after ~30–60 s on the code screen; voice is cheaper so it often skips the payment flag.
2. **Code to an existing app session** — if the number is already logged in on another device, the code arrives as a normal Telegram message (free). Log the new device in from the old one.
3. **QR / Link Desktop Device** — `Settings → Devices → Link Desktop Device`. Zero OTP.
4. **Login email**, if attached to the account.
5. **Non-VoIP foreign number** — a US eSIM trial (T-Mobile Network Pass 90-day, US Mobile 10-day) is a real mobile number whose SMS cost is cheap for Telegram, so it usually skips Premium. Needs eSIM-capable phone + US IP at signup.
6. **Per-OTP rental** (Republic SMS etc., ~Rp1.4–1.7k per Indonesian number) — cheaper than Premium for one or two accounts, but rented numbers get recycled.

## Numbers that never work

- VoIP apps: TextNow, Talkatone, Burner, 2ndLine, most "free number" apps. Telegram blocks them at signup.
- Public free-inbox sites (receive-sms-online, sms24, quackr, temp-number, 5sim free tier): inboxes are public, so even a number that slips through leaves the login code readable by anyone — the account is hijackable within minutes. Usable only for throwaway/test accounts.
- "OTP bypass" APKs, modded clients, Premium-gift OTP sellers — scams or malware. Say so plainly.

## Enumerating free public numbers (throwaway attempts only)

Scrape the country page, then check each number's inbox history: no Telegram message at all means unused; any Telegram message means someone else's account already owns it. `scripts/list_public_numbers.py` collects candidates (number + inbox URL) from temp-number.com, quackr.io and receivesmsonline.net.

Hit rate on public VoIP numbers is roughly 1 in 10–15, and say so up front instead of letting the user burn an hour. For anything meant to live longer than a day, the honest answer is one real SIM (perdana 5–15rb, keep it, warm it up 3–7 days on a handset before linking the server session).

## PITFALL: never probe numbers with the production API_ID

`SendCode` / `SignUp` attempts are rate-limited per **API_ID**, not just per number. Probing with the credentials from a live userbot's `.env` earns that API_ID a `FloodWaitError` in the tens of thousands of seconds (hours+) and takes the userbot offline for login-adjacent work. Use a throwaway API_ID/API_HASH (my.telegram.org) for number testing, and stop at the first `FloodWaitError` — do not rotate through more numbers on the same key.

## Telethon mechanics that bite

- `TelegramClient(StringSession(), api_id, api_hash)` with no phone, entered via `async with` / `await client.start()`, prompts on stdin (`Please enter your phone (or bot token):`) and dies with `EOFError` in scripts. Use `await client.connect()` … `await client.disconnect()` for raw API calls.
- There is no client-side "is this number registered" request in current Telethon (`CheckPhoneRequest` does not exist). `SendCodeRequest`'s `phone_registered` is the only signal and it costs an SMS. Prefer the inbox-history check when you only need "is this number free".
- `SentCodePaymentRequired` may not be importable from `telethon.tl.types.auth` in pinned versions — detect the payment flag by response class name (`type(r).__name__`) instead of importing the constructor.
- Adding an account to the server never needs a second OTP: register/log in on a handset first, then move the `.session`, or log in on the server with the code that arrives in the already-logged-in app.

## Delivery style for this user

Indonesian, informal, direct. State the realistic hit rate and the one paid option that is genuinely cheaper, then a short recommended order of attempts. No "trik" framing that hides a paywall, and never claim a number works without having actually sent a code and seen it arrive.
