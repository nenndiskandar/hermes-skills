# Bot → service map (verify before trusting; re-check with ps/systemctl)

| Bot / identity | Service | Project dir | Auth | Notes |
|---|---|---|---|---|
| @BOT-USERNAME (userbot) | userbot.service | PATH-TO-USERBOT | API_ID/HASH + session/relay_session.session | Multi-function userbot; do not stop it |
| @iskanmanage_bot (9028676734) | mproto.service | /root/mproto/bot.py | BOT_TOKEN in /root/mproto/.env | Bot-API long-polling (stdlib urllib), NOT Telethon despite the docstring; controls OmniRoute :20128; retokened by user choice (replaced @iskanosintbot). Final working layout: `<h3>` + `<table bordered striped compact>` in `rich_message.html`, callback buttons in top-level `reply_markup.inline_keyboard` — one message, table and buttons both render. Rich sends go through local bot-api :8081. |
| Hermes bot API | docker tg-botapi | PATH-TO-TG-BOTAPI (host bind → /var/lib/telegram-bot-api) | local Bot API :8081, token in /root/.hermes/.env | See hermes-telegram-bot-management skill; never `logOut`, never delete the bot dir |

Config convention: project `.env` next to the bot script, loaded via dotenv; `OWNER_ID` is the user's Telegram id (TG-USER-ID).
