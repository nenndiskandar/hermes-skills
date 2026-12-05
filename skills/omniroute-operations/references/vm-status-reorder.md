# VM status check + dynamic combo reorder

Goal: keep `anti-error` short and useful — live VMs at the top, dead/cooling VMs at
the bottom — without shooting a model on every tick. User's rule: **if VM status is
unchanged from the previous run, do nothing** (no PUT, no Telegram report).

## Two different jobs — do not conflate

- **VM keep-alive / status** (`/root/.hermes/scripts/vm-status-check.py`, Hermes cron
  `ef6b386dc49c`, 5m, no_agent, topic 6321): checks connection STATUS only.
- **Combo health** (`scripts/combo-health.py`, 60m): probes actual models/combos.

The user may call the status job "keep alive"; both can coexist. List `hermes cron list`
before creating a job so a near-duplicate is not added.

## Status source: SQLite, not model probes

Read `provider_connections` read-only:
```sql
SELECT name, is_active, test_status, error_code, backoff_level, rate_limited_until
FROM provider_connections WHERE name LIKE '%VM%' OR name IN ('FreePI','Bansos')
```
Classify: `is_active=0` → OFF; `backoff_level>0` or future `rate_limited_until` →
COOLDOWN; `test_status='active'` and no `error_code` → ON; otherwise show
`<test_status>:<error_code>`. This avoids a 413/429 caused by the probe itself and
costs no upstream tokens. A local VM can look COOLDOWN because a long chat session
hit `413 This conversation is too long` upstream — read `call_logs.error_summary`
to separate that from a `530` dead tunnel; both clear on their own.

## Reorder mechanics

- GET `/api/combos`, find `anti-error`, keep native agy entries on top, then append each
  VM's existing entries grouped by prefix, ON prefixes first, dead after.
- Compare old vs new model list; `PUT /api/combos/<id>` ONLY when order changed.
- Compare ON-set to `/root/.hermes/state/vm-connection-status.json`; stay SILENT when
  both the ON-set and order are unchanged. Report only Turun/Pulih + Top-5 to TG.
- `503 ALL_TARGETS_SKIPPED` from a probe means pre-dispatch filters skipped targets;
  an empty `choices` body is not proof a model is dead — retest sequentially.

## The 5-minute cron OWNS `anti-error` order — edit the script, never hand-PUT

`vm-status-check.py` (cron `ef6b386dc49c`, every 5m) rewrites `anti-error` whenever it
sees the order differ from its own computed order, so a manual `PUT` is reverted within
5 minutes. Fix ordering **in the script**:

- `prefix_health()` — ok-rate per prefix from `call_logs` over `HEALTH_WINDOW_H` (2h),
  `499` (client abort) excluded, prefixes under `HEALTH_MIN_N` treated as neutral.
- `health_tier()` — 0 sehat (>=70%), 1 sedang (>=40%), 2 netral/no data, 3 buruk.
- `tier_of()` — hysteresis against the `tiers` map stored in
  `/root/.hermes/state/vm-connection-status.json`, so a rate wobbling around a threshold
  does not PUT the combo every 5 minutes.
- Order = ON prefixes by tier, then COOLDOWN/OFF; inside each tier the emission is
  model-major (all VMs of the same model back to back), preserving the fan-out shape.
- Entries whose `model` id is missing from `/v1/models` are dropped on every run
  (`✂ dibuang` row in the TG report) — this is what removes retired kilo ids.

Verification contract: run the script twice by hand; the second run must leave
`updatedAt` unchanged (no PUT) and exit 0 with no stdout.

## Health-first reorder after repeated `Combo global timeout`

When `anti-error` keeps failing (`504 Combo global timeout ... tried: kilo-utama/...`), the
combo has two separate problems and both must be fixed:

1. **Dead entry ids** — diff the combo's `model` values against `GET /v1/models`. Kilo
   rotates its free catalog (`inclusionai/ling-3.2-flash:free` disappeared), so entries
   can 404 forever while silently burning fallback slots. Drop them.
2. **Prefix health skew** — aggregate `call_logs` over the last 2h with
   `status, requested_model, provider` and compute ok% per prefix. The order should be
   healthy prefixes first, model-major inside each tier, worst prefix last. Real example:
   `kilo-utama` sat at 12% ok (mostly `504 Fetch timeout 110s`) at the TOP of the combo
   while the freepi/bansos VMs were 90-100%; demoting kilo-utama to the tail took a
   combo call from 600s timeout to 1.4s.

Keep the 1M-ctx rule when reordering (verify `all ctx >= 1M` before `PUT`), and confirm
with 2-3 real combo calls that quote which upstream served them.

## Pitfalls

- **Per-VM combos must not overwrite the cross-VM combos.** Creating one combo named
  after each VM (`freepi-utama`, `bansos-utama`, …) is fine, but a VM named exactly
  `freepi` collides with the big 40-entry model-major `freepi` combo — restore it if
  overwritten. Check existing combo names before POSTing new ones.
- **HTTP 530 from every VM = tunnel problem, not VM problem.** Cloudflare `TCP 7844
  FAIL` with QUIC still registered means remote VMs are unreachable; the cron will
  demote them, and promote them back after recovery. Do not chase individual models.
- **Telegram delivery from a script needs `Content-Type: application/json`** on the
  Bot API POST even when the body has valid text.
- The status script supersedes the older `vm-health-reorder.py` (which probed one
  model per VM) — do not run both; update the existing cron job rather than adding one.
