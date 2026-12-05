# Model sync & health monitoring (per provider)

## Import model baru dari upstream

`POST /api/providers/{connectionId}/sync-models` (body `{}`)

- Mengembalikan `syncedModels` (jumlah model di hulu), `importedCount`,
  `modelChanges{added,removed}`, `importedModels[]`.
- Otomatis menambah model baru **dan** membuang model yang sudah hilang di hulu.
- Butuh `connectionId` dari `/api/providers` (`connections[].id`).

Menentukan prefix sebuah koneksi:

```python
prefix = providerSpecificData.prefix or connection.provider
```

Koneksi OAuth (`agy`, `antigravity`, `gemini`, `agentrouter`) **tidak** punya
`providerSpecificData.prefix` — prefix ada di field `provider`. Kalau hanya
membaca `providerSpecificData.prefix`, provider-provider itu hilang dari daftar.
Saring hasilnya dengan key katalog (`/api/models/catalog`) supaya id
`openai-compatible-chat-<uuid>` tidak ikut jadi "provider".

## Cek kesehatan satu model

`POST /api/models/test` body `{"providerId":"<prefix>","modelId":"<tanpa prefix>"}`
→ `{"status":"ok","latencyMs":N}` atau `{"status":"error","error":"..."}`.
Satu request = satu chat pendek; retry sekali kalau 429.

## Context length

`GET /api/models/catalog` → `catalog.<prefix>.models[]` dengan `context_length`,
`max_output_tokens`, `capabilities`. Katalog juga berisi model non-chat, jadi
jumlahnya bisa lebih besar dari `/v1/models`.

## Rate limit hulu (data `call_logs` 7 hari, OmniRoute storage.sqlite)

| provider | 429 / total req | catatan |
|---|---|---|
| kios | 5.4% | limit keras **5 req/menit** → 503 `No available channel`; jeda minimal 12.5s |
| antigravity | 17.5% | kuota akun Google; paralel maks 2 |
| gemini | 15.4% | API key; paralel maks 3 |
| omop | 1.1% | 429 jarang tapi 5xx tinggi (hulu labil), paralel 6 aman |
| 9r | 1.5% | lokal 127.0.0.1:20127, tak ada limit eksternal |
| olm / gonka / agentrouter | ~0% | aman paralel 6 |

Query cepat:

```sql
select provider, count(*) total,
       sum(status=429) r429, sum(status in (502,503)) err5
from call_logs where timestamp > datetime('now','-7 day')
group by provider order by r429 desc;
```

`provider` di `call_logs` untuk koneksi openai-compatible berisi id node
(`openai-compatible-chat-<uuid>`); namanya ada di `provider_nodes`
(kolom `name`, `prefix`).

## Script yang sudah ada

- `/root/omop-sync/omop_status.py` — sync + tes + laporan gaya `⚡ OMOP / 🩺 Status Model`,
  cron `0 */3 * * *`, kirim Telegram hanya kalau ada perubahan (`--force` untuk selalu,
  `--no-sync` untuk tes saja). State: `last-state.json`, riwayat `history.jsonl`.
- `/root/omop-sync/provider_status.py` — semua provider (9 hulu, 99 model), dua jalur:
  cepat 6 paralel (`WORKER_OVERRIDE` menurunkan antigravity=2, gemini=3) + jalur kios
  serial 12.5s yang jalan bersamaan. Default `--workers 6`, `--plan` untuk estimasi
  tanpa request, `--notify --force` untuk kirim Telegram. **Belum dijadwalkan.**
- Pengiriman Telegram mandiri: `TELEGRAM_BOT_TOKEN` dari `/root/.hermes/.env`, chat
  `TG-USER-ID`, POST `https://api.telegram.org/bot<token>/sendMessage`.

## Pitfalls

- Jangan vonis model mati dari satu 429/503 — hulu omop/antigravity flaky, tes ulang
  beberapa menit kemudian sering balik `ok`.
- Combo `auto/*` timeout di `/api/models/test` bukan berarti mati: combo butuh
  6–40s. Buktikan lewat `/v1/chat/completions` dan baca field `model` di response.
- Provider paralel 6 untuk kios = 11 dari 16 request kena 429 → status laporan bohong.
