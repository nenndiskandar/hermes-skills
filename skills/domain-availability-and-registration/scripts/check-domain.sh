#!/bin/bash
# Check availability of <name>.my.id via registry whois.
# Usage: ./check-domain.sh neoq wisp vynt
#        ./check-domain.sh -f candidates.txt
# Output: "<name> FREE|TAKEN|RETRY"
set -u

check() {
  local n=$1
  for _ in 1 2 3; do
    local o
    o=$(timeout 12 whois "${n}.my.id" 2>/dev/null)
    if echo "$o" | grep -qi "DOMAIN NOT FOUND"; then echo "$n FREE"; return; fi
    if echo "$o" | grep -q "Domain Name:"; then echo "$n TAKEN"; return; fi
    sleep 1
  done
  echo "$n RETRY"
}
export -f check

if [ "${1:-}" = "-f" ]; then
  xargs -P 4 -I{} bash -c 'check {}' < "$2"
else
  for n in "$@"; do check "$n"; done
fi
