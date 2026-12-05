# Bot API control panel — implementation recipes

## HTTP helper (stdlib only)

```python
def tg(method, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(API + "/" + method, data=data,
                                 headers={"Content-Type": "application/json"} if data else {})
    return json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
```

The `Content-Type` header is mandatory on POSTs — without it Telegram parses an empty
body and replies `400 message text is empty`, even when JSON contains `text`.

## Inline keyboards / colored buttons

```python
def btn(text, data, style=None):
    b = {"text": text, "callback_data": data}
    if style: b["style"] = style   # only primary | success | danger
    return b

def norm_kb(keyboard):
    out = []
    for row in keyboard or []:
        nrow = []
        for b in row:
            b = dict(b); cd = b.pop("callback_data", None)
            if isinstance(cd, str) and cd.startswith("__url__"):
                b["url"] = cd[len("__url__"):]      # link button, not callback
            elif cd is not None:
                b["callback_data"] = cd
            nrow.append(b)
        out.append(nrow)
    return out

payload["reply_markup"] = {"inline_keyboard": norm_kb(kb)}
```

- `style: base` is rejected (`400 Invalid button style specified`); omit style for neutral.
- URL buttons have `url`, no `callback_data`; use a `__url__` marker in the keyboard spec.
- Refresh/navigation updates the same message: `editMessageText` with chat_id +
  message_id from the callback. `answerCallbackQuery` must be called for every callback.
- A `close` callback: `deleteMessage` and return no text. Keep a `◀️ MENU` on every subpage.

## Long-poll dispatch skeleton

```python
tg("deleteWebhook", {"drop_pending_updates": True})
offset = None
while True:
    params = {"timeout": 30, "limit": 20}
    if offset is not None: params["offset"] = offset
    upd = json.loads(urlopen(API + "/getUpdates?" + urlencode(params), timeout=40).read())
    for u in upd.get("result", []):
        offset = u["update_id"] + 1
        cb = u.get("callback_query")
        if cb:
            if cb["from"]["id"] != OWNER_ID: continue
            tg("answerCallbackQuery", {"callback_query_id": cb["id"]})
            ...edit/delete...
            continue
        msg = u.get("message") or u.get("edited_message")
        if not msg or msg["chat"]["type"] != "private" or msg["from"]["id"] != OWNER_ID: continue
        if msg.get("text"): send(msg["chat"]["id"], *handle(msg["text"]))
    time.sleep(0.3)
```

HTTP 409 on getUpdates = token polled elsewhere. Find the owner:
`ps aux | grep bot.py` → `systemctl status <pid>` → stop+disable that unit.

## Metric collection (no external tools)

```python
# CPU: delta of /proc/stat over 0.4s (user+nice+sys+idle... = first 7 numbers)
def ticks():
    v = [int(x) for x in open("/proc/stat").readline().split()[1:8]]
    return sum(v), v[3]
t1,i1 = ticks(); time.sleep(0.4); t2,i2 = ticks()
cpu = 100 * (1 - (i2-i1)/max(1, t2-t1))

# RAM: /proc/meminfo
info = {k: int(v.split()[0]) for k,v in
        (l.split(":",1) for l in open("/proc/meminfo"))}
ram = 100*(info["MemTotal"]-info.get("MemAvailable",0))/info["MemTotal"]

# Network: sum all non-lo interfaces from /proc/net/dev bytes columns 1 and 9.
# rate = 1s delta; totals = current counters. uptime seconds = /proc/uptime field 0.
```

`top -bn1` in a single shot reports bogus 100%/0% — never use it for a status panel.
Translate uptime units to Indonesian (`hari/jam/m/s`) for this user.

## Format rule

Telegram HTML supports only `<b> <i> <code> <pre> <a>` etc. There is NO `<table>`.
Use `kotak()` (two-column box inside `<pre>`) from SKILL.md and put the bold title
OUTSIDE `<pre>`. Escape `& < >` in dynamic values before inserting into the box.

send() and edit() must send `parse_mode: "HTML"` unconditionally and log the raw
Telegram error on failure — never silently drop the parse_mode and resend as plain
text: the user then sees an unformatted reply with no error trace anywhere. If a
send fails on entities, fix the entity (usually an unescaped `<`/`&` in dynamic
text), not the format.

## Keyboard conventions (user-approved)

- `/status`: Refresh (primary) on its own row, then Tutup (danger) + Menu (primary).
  No Prev/Next paging, no Web Monitor link button — the user removed both.
- Subpages: content-specific buttons first, a `◀️ MENU` row last.
- Test pickers: one button per named combo/model, success style on the default.

## Repo + systemd checklist

- `.gitignore`: `.env`, `*.session`, `__pycache__/`, `*.pyc`. Track only source + README.
- New PRIVATE repo via `POST /user/repos {"private": true}` with the stored PAT.
- Commit author `USER <USER-EMAIL>` (standing user preference).
- systemd unit: `ExecStart=/usr/bin/python3 /root/<project>/bot.py`,
  `WorkingDirectory=/root/<project>`, `Restart=always`, `RestartSec=5`.
- After `systemctl enable --now`, verify journal has the startup line and DM one command.
