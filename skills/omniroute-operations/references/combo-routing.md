# Combo Routing: Node vs Model, Batas Fallback, Config Combo

## Node vs model (jangan tertukar)

- **Node** = satu jalur/koneksi upstream: satu kredensial + endpoint, punya prefix sendiri (`omop`, `kios`, `agy`, ...).
- **Model** = unit yang dipanggil, dialamatkan `<prefix>/<model>` (mis. `kios/gpt-4o-mini`). Satu node punya BANYAK model.
- `candidatePool` di combo isinya **node-id**, bukan model. Jadi pool 20 node ≠ 20 candidate — hitung model nyata: union `GET /v1/models`, kelompokkan per prefix node kandidat, jumlahkan.
- `GET /api/provider-nodes` balik `{nodes:[{id,name,prefix}]}` — pakai `prefix` (bukan name) untuk mapping ke model.

## Batas fallback (default source `comboPredicates.ts`)

Temukan path instalasi dulu: `readlink -f $(which omniroute)` → `<dir>/open-sse/services/combo/comboPredicates.ts`. Jangan grep full `dist/` atau `node_modules/` (ratusan ribu file, timeout) — cari di `src/`/`open-sse/` dengan file_glob.

| Batas | Nilai | Arti |
|---|---|---|
| `MAX_GLOBAL_ATTEMPTS` | 30 | budget attempt gabungan semua fallback target per request (hard cap 200 via config `maxGlobalAttempts`) |
| `MAX_COMBO_DEPTH` | 3 | nested combo maks (hard cap 10 via `maxComboDepth`) |
| `IDENTICAL_MODEL_ERROR_STREAK` | 3 | 3 target berturut gagal error model-shape identik → fallback berhenti duluan |
| `waitForCooldown.maxRetries` | 5 | siklus retry cooldown (non-combo); maks 90s/cycle, budget 300s total |
| `requestRetry` (settings) | 3 | legacy knob → maxRetries waitForCooldown |

Implikasi praktis: combo dengan 120 candidate model TETAP cuma nyoba ~30 target per request — sisanya tidak disentuh, error dikasih agregat. Cek nilai live: `GET /api/settings` (bukan `/api/config` — route itu tidak ada) → field `requestRetry`, `maxRetryIntervalSec`, `maxComboDepth`, `maxGlobalAttempts`.

## Anatomi config combo

`GET /api/combos/auto` → per combo: `config.auto.candidatePool` (node-id list), `weights` (taskFit/health/stability/... skor pemilihan), `explorationRate`, `routerStrategy` (mis. `lkgp`). Strategy level combo ada di settings `comboStrategy` (mis. `fallback`).
