# auto/* combos — apa isinya & mana yang duplikat

Sumber: `GET /api/combos/auto` (key `combos[]`, tiap item punya
`config.auto = {candidatePool, weights, explorationRate, routerStrategy}`).

## Fakta struktur

- 43 combo `auto/*` di katalog; `/v1/models` menampilkan 40 (yang disembunyikan:
  `auto/lkgp`, `auto/subscription`).
- Semua varian berbagi pool 9 provider node yang sama (KiosAPI, OMOP, agy,
  antigravity, gemini, 9R-lokal, Ollama.com, Gonka, agentrouter) — yang membedakan
  hanya **bobot skor**; `routerStrategy` selalu `lkgp`.
- Hanya ada **22 setelan unik**. Duplikat persis (pool + weights + exploration sama):
  - `auto` = `auto/lkgp` = `auto/chat` = `auto/best-chat` = `auto/pro-chat` = `auto/subscription`
  - `auto/fast` = `auto/best-fast` = `auto/pro-fast` = `auto/coding:fast` = `auto/best-coding-fast`
  - `auto/smart` = `auto/best-reasoning` = `auto/pro-reasoning` = `auto/best-vision` = `auto/pro-vision` (taskFit 35%)
  - `auto/coding` = `auto/best-coding` = `auto/pro-coding` = `auto/reasoning`
  - `auto/cheap` = `auto/thrifty` = `auto/coding:cheap` (costInv 33%)
  - `auto/chaos` = `auto/best-chaos` (health 40%)
  - `auto/coding:pro` = `auto/reasoning:pro` (pool 8, tanpa antigravity)
  - `auto/vision` = `auto/multimodal` (pool 8, tanpa agentrouter)
- Yang benar-benar unik: `auto/offline`, `auto/best-free`, `auto/coding:free`,
  `auto/coding:reliable`, `auto/glm`, `auto/minimax`, `auto/mimo`, `auto/gemma`,
  `auto/gemini`, `auto/qwen`, `auto/deepseek`, `auto/gpt`, `auto/claude-opus`,
  `auto/claude-sonnet`.
- Pin keluarga = pembatas pool, bukan quality filter: `glm` → OMOP+Gonka,
  `minimax` → OMOP/9R/Ollama/Gonka, `deepseek` → KiosAPI/OMOP/9R/Gonka/agentrouter,
  `gemini` → agy/antigravity/gemini, `gpt` → agy/antigravity/Ollama,
  `claude-opus` → OMOP+agy, `claude-sonnet` → agy saja, `mimo` → 9R,
  `gemma` → gemini, `qwen` → KiosAPI, `coding:free`/`best-free` → gemini saja.

## Label varian tidak mencerminkan kualitas

`auto/reasoning:pro` dan `auto/best-coding` pernah resolve ke `gemma-4-26b-a4b-it`
(model kecil, ~1.7s); `auto/smart` ke `openrouter/free` / `lfm-2.5-2.6b`.
Router mengoptimalkan kuota + health + biaya, bukan kecerdasan. Untuk model kuat,
panggil id eksplisit (mis. `agy/gemini-3.8-flash-high`). Gateway juga tidak
menyimpan skor benchmark/quality — jawab "paling pintar" dari kelas model +
`context_length`/`max_output_tokens` hasil sweep live.

## Seat yang benar-benar dipakai (hasil ukur, 1 request per kombo)

Angka bergeser tiap kali kuota/health berubah; perlakukan sebagai pola, bukan janji.

- Stabil & cepat: `auto/gpt` → `gpt-oss:20b` 1.0-3.6s; `auto/coding:reliable` dan
  `auto/offline` → `gemini-3.8-flash-tiered` 2.9-4.4s; `auto/fast` →
  `deepseek-v4.1-flash` 3.1-3.9s; `auto/cheap` → `gemini-3.8-flash-tiered` 4-5s.
- Melayang (jangan dipakai untuk kerja interaktif): `auto` → `openrouter/free` /
  `lfm-2.5-2.6b` 6-24s; `auto/coding` → `gemini-3.8-flash-low|tiered` /
  `lfm-2.5-2.6b` 6-43s; `auto/chaos` = `auto/best-chaos` → selalu
  `lfm-2.5-2.6b` via KiosAPI 12-22s (memang sengaja jalur terburuk).
