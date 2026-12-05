#!/bin/sh
# Voucher admin panel - CGI for uhttpd (OpenWrt/BusyBox sh).
# Deploy to /www/cgi-bin/voucher, chmod +x. Reached at http://192.168.1.1/cgi-bin/voucher
# Served on the LAN only; guest-zone clients cannot reach it (zone guest allows only 53/67/80).
# Password: first 64 chars of sha256 of the password in /etc/vouchers/admin.pass (chmod 600).
#   printf '%s' 'NEWPASS' | sha256sum | cut -d' ' -f1 > /etc/vouchers/admin.pass

PW_FILE=/etc/vouchers/admin.pass
DB=/etc/vouchers/vouchers.db
GEN=/usr/bin/voucher-gen.sh

get_param() {
  echo "$QUERY_STRING" | tr '&' '\n' | grep "^$1=" | head -1 | cut -d= -f2- | sed 's/%20/ /g'
}
sha() { printf '%s' "$1" | sha256sum | cut -d' ' -f1; }

AUTHED=0
if [ -f "$PW_FILE" ]; then
  HASH=$(cat "$PW_FILE")
  CTOK=$(printf '%s' "$HTTP_COOKIE" | tr ';' '\n' | grep -o '[a-f0-9]\{64\}' | head -1)
  [ "$CTOK" = "$HASH" ] && AUTHED=1
fi

ACT=$(get_param a)

if [ "$ACT" = "login" ]; then
  P=$(get_param p)
  if [ -f "$PW_FILE" ] && [ "$(sha "$P")" = "$(cat "$PW_FILE")" ]; then
    printf 'Content-Type: text/html\r\n'
    printf 'Set-Cookie: vtok=%s; Path=/; HttpOnly\r\n' "$(cat "$PW_FILE")"
    # redirect back to the panel, NOT '/': '/' is LuCI and the session looks lost
    printf 'Location: /cgi-bin/voucher\r\n\r\n'
    exit 0
  else
    AUTHED=0
    ERR="Wrong password"
  fi
fi

if [ "$ACT" = "logout" ]; then
  printf 'Content-Type: text/html\r\n'
  printf 'Set-Cookie: vtok=; Path=/; Max-Age=0\r\n'
  printf 'Location: /cgi-bin/voucher\r\n\r\n'
  exit 0
fi

if [ "$AUTHED" = "0" ]; then
  printf 'Content-Type: text/html; charset=utf-8\r\n\r\n'
  cat <<EOF
