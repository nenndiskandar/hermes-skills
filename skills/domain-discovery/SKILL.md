---
name: domain-discovery
version: 1.0
author: hermes-agent
license: MIT
description: Find user-specified available domains and suggest.
hermes:
  tags: [domain-discovery, registration, availability]
  related_skills: []
---

# Domain Discovery

Find and suggest available domains that match the user's stated criteria, then guide registration.

## When to Use

Find and suggest available domains matching user-specified themes, lengths, and patterns. Use when users ask for domain ideas (e.g., "Cari domain 4 huruf bro" or "domain kimia tersedia") and need registration guidance.

## Procedure

1. **Extract criteria from user request** — length (digits vs letters vs mixed), theme (chemistry, brands, etc.), TLD (.my.id, .com, etc.). If ambiguous, ask one clarifying question; don't guess.
2. **Generate candidate list** — brainstorm 15-30 candidates across the theme before checking availability. Include varied styles: formula-style, word-style, repeated-char, numeric.
3. **Check availability in batch** — use DNS resolution (`socket.gethostbyname` in Python) to test all candidates in one script. Non-resolving = likely available.
4. **Report results** — list available domains grouped by theme/style with one-line notes on meaning. Recommend top 3.
5. **Provide registration path** — name accredited registrars, price range, and any residency/doc requirements for the TLD.

## Always-on rules

- **Distinguish digit vs letter**: "4 digit" = numbers only (1234). "4 hurup/letter" = alphabetic (abcd). "4 karakter" = either. Misinterpreting this wastes the whole response.
- **Theme pivot**: if user says "coba dari nama kimia" (try chemical names), pivot fully to that theme. Don't fall back to generic numbers. Check chemical formulas match the requested length — h2o=3 chars, ch4=3, h2o2=4, c2h6=4. Never dump all formulas when length is constrained.
- **Match length exactly**: a 4-character request means 4 characters, not 3 (h2o) or 5.
- **Batch availability checks**: never check domains one-by-one via web form. Script it (Python socket.gethostbyname in one pass).
- **Never guess availability**: DNS non-resolution is a strong signal but not proof. Say "likely available" and point to registrar for final check.
- **Respect user's language**: respond in the user's language mix (Indonesian-English is fine). Keep it short — a one-line answer for a one-line request, but never so terse you drop the theme they asked for.

## Pitfalls

- **RDAP doesn't work for .my.id**: `rdap.pandi.id` returns 404 for all queries including known-registered domains. Use DNS resolution instead.
- **`whois` CLI may not be installed**: use Python `socket.gethostbyname()` for availability probing.
- **Numeric-only domains are mostly taken**: 1111, 1234, 8888, 9999 patterns get registered early. Don't lead with these unless verified free.
- **Chemistry formulas vary in length**: h2o=3, ch4=3, h2o2=4, c2h6=4. Match the requested length, don't just dump all formulas.
- **Don't answer a theme request with a non-themed suggestion**: if user asks for chemistry names, giving "1111.my.id" is a miss. Pivot to the theme.

## References

- `references/my-id-registry.md` — PANDI .my.id rules, registrars, pricing, availability-check method
