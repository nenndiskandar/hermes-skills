#!/bin/sh
# Voucher generator. Deploy to /usr/bin/voucher-gen.sh on the router, chmod +x.
# Usage: voucher-gen.sh <count> <minutes> [upload_kbit] [download_kbit]

DB=/etc/vouchers/vouchers.db
N=${1:-1}
DUR=${2:-60}
UP=${3:-0}
DOWN=${4:-0}

[ -f "$DB" ] || touch "$DB"

gen_code() {
  # 8 chars, ambiguous glyphs removed. Do NOT use `tr -dc ... < /dev/urandom | dd`:
  # BusyBox dd closing the pipe makes tr print 'write error: Broken pipe', which
  # leaks into the CGI panel output. Read a bounded chunk through base64 instead.
  head -c 128 /dev/urandom | base64 | tr -dc '23456789ABCDEFGHJKLMNPQRSTUVWXYZ' | cut -c1-8
}

i=0
while [ $i -lt "$N" ]; do
  C=$(gen_code)
  if ! grep -q "^$C|" "$DB" 2>/dev/null; then
    echo "$C|$DUR|$UP|$DOWN|active||" >> "$DB"
    i=$((i+1))
  fi
done

echo "Created $N voucher(s), ${DUR} min:"
tail -n "$N" "$DB" | awk -F'|' '{printf "  %s  (%s min)\n", $1, $2}'
