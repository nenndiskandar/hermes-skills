#!/usr/bin/env bash
# Resolve tiap combo auto/* ke model asli yang dipakai, lewat /v1/chat/completions.
# Serial (1 request sekaligus) supaya tidak kena limit KiosAPI (5 req/menit).
#   ./combo-resolve.sh                  -> sekali jalan untuk semua combo auto/*
#   ./combo-resolve.sh auto/smart       -> combo tertentu, 3x
#   TRIES=5 ./combo-resolve.sh auto/gpt -> atur jumlah percobaan
set -uo pipefail

: "${OMNIROUTE_API_KEY:=$(grep -m1 '^OMNIROUTE_API_KEY=' /root/.hermes/.env | cut -d= -f2-)}"
BASE="${OMNIROUTE_BASE:-http://127.0.0.1:20128}"
MODEL="${1:-}"
TRIES="${TRIES:-1}"

if [ -z "$MODEL" ]; then
  mapfile -t MODELS < <(curl -s "$BASE/v1/models" -H "Authorization: Bearer $OMNIROUTE_API_KEY" \
    | python3 -c 'import json,sys; [print(m["id"]) for m in json.load(sys.stdin)["data"] if m["id"].startswith("auto")]' \
    | sort)
else
  MODELS=("$MODEL")
  TRIES=3
fi

printf '%-26s %-30s %8s %6s\n' COMBO TERPILIH "LAT(ms)" HTTP
for m in "${MODELS[@]}"; do
  for _ in $(seq "$TRIES"); do
    out=$(curl -s -w '\n%{http_code} %{time_total}' "$BASE/v1/chat/completions" \
      -H "Authorization: Bearer $OMNIROUTE_API_KEY" -H 'Content-Type: application/json' \
      -d "{\"model\":\"$m\",\"messages\":[{\"role\":\"user\",\"content\":\"ok\"}],\"max_tokens\":3}")
    meta=$(printf '%s' "$out" | tail -n1)
    code=${meta%% *}
    secs=${meta##* }
    body=$(printf '%s' "$out" | sed '$d')
    used=$(printf '%s' "$body" | python3 -c '
import json,sys
try:
    d=json.load(sys.stdin)
except Exception:
    print("-"); raise SystemExit
print(d.get("model") or (d.get("error") or {}).get("message","-")[:44])')
    ms=$(awk -v s="$secs" 'BEGIN{printf "%d", s*1000}')
    printf '%-26s %-30s %8s %6s\n' "$m" "$used" "$ms" "$code"
  done
done
