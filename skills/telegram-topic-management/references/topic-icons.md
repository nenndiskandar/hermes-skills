# Topic Icon IDs

## Canonical source — always prefer this over the table below

```
GET https://api.telegram.org/bot<TOKEN>/getForumTopicIconStickers
```

Every result with `set_name: "Topics"` carries a `custom_emoji_id` that is valid as `icon_custom_emoji_id`. The table below is a cached subset for instant lookup — call the endpoint when you need an emoji that is not listed.

## Verified catalog (emoji → custom_emoji_id)

| emoji | custom_emoji_id | good for |
|---|---|---|
| 💬 | 5417915203100613993 | general chat / group utama |
| 🧠 | 5237889595894414384 | AI agent / Hermes |
| 🤖 | 5309832892262654231 | bot / automation |
| ⚡️ | 5312016608254762256 | router / proxy / fast service |
| 💻 | 5350554349074391003 | server / networking / OpenWrt |
| 📱 | 5409357944619802453 | mobile / PWA |
| 📺 | 5350513667144163474 | TV / Android TV / media |
| 🎨 | EMOJI-ID1 | UI / frontend / design |
| 🚗 | 5312322066328853156 | vehicle / automotive project |
| 🔧 | (fetch via getForumTopicIconStickers) | ROM / hardware tinkering |
| 🤖 | 5309832892262654231 | Android / custom ROM / bot |
| 🔥 | 5312241539987020022 | hot / workshop / oto |
| 💼 | 5348227245599105972 | portal / business app |
| 💰 | 5350452584119279096 | quota / billing / money |
| 💱 | 5310107765874632305 | routing / exchange |
| 📰 | 5434144690511290129 | news / feed |
| 💡 | 5312536423851630001 | ideas / tips |
| 📝 | 5373251851074415873 | notes / docs |
| 📁 | 5357315181649076022 | files / storage |
| 🔎 | 5309965701241379366 | search |
| 🔬 | 5377580546748588396 | lab / experiment |
| 🧪 | 5411138633765757782 | testing / sandbox |
| 🎵 | EMOJI-ID2 | music app |
| 📚 | 5350481781306958339 | wiki / knowledge base |
| 🏆 | 5312315739842026755 | achievements |
| ⭐️ | 5235579393115438657 | favorites / featured |
| ✅ | 5237699328843200968 | done / verified |

## PROJECT-NAME group (`TG-GROUP-ID`) topic inventory

State after consolidating topics around actual running services (9 live topics). When the user says the group still has too many topics, merge by SERVICE — not by vague theme: portal/clipper/music/drama/apps into one, VM/service/modem/cron into one, gateway/bot into one, etc. Send an announcement message into each source topic before deleting it, so nobody is stranded when the discussion moves.

| thread_id | name | icon | covers |
|---|---|---|---|
| 1 | General | — (not editable) | ngobrol bebas |
| 6321 | Laporan VM | 📝 | laporan berkala, cron, monitoring |
| 6575 | Portal & Apps | 🎨 | USER-portal, USER-apps, drama, music, clipper |
| 6582 | Hermes & Bot | 🧠 | Hermes main + VM + bot Telegram |
| 6717 | Android & ROM | 📺 | Redroid, custom ROM, APK |
| 11870 | Bansos & FreePi | 💰 | bansos-router + freepi-bridge di semua VM |
| 12928 | OmniRoute | ⚡️ | provider, combo, model, key |
| 10139 | Cloudflared & DNS | 🔎 | tunnel, subdomain, ingress, cf-manager |
| 18922 | 9router | 💻 | 9router VM Android + OmniRoute V2 |

Rate-limit lesson: 32 editForumTopic calls in one burst trip `Too Many Requests` after ~20; batch with 2s sleep and honor `retry_after`. Probe messages left behind by send+delete sweeps are removable by `editMessageText` probing nearby message IDs (bot-owned messages only) then `deleteMessage` — do this after any probe sweep, not just the sent marker.
