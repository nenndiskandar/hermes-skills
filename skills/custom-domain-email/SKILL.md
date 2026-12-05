---
name: custom-domain-email
description: Use when provisioning disposable email on a custom domain.
version: 2
created: "2025-11-10"
author: Hermes
license: MIT
metadata:
  hermes:
    tags: [email, disposable, custom-domain, mx-records, voltmail]
    related_skills: []
---

# Custom domain email on disposable email services

## When to Use
Provisioning an email address on a custom domain (e.g. .my.id) via a disposable email service like VoltMail, then using it to register on services that require email verification (e.g. Token Harbor).

## Procedure

### 1. Own the domain first
Register the domain (e.g. .my.id) through a registrar before starting. VoltMail does not supply .my.id domains natively — its public page lists only built-in domains (student/teacher/edu.hrflex.web.id, premium.pro.hrflex.web.id, tmail.pisix.store).
Pitfall: You cannot add a domain you do not control — MX record changes require registrar/DNS access. If the user asks to "just add .my.id" on voltmail.my.id, say plainly that the domain must be owned and the MX pointed first.

### 2. Add MX records
At the domain's DNS provider, add an MX record pointing to VoltMail's mail server. VoltMail does not publish the MX target outside its Domain page, so read it there before touching DNS — do not invent an `mx.*` hostname.
Pitfall: DNS propagation takes minutes to hours; do not attempt domain verification immediately after adding MX records.

### 3. Verify the domain on VoltMail
Open the VoltMail Domain page and submit the domain for verification. VoltMail checks that MX records point to its mail server.
Pitfall: Verification fails if MX records have not propagated or point to the wrong server.

### 4. Create email addresses
Once the domain is active on VoltMail, create addresses such as anything@yourdomain.my.id.
Default retention: 60 minutes inbox, extendable; Pro 24 hours, Ultra 7 days; messages 24 hours.
Pitfall: VoltMail receives only — no SMTP, no outgoing mail.

### 5. Register on the target service
Navigate to the service signup page, enter the VoltMail inbox address, open the inbox, find the verification email, and click the link.
Pitfall: Token Harbor uses Turnstile CAPTCHA plus a click-through verification link — the agent cannot complete either; hand the step to the user rather than attempting browser automation.

## Reading VoltMail without a rendered browser
`web_extract` on https://voltmail.my.id returns the landing page text including the "Domain aktif" list and the FAQ entry for custom domains. Use that to confirm which domains are live before advising the user, instead of driving the page.

## User preferences
- Direct, concise responses; no filler ("Great question," "I'd be happy to").
- One-line question gets one-line answer.
- Plain claims over adjectives.
- Say outright when a requested step is impossible from the agent side (no CAPTCHA bypass, no unowned domain); do not present a partial attempt as if it were the finished task.
