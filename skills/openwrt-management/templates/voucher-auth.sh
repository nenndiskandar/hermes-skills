#!/bin/sh
# Nodogsplash BinAuth: voucher code validator.
# Deploy to /usr/bin/voucher-auth.sh on the router, chmod +x.
# Called: auth_client <mac> '<username>' '<password>'
# Output on accept: <seconds> [up_kbit] [down_kbit]   exit 0
# Output on reject: nothing                             exit 1

DB=/etc/vouchers/vouchers.db
LOG=/var/log/voucher.log

ACTION="$1"
MAC="$2"
CODE="$3"

echo "$(date '+%Y-%m-%d %H:%M:%S') ACTION=$ACTION MAC=$MAC CODE=$CODE" >> $LOG

case "$ACTION" in
  auth_client)
    [ -z "$CODE" ] && exit 1
    [ -f "$DB" ] || exit 1

    # first row whose code matches and is still unused
    LINE=$(awk -F'|' -v c="$CODE" '$1==c && $5=="active" {print NR; exit}' "$DB")
    if [ -z "$LINE" ]; then
      echo "REJECT: invalid/used code ($CODE)" >> $LOG
      exit 1
    fi

    DUR=$(awk -F'|' -v n="$LINE" 'NR==n{print $2}' "$DB")
    UP=$(awk -F'|' -v n="$LINE" 'NR==n{print $3}' "$DB")
    DOWN=$(awk -F'|' -v n="$LINE" 'NR==n{print $4}' "$DB")
    [ -z "$DUR" ] && DUR=60

    # burn the code: mark used + bind MAC + timestamp
    awk -F'|' -v n="$LINE" -v m="$MAC" -v t="$(date +%s)" \
        'BEGIN{OFS="|"} NR==n{$5="used"; $6=m; $7=t} {print}' "$DB" > "$DB.tmp" \
        && mv "$DB.tmp" "$DB"

    SECS=$((DUR * 60))
    echo "ACCEPT: $CODE dur=${DUR}m secs=$SECS mac=$MAC" >> $LOG
    if [ -n "$UP" ] || [ -n "$DOWN" ]; then
      echo "$SECS ${UP:-0} ${DOWN:-0}"
    else
      echo "$SECS"
    fi
    exit 0
    ;;
  *)
    exit 0   # deauth / accounting: nothing to do
    ;;
esac
