---
name: moto-ecu-tuning
version: 1.0.0
author: Hermes Agent
license: internal
description: Use when researching motorcycle ECU remap BIN/XDF files.
metadata:
  hermes:
    tags: [ecu, remap, tunerpro, xdf, motorcycle]
    related_skills: []
---

# Moto ECU tuning research (BIN/XDF)

## When to use

- The user asks for remap/tuning software or files (Analist Pro, "MPro tuner", BIN/XDF, flash tools).
- The user asks which definitions match the models in his bengkel-app / oto-dashboard database.
- The user says files are "in project root" / "in /root/iscan" — check /root/iscan first (see below).

## Standing rules

- **Never source cracked/pirated tuning software** (Analist Pro, cracked FlashPro, etc.). The user asks for these; refuse briefly, offer the legal alternative, and move on — do not lecture. Legal alternatives: TunerPro v6 (free, tunerpro.net), paid XDF vendors below, or official licensed purchase via Tokopedia/Shopee sellers.
- Answer in the user's concise style: a short source list with links, no essay.
- **Unknown BIN layout / adding maps to the collection:** `references/map-offset-discovery.md` — diff-between-tunes trick, rev-axis hunt by top value, validation gates, iscanner `DECODED` JSON schema.
- **Auditing or repairing maps already in the collection** (user says fuel/ignition/switch addresses are wrong): `references/decoded-map-audit.md` — invariant audit, dry-run + tight-trigger discipline, u8/u16 ignition width, TPS unit normalisation, per-field verification.
- **Never mass-rewrite decoded maps on a loose heuristic.** Dry-run first; if the script wants to change >20% of the files, the trigger is wrong, not the data. Two families that both look "wrong" may just store ignition as u16 and TPS in another unit.
- **When asked to compare/port features from a reference tool (e.g. FLASHPRO), audit mechanically first**: script a profile-vs-DECODED compare (limiter key-sets, params/masks per ecmId) and report the mismatch count before writing any port code — the finding is usually COVERAGE (one source covers 14 models, the other 130 ECMs), not wrong data, and the fix is merging sources in the editor JS, not new Kotlin. Details in `motorcycle-diagnostic-replication` references.
- **Timebox binary dissection and report incrementally.** This user interrupts with "lama bgt" / "terlalu lama" when an analysis run goes silent for minutes. Keep each investigating call short, end it with a concrete finding, and never chain a long series of exploratory probes without surfacing a partial result. When the static path stalls (packed exe, encryption, license gate), state what was obtained plus the trade-off, and offer the next step as a choice rather than grinding on.
- **Depth for this class of work:** `references/binary-and-map-formats.md` — dedupe-by-sha256 rule, Inno installer manifest via `/LOG`, packed-vs-.NET detection, `dnfile` embedded-resource dump, FlashPro AES `.map` decryption, LE-vs-BE map-layout discovery, and how a new map gets registered in the app.

## Where the vehicle data lives (main host)