<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Admin Login</title>
<style>*{box-sizing:border-box;margin:0;padding:0}body{font-family:system-ui,sans-serif;
background:linear-gradient(135deg,#0f2027,#2c5364);min-height:100vh;display:flex;
align-items:center;justify-content:center;padding:20px}
.c{background:#fff;padding:32px 26px;border-radius:18px;max-width:360px;width:100%;
box-shadow:0 18px 50px rgba(0,0,0,.4)}h1{font-size:19px;margin-bottom:18px;color:#1a1a2e;text-align:center}
input{width:100%;padding:13px;border:2px solid #e2e8f0;border-radius:11px;font-size:16px;margin-bottom:12px}
input:focus{outline:0;border-color:#4a90e2}
button{width:100%;padding:14px;border:0;border-radius:11px;color:#fff;font-weight:700;
font-size:15px;background:linear-gradient(135deg,#4a90e2,#2c5364);cursor:pointer}
.e{background:#fff5f5;color:#c53030;border:1px solid #fed7d7;padding:10px;border-radius:9px;
font-size:13px;margin-bottom:14px;text-align:center}</style></head><body>
<div class="c"><h1>&#128273; Voucher Admin</h1>
${ERR:+<div class="e">$ERR</div>}
<form method="get"><input type="hidden" name="a" value="login">
<input type="password" name="p" placeholder="Admin password" autofocus required>
<button>Sign in</button></form></div></body></html>
EOF
  exit 0
fi

MSG=""
if [ "$ACT" = "add" ]; then
  N=$(get_param n); D=$(get_param dur)
  [ -z "$N" ] && N=1
  [ -z "$D" ] && D=60
  MSG="<div class='ok'>$("$GEN" "$N" "$D" 2>&1)</div>"
elif [ "$ACT" = "del" ]; then
  C=$(get_param code); sed -i "/^$C|/d" "$DB"
  MSG="<div class='ok'>Voucher $C deleted</div>"
elif [ "$ACT" = "deauth" ]; then
  M=$(get_param mac); ndsctl deauth "$M" >/dev/null 2>&1
  MSG="<div class='ok'>Client $M disconnected</div>"
elif [ "$ACT" = "clearused" ]; then
  sed -i '/|used|/d' "$DB"
  MSG="<div class='ok'>All used vouchers removed</div>"
fi

TOTAL=$(wc -l < "$DB" 2>/dev/null || echo 0)
ACTIVE=$(grep -c '|active|' "$DB" 2>/dev/null || echo 0)
USED=$(grep -c '|used|' "$DB" 2>/dev/null || echo 0)

printf 'Content-Type: text/html; charset=utf-8\r\n\r\n'
cat <<EOF
<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Voucher Admin</title>
<style>*{box-sizing:border-box;margin:0;padding:0}
body{font-family:system-ui,-apple-system,sans-serif;background:#0f172a;color:#e2e8f0;
padding:16px;max-width:900px;margin:0 auto}h1{font-size:20px;margin:6px 0 16px;color:#fff}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:18px}
.s{background:#1e293b;border-radius:12px;padding:14px;text-align:center;border:1px solid #334155}
.s b{display:block;font-size:24px;color:#4a90e2}
.s span{font-size:11px;color:#94a3b8;text-transform:uppercase;letter-spacing:.5px}
.card{background:#1e293b;border:1px solid #334155;border-radius:14px;padding:16px;margin-bottom:16px}
.card h2{font-size:14px;margin-bottom:12px;color:#cbd5e1;text-transform:uppercase;letter-spacing:.5px}
.row{display:flex;gap:8px;flex-wrap:wrap}
input,select{padding:11px;border-radius:9px;border:1px solid #475569;background:#0f172a;color:#e2e8f0;font-size:14px}
input:focus,select:focus{outline:0;border-color:#4a90e2}
button{padding:11px 18px;border:0;border-radius:9px;background:#4a90e2;color:#fff;font-weight:700;
font-size:14px;cursor:pointer}button.d{background:#dc2626}button.g{background:#16a34a}
table{width:100%;border-collapse:collapse;font-size:13px}
th{text-align:left;padding:8px 6px;color:#94a3b8;font-size:11px;text-transform:uppercase;border-bottom:1px solid #334155}
td{padding:9px 6px;border-bottom:1px solid #1e293b;font-family:ui-monospace,monospace}
td.mono{color:#fbbf24;letter-spacing:1px;font-weight:700}
.badge{padding:3px 9px;border-radius:20px;font-size:10px;font-weight:700;text-transform:uppercase}
.b1{background:#064e3b;color:#6ee7b7}.b2{background:#450a0a;color:#fca5a5}
.ok{background:#064e3b;border:1px solid #16a34a;color:#6ee7b7;padding:12px;border-radius:10px;
margin-bottom:14px;font-size:13px;white-space:pre-line}
.tiny{font-size:11px;color:#64748b;margin-top:8px}a{color:#4a90e2;text-decoration:none}</style></head><body>
<h1>&#128273; Voucher Admin</h1>
$MSG
<div class="stats">
<div class="s"><b>$TOTAL</b><span>Total</span></div>
<div class="s"><b>$ACTIVE</b><span>Active</span></div>
<div class="s"><b>$USED</b><span>Used</span></div>
</div>
<div class="card"><h2>Create vouchers</h2>
<form method="get" class="row"><input type="hidden" name="a" value="add">
<input type="number" name="n" value="5" min="1" max="100" style="width:90px">
<select name="dur"><option value="30">30 min</option><option value="60" selected>1 hour</option>
<option value="180">3 hours</option><option value="360">6 hours</option>
<option value="720">12 hours</option><option value="1440">1 day</option>
<option value="4320">3 days</option><option value="10080">7 days</option></select>
<button class="g">Generate</button></form>
<div class="tiny">8-char single-use code, timer starts on first use</div></div>
<div class="card"><h2>Vouchers</h2>
<table><tr><th>Code</th><th>Duration</th><th>Status</th><th>MAC</th><th></th></tr>
EOF

if [ -s "$DB" ]; then
  sort -t'|' -k5,5r "$DB" | while IFS='|' read -r CODE DUR UP DOWN ST MAC TS; do
    [ -z "$CODE" ] && continue
    if [ "$ST" = "active" ]; then BADGE="<span class='badge b1'>active</span>"
    else BADGE="<span class='badge b2'>used</span>"; fi
    cat <<EOF
<tr><td class="mono">$CODE</td><td>${DUR}m</td><td>$BADGE</td>
<td style="font-size:11px;color:#64748b">${MAC:--}</td>
<td><a href="?a=del&code=$CODE" onclick="return confirm('Delete $CODE?')"
style="color:#f87171;font-size:12px">delete</a></td></tr>
EOF
  done
else
  echo "<tr><td colspan=5 style='color:#64748b;padding:16px'>No vouchers yet</td></tr>"
fi

cat <<EOF
</table></div>
<div class="card"><h2>Actions</h2><div class="row">
<a href="?a=clearused" onclick="return confirm('Remove all used vouchers?')">
<button class="d">Remove used</button></a></div></div>
<div class="tiny"><a href="?a=logout">logout</a> &middot;
<a href="/cgi-bin/voucher">refresh</a></div>
</body></html>
EOF