- Mati karena targetnya hilang: `auto/claude-opus`, `auto/claude-sonnet` (model agy
  404), sebagian `auto/*` timeout 25s saat hulu sedang penuh.

## Konsekuensi praktis

- Seat bermasalah tidak bisa diperbaiki dari `auto/*` — perbaiki hulu (node/koneksi)
  atau panggil model eksplisit.
- KiosAPI 5 req/menit: probe paralel membuat semua kombo yang mendarat di kios
  terlihat mati. Probe serial, jeda ~13s, sebelum menyimpulkan apa pun.
- **Latensi combo auto/* = waktu jalan kaki router, bukan waktu model.** Request
  `auto/*` yang jawab dalam 20-60 detik berarti router sedang membakar kandidat
  fallback yang gagal (499 timeout, 429) sebelum ada yang hidup — model eksplisit
  dengan prefix (`agy/...`, `bansos/...`) menjawab 1-6 detik untuk prompt yang sama.
  Saat user komplain "lama banget" di combo, jelaskan mekanisme ini, tawarkan model
  eksplisit sebagai jalur cepat, dan tawarkan rapikan pool kandidat combo-nya
  (exclude kandidat yang kronis 429/499) alih-alih mendiagnosis model pelayannya.

## Cara cek kombo nyangkut ke model apa

`GET /v1/models` hanya daftar id combo, tidak menunjukkan tujuan. Yang benar:
kirim satu request ke `POST /v1/chat/completions` dan baca field `model` di
response body — itu model asli yang melayani.

Pakai `scripts/combo-resolve.sh` (serial, aman dari limit KiosAPI 5 req/menit):

```bash
./combo-resolve.sh auto/smart        # 3x
TRIES=5 ./combo-resolve.sh auto/gpt
```

Catatan: 43 kombo sekali jalan = 2-3 menit karena tiap baris chat beneran.

## Di mana definisi `auto/*` sebenarnya disimpan

Definisi `auto/*` TIDAK ada di tabel `combos` (tabel itu hanya berisi combo
eksplisit buatan user — bisa cuma 1 baris padahal `auto/*` tetap tampil di
`/v1/models`). Sumber sebenarnya tabel `key_value`:

- Key `<combo>:<combo>` (mis. `auto/deepseek:auto/deepseek`) = pemetaan seat
  aktif: `{"provider": "<node-id>", "connectionId": "<conn-uuid>"}` — baca ini
  untuk tahu seat kini tanpa mengirim request.
- Key `<combo>:virtual-auto-...` = kandidat pool per combo.
- Untuk telusuri combo/model yang dipakai sebuah chat: tabel
  `session_model_history` (`session_id, combo_name, model_str, used_at`).

Seat berubah sendiri saat kuota/health bergeser; pemetaan di key_value adalah
keadaan sekarang, bukan konfig permanen.

## Seat terukur tambahan (freepi/bansos lane)

- `auto/deepseek` → koneksi `FreePI` (freepi-bridge lokal `127.0.0.1:8787`) →
  `deepseek-v4.1-flash`, stabil dan konsisten antar-request.
- `auto/qwen` → koneksi `bansos VM Iskan A` (`bansos.DOMAIN-RUM-MY-ID`) →
  `ovh/Qwen3.5-397B-A17B` ↔ `ovh/Qwen3.8-27B`, bergantian antar-request.

## Mendiagnosis turn yang terpotong (499)

Kalau respons agent "tidak selesai"/terpotong tanpa error model: query
`call_logs` dengan `requested_model` + `error_summary`. `[499] Client
disconnected` / `[499] Request aborted` pada combo `auto/*` = request
dibatalkan di tengah jalan (router membakar kandidat gagal sampai client
menyerah) — bukan model mati. Kolom `error_code` TIDAK ada di `call_logs`; yang
ada `error_summary` dan `error_type` (query kolom yang salah = `no such column`).

## Notice ganti model di tengah chat

Pesan system `model was just switched from X to Y` saat sesi berjalan = pin
combo **session** berubah (via `/model` picker Telegram atau session pinning
gateway), BUKAN perubahan config default — `model.default` di config.yaml tetap.
Diagnosis "kok bisa pake model X": mulai dari `session_model_history`
(`session_id, combo_name, model_str, used_at`), bukan dari config.
