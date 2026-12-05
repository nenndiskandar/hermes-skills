#!/usr/bin/env bash
# Create or reuse an OpenAI-compatible provider in OmniRoute (:20128) via the management API.
# Usage: add-openai-provider.sh <name> <prefix> <base_url> [api_key] [--inactive]
# No api_key -> the connection is created inactive with a placeholder, ready for the user to fill in.
# Never write provider rows straight into storage.sqlite: api_key there is enc:v1:<salt>:<hex>.
set -euo pipefail

NAME=${1:?usage: add-openai-provider.sh <name> <prefix> <base_url> [api_key] [--inactive]}
PREFIX=${2:?prefix required}
BASE=${3:?base_url required}
KEY=${4:-}
MODE=${5:-active}

API=http://127.0.0.1:20128
K=$(grep -oP '(?<=OMNIROUTE_API_KEY=).*' /root/.hermes/.env)
AUTH="Authorization: Bearer $K"

node_id=$(curl -s -H "$AUTH" "$API/api/provider-nodes" | PREFIX="$PREFIX" BASE="$BASE" python3 -c '
import os, sys, json
prefix = os.environ["PREFIX"]
base = os.environ["BASE"].rstrip("/")
for n in json.load(sys.stdin).get("nodes", []):
    if n.get("prefix") == prefix or (n.get("baseUrl") or "").rstrip("/") == base:
        print(n["id"]); break
')

if [ -z "$node_id" ]; then
  node_id=$(curl -s -X POST "$API/api/provider-nodes" -H "$AUTH" -H 'Content-Type: application/json' \
    -d "{\"type\":\"openai-compatible\",\"name\":\"$NAME\",\"prefix\":\"$PREFIX\",\"apiType\":\"chat\",\"baseUrl\":\"$BASE\"}" \
    | python3 -c 'import sys, json; print(json.load(sys.stdin)["node"]["id"])')
  echo "node created: $node_id"
else
  echo "node exists: $node_id"
fi

existing=$(curl -s -H "$AUTH" "$API/api/providers" | NODE="$node_id" python3 -c '
import os, sys, json
node = os.environ["NODE"]
for c in json.load(sys.stdin).get("connections", []):
    if c.get("provider") == node:
        print(c["id"]); break
')
if [ -n "$existing" ]; then
  echo "connection already exists: $existing (nothing changed)"
  exit 0
fi

if [ -z "$KEY" ] || [ "$MODE" = "--inactive" ]; then active=false; else active=true; fi
api_key=${KEY:-PENDING_API_KEY}

curl -s -X POST "$API/api/providers" -H "$AUTH" -H 'Content-Type: application/json' \
  -d "{\"provider\":\"$node_id\",\"authType\":\"apikey\",\"name\":\"$NAME\",\"apiKey\":\"$api_key\",\"isActive\":$active,\"priority\":5,\"providerSpecificData\":{\"prefix\":\"$PREFIX\",\"apiType\":\"chat\",\"baseUrl\":\"$BASE\",\"nodeName\":\"$NAME\"}}" \
  | python3 -c 'import sys, json; c = json.load(sys.stdin)["connection"]; print("connection:", c["id"], "active=", c["isActive"])'

echo "models will list as $PREFIX/<model> once the connection syncs"
