#!/bin/bash
# Probe bansos-router + freepi-bridge on every Instabox VM (direct, not via OmniRoute).
# Usage: bash verify-vm-endpoints.sh   (run on main host)
set -u
HOSTS=(
  "bansos-utama|https://bansos.nendi.web.id|flint-40b-free"
  "freepi-utama|https://freepi.nendi.web.id|particle"
  "bansos-nenzhxm|https://bansos.iskan.my.id|flint-40b-free"
  "freepi-nenzhxm|https://freepi.iskan.my.id|particle"
  "bansos-nendi1996|https://bansos.nendi.my.id|flint-40b-free"
  "freepi-nendi1996|https://freepi.nendi.my.id|particle"
  "bansos-iskana|https://bansos.rum.my.id|flint-40b-free"
  "freepi-iskana|https://freepi.rum.my.id|particle"
  "bansos-nendiskandar|https://bn.zeon.my.id|flint-40b-free"
  "freepi-nendiskandar|https://fp.zeon.my.id|particle"
)
fail=0
for row in "${HOSTS[@]}"; do
  IFS='|' read -r prefix url model <<<"$row"
  codes=$(curl -s -m 12 -o /dev/null -w '%{http_code}' "$url/v1/models")
  chat=$(curl -s -m 45 -o /tmp/verify-vm.json -w '%{http_code}' -X POST "$url/v1/chat/completions" \
    -H 'Content-Type: application/json' \
    -d "{\"model\":\"$model\",\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}],\"max_tokens\":5}")
  if [ "$chat" = "200" ]; then status=OK; else status=FAIL; fail=$((fail+1)); fi
  printf '%-22s models=%s chat=%s %s\n' "$prefix" "$codes" "$chat" "$status"
done
[ "$fail" -eq 0 ] && echo "ALL OK" || echo "$fail endpoint gagal"
exit 0
