#!/usr/bin/env bash
# kirim.sh - kirim satu file ke topik Telegram lewat endpoint tg-upload.
#
#   ./kirim.sh <file> [caption] [thread_id]
#   ./kirim.sh laporan.pdf "Laporan harian" <thread_id>
#
# Env opsional: TG_UPLOAD_URL (default http://127.0.0.1:8990),
#               TG_UPLOAD_TOKEN (default: dibaca dari /root/tg-upload/.env)
set -euo pipefail

URL="${TG_UPLOAD_URL:-http://127.0.0.1:8990}"
TOKEN="${TG_UPLOAD_TOKEN:-}"
if [ -z "$TOKEN" ] && [ -r /root/tg-upload/.env ]; then
  TOKEN=$(sed -n 's/^TOKEN=//p' /root/tg-upload/.env)
fi
[ -n "$TOKEN" ] || { echo "token kosong: set TG_UPLOAD_TOKEN atau /root/tg-upload/.env" >&2; exit 1; }

if [ $# -lt 1 ]; then
  sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'
  exit 1
fi

file=$1
caption=${2:-}
thread=${3:-}

[ -f "$file" ] || { echo "file tidak ada: $file" >&2; exit 1; }
size=$(stat -c %s "$file")
[ "$size" -le 52428800 ] || { echo "file > 50 MB, Bot API menolak" >&2; exit 1; }

query=""
[ -n "$caption" ] && query="caption=$(python3 -c 'import sys,urllib.parse;print(urllib.parse.quote(sys.argv[1]))' "$caption")"
[ -n "$thread" ] && query="${query:+$query&}thread=$thread"

resp=$(curl -sS -m 300 -H "X-Auth: $TOKEN" -F "file=@$file" "$URL/upload${query:+?$query}")
echo "$resp"

python3 - "$resp" <<'PY'
import json, sys
try:
    data = json.loads(sys.argv[1])
except ValueError:
    sys.exit(0)
sys.exit(0 if data.get("ok") else 1)
PY