- `/root/bengkel-app/data_official.json` — 251 models (Honda + Yamaha + Kawasaki). Relevant fields per entry: `kode_ecu` (e.g. `30400-K0W-NA1`), `ecmid`, `base_tipe`, `base_mesin`, `bus` (K-Line etc.), `varian`. Query it with a short Python script (json.load + Counter over the field), not by reading the file.
- `/root/oto-dashboard/data/` — katalog/sparepart JSONs + `bengkelku.db` (SQLite). Specs, not ECU binaries.
- `/root/honda-scanner/` — Capacitor APK for Honda FI K-Line diagnosis. Not a remap source.
- **UPDATE 2026-11-30: the ECU dataset DOES exist — in `/root/iscan`** (user pointed to it after an initial sweep missed it). Contents:
  - `core/src/main/assets/analist_ecu_maps/` — 152 BIN map ECU Honda asli (ekstraksi ANALIST Pro 5.1), per part number + ECM ID (ADV/BeAT/Vario/PCX/CB150R/CBR150/Supra...).
  - `flashpro_maps/DECRYPTED/` — 162 BIN plaintext (FLASHPRO AES-128-CBC dipecahkan: key `0123456789ABCDEF`, IV `ABCDEF0123456789`, seluruh file termasuk padding); 61/63 identik dengan analist BIN.
  - `flashpro_maps/DECODED/` — 161 tabel 2D ter-decode (termasuk BEAT POP K61-601 dari BIN Analist Pro, grid 29x25 big-endian — satu-satunya ECU BE di koleksi; jalur BIN parser LE otomatis skip dia, buka via DECODED).
  - `flashpro_profiles_full.json` — 164 profil alamat map per ECU: offset `feul1-3`/`ig1-4`/`limit1-7`, dimensi grid, faktor konversi RPM. Profil BEAT POP: rpmh=0x3A21C, feul1=0x3A258, tpsh=0x3A804, konversrpm=1.0.
  - `ecm_database_full_489.json` — 489 identitas ECU: part number, ECM ID, MCU, flash size, checksum type+offset.
  - `docs/REMAP.md` — status REMAP-READY: protokol K-Line terverifikasi, checksum repair Keihin/Shindengen diketahui; BLOCKER = implementasi jalur tulis (seed/key → erase → write) via FTDI+L9637D.
  - Literal `.xdf` files TIDAK ada — tapi XDF bisa di-generate dari `flashpro_profiles_full.json` (address+axes+scaling lengkap). User sudah ditawari konversi ini (belum konfirmasi).
- bengkel-app/oto-dashboard tetap hanya pegang kode ECU (spesifikasi), bukan BIN. The BIN must still be dumped from the physical ECU (K-Line read via FTDI) for a live bike, but reference BINs now exist in iscan.

## Matched sources (vetted for this class of work)

Free:
- TunerPro forum: `tunerpro.net/forum/viewforum.php?f=19` (Honda & Acura) and viewtopic t=5256 (all-bike XDF thread) — request/share definitions.
- `motobinfiles.com/xdf/` — upload a BIN dump, tool identifies the matching XDF.
- GitHub `kelvinvalencio/cbr250rr-ecu-binary-definition` — free XDF + map notes (sport model only).

Paid (best fit for the Indonesian matic lineup — Vario/PCX/BeAT/ADV/Genio/Scoopy/Supra X/Revo/Vision/Lead, all Shindengen or Keihin via K-Line):
- OldSkullTuning Honda Shindengen maps (€50, oldskulltuning.com) — covers the matic fleet explicitly, BIN sizes 256/384/768 kb.
- autoshopvn.com REMAPTOOL PC — BIN+XDF packs per Keihin/Shindengen ECU code with checksum fix.
- Tokopedia seller "Dikhar motor" — BIN+XDF packs per Indonesian ECU code.

## Pitfalls

- An XDF is valid only against the exact matching BIN (same ECU family + firmware version). Wrong pair shows plausible-but-garbage maps — validate anchor scalars (rev limit, idle) before trusting any table.
- The user's database proves which ECU a model *uses*, not what firmware is inside it — never present a kode_ecu→XDF match as final without the actual BIN dump.
- Big-endian ECUs exist (BEAT POP K61-601): LE parser rejects them safely (axis check fails → null), so always ship a DECODED JSON alongside the profile when adding a BE map — the DECODED path is the only way it opens.
- Installer .NET apps (Analist Pro V5): extract with `wine + Xvfb :99` + `/VERYSILENT /DIR=C:\...`; obfuscated ones hide strings in encrypted #US heap (32B stub) — static K-Line extraction impossible, but embedded BIN resources extract cleanly via `dnfile` (`pe.net.resources`, `it.data`). Compare embedded BINs byte-wise vs existing collection before assuming new content.
- Analist Pro V5 embedded 7 BINs: 6 byte-identical to our collection, 1 new (BEAT POP). Lesson: vendor stock dumps = same source pool; dedupe by hash, don't import blindly.
