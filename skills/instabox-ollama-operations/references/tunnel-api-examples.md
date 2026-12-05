# Tunnel Ingress API Reference

## cf-manager API (port 3010)

The Cloudflare Tunnel manager exposes a REST API to manage ingress rules for tunnel `TUNNEL-ID-MAIN`.

### Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/tunnels/accounts/{ACCOUNT_ID}/tunnels/{TUNNEL_ID}/config` | List current ingress rules |
| `PUT` | `/api/tunnels/accounts/{ACCOUNT_ID}/tunnels/{TUNNEL_ID}/config` | Update full ingress array |

### Authentication

All requests require an `Authorization` header:

```
Authorization: Bearer {BEARER_TOKEN}
```

The bearer token is stored at `PATH-TO-CF-TOKEN` on the main server.

### GET Current Ingress

```bash
curl -s -H "Authorization: Bearer {BEARER_TOKEN}" \
  http://localhost:3010/api/tunnels/accounts/1/tunnels/TUNNEL-ID-MAIN/config | jq
```

Response shape:

```json
{
  "success": true,
  "data": [
    {"service": "http://localhost:11434", "hostname": "instabox.DOMAIN-NENDI-WEB-ID"},
    {"service": "http://localhost:3005", "hostname": "portal.DOMAIN-NENDI-WEB-ID"},
    {"service": "http_status:404"}
  ]
}
```

### PUT New Ingress Entry

**Correct payload format** — wrap all entries in an `ingress` array:

```bash
curl -X PUT -H "Authorization: Bearer {BEARER_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "ingress": [
      {"service": "http://localhost:11434", "hostname": "instabox.DOMAIN-NENDI-WEB-ID"}
    ]
  }' \
  http://localhost:3010/api/tunnels/accounts/1/tunnels/TUNNEL-ID-MAIN/config
```

**Incorrect payload** (will fail with `VALIDATION_ERROR: ingress must be an array`):

```json
{
  "service": "http://localhost:11434",
  "hostname": "instabox.DOMAIN-NENDI-WEB-ID"
}
```

### Field Reference

| Field | Required | Description |
|-------|----------|-------------|
| `ingress` | Yes | Array of routing rules. Must always be present even if empty. |
| `service` | Yes | Local service endpoint (e.g. `http://localhost:11434`). |
| `hostname` | No | Public hostname exposed via Cloudflare (e.g. `instabox.DOMAIN-NENDI-WEB-ID`). Omit to use the tunnel's default hostname. |
| `path` | No | Path prefix filter (e.g. `/api/*`). |
| `originRequest` | No | Additional origin request overrides (timeouts, TLS settings). |

### Verification Checklist

After updating ingress, verify:

1. **Response status**: `"success": true` in the PUT response.
2. **GET re-check**: Re-run the GET to confirm the new entry appears in `data`.
3. **DNS propagation**: Allow up to 5 minutes for the new hostname to resolve via Cloudflare.
4. **Endpoint test**: `curl -s https://instabox.DOMAIN-NENDI-WEB-ID/api/tags` should return Ollama tags JSON.
