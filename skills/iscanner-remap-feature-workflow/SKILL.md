---
name: iscanner-remap-feature-workflow
version: 1.2.0
author: USER
license: MIT
description: Build and publish iScanner/iscanner Android remap features.
metadata:
  hermes:
    tags: [android, ecu, remap, iscanner, kotlin, webview]
    related_skills: [motorcycle-diagnostic-replication]
---
# iScanner Remap Feature Workflow

## When to Use

Building or publishing any iScanner/iscanner Android remap feature — ECU map parsing, AutoMap, limiter stride, grid UI edits, or APK release to Telegram thread 21974. Use whenever a codec or value-display must match FLASHPRO parity.

## Standing rules (every session)

1. User language: Indonesian. No emoji in UI. No tables in `.md` docs. Bootstrap Icons only.
2. Build: `./gradlew :app:assembleRelease -x lint -x lintVitalRelease -x lintVitalAnalyzeRelease` (Gradle 9.3.1).
3. Sign: `/opt/android-sdk/build-tools/34.0.0/apksigner sign --ks /root/.android/debug.keystore --ks-pass pass:android --ks-key-alias androiddebugkey`.
4. Publish: copy to `/root/tinyfilemanager/iscanner-v<versi>.apk`, then `/root/tg-upload/kirim.sh <apk> "<deskripsi>" 21974`. Deskripsi pesan jangan mengandung backtick atau karakter shell — kutip nama class/ID polos tanpa format markdown.
5. Bump `versionCode`/`versionName` in `app/build.gradle.kts` before every build.
6. Verify JS: extract `<script>` terbesar dari `app/src/main/assets/web/index.html` dan run `node --check` SEBELUM build — user menuntut audit kode dulu sebelum APK dikirim. Handler yang memanggil fungsi sudah terhapus = error runtime 'not defined' di HP.
7. Commit only on request; identity `git -c user.name=USER -c user.email=USER-EMAIL commit`.
8. **Package rename**: update `namespace` + `applicationId` in `build.gradle.kts`, rename `app/src/main/java/id/nendi/iscan/` → `iscanner/`, `sed -i 's/id\.nendi\.iscan\b/id.nendi.iscanner/g'` all `.kt`, update `AndroidManifest.xml` activity class.

## Compose migration (portal → native) — STATUS: DIBATALKAN

- **User menolak tampilan Compose** — harus persis WebView lama, semua tombol sidebar berfungsi. Jangan konversi UI ke Compose; `WebActivity` (WebView) tetap launcher activity di AndroidManifest.
- Jika dependensi Compose masih ada di `app/build.gradle.kts` (compose-bom, material3, activity-compose, plugin `org.jetbrains.kotlin.plugin.compose`): hapus semua — menambah ~8MB ke APK (15MB → 23MB) dan user protes ukuran file.
- Launcher activity yang benar: `.WebActivity` dengan intent-filter MAIN/LAUNCHER + USB_DEVICE_ATTACHED. `.MainActivity` (jika ada) boleh dideklarasikan `exported="false"` tanpa intent-filter.

## Codec parity (FLASHPRO)

Sumber kebenaran: decompile FLASHPRO di `/root/.hermes/cache/scratch/flashpro_v1/jadx_bad/sources/com/flashpro/` — `data/BinParser.java` (decode/format), `domain/flashproDomain.java` (AxisDescriptor + big-endian offset sets), `model/ValueCodec.java` (enum codec).

- Fuel: `raw / 1000` → ms (U16_DIV1000, format 3 desimal). Ignition: `raw / 10` → derajat.
- Ignition AFR (offsets 210634/219134): `(raw/255)*19.827 − 11.53`. Deteksi: grid max > 300.
- TPS axis: `raw / 10` (U16_DIV10, DECIMAL 1 desimal), label `TPS` (bukan °); BIG-endian utk offset 238056/233644.
- RPM axis: `raw / konversrpm` (RPM_AXIS, INTEGER bulat); BIG-endian utk offset 238108/233696.
- JANGAN normalisasi sumbu (`v/max×100`) — user langsung melapor beda vs FLASHPRO.
- Limiter: `[lo, hi]` uint16 @ `limiterStride`; auto-detect stride 2/4/10 (nilai 1..20000).

## Switch 1-bit (FLASHPRO)

Sumber: `flashproDomain.sectionsFor()` (daftar switch) + `BinParser.readSwitch/writeSwitch` (logika bit).

- Daftar switch per profil (tambah hanya bila offset ≠ 0 DAN mask ≠ 0): `o2`→"O2 Sensor OFF", `o2c`→"DTC O2 OFF", `immo`→"IMMO OFF", `bass`→"OFF BAS Sensor", `iacv`→"OFF MAP Sensor", `ect`→"OFF ECT Sensor", `iat`→"OFF IAT Sensor", `vss`→"OFF VSS Sensor", `mapp`→"OFF IACV Sensor" (label FLASHPRO memang begitu), `mode0..mode4`→"MODE 0..4" (semua pakai `immomask`).
- Baca: `enabled = (bin[offset] and 0xFF) and mask != 0`. Tulis: ON → `byte or mask`, OFF → `byte and mask.inv()`.
- UI: tab SWITCH tampil hanya bila ECM punya switch; toggle pill `.swToggle.on` hijau/abu; bridge `setSwitch(label, enabled)` tulis ke `workBin` (memori kerja), `getWorkBinB64()` untuk flash.

## AutoMap

- Live (RPM, TPS/MAP, O2 volt) → sel terdekat → interpolasi O2 → `new = old*(pct/100)+old`.
- Fuel: 0→3.844V = +25%..−75%; ignition: 0→3V = ±15%.
- Override disimpan di `EditableMap.autoMapOverrides`; highlight sel (#3DDC9A) via `getAutoMapCells()`; `APPLY BIN` tulis ke bytes .bin; `CLR` hapus.
- Mode: AM·TPS (`tpsPercent`) / AM·MAP (`mapKpa`).

## Pitfalls

- `readBytes()` → Kotlin `ByteArray`; jangan `.toTypedArray()` (jadi `Array<Byte>`, gagal kompile).
- Field baru di `DecodedMap` WAJIB di-expose ulang di `EditableMap` (wrapper) dan di JSON `getMapData()` — lupa salah satu = kompilasi gagal ('Unresolved reference') atau UI buta terhadap data.
- `EditableMap` non-null; `mapPool` `Pair<String, EditableMap?>` — cast saat `add`.
- `tpsDeg` lama (`v*90/max`) salah — pakai `raw/10`.
- Assertion gagal bila string target mismatch — grep/read ulang file sebelum `patch`; jangan asumsi konten dari ingatan sesi sebelumnya.
- **Dead code JS**: saat mengganti handler/event listener, hapus blok lama sepenuhnya — handler yang memanggil fungsi sudah dihapus memicu 'X is not defined' saat tombol ditekan.
- **Baseline reset**: `git checkout . && git clean -fd` mengembalikan tree ke commit terakhir — perbaikan yang belum di-commit HILANG (termasuk versionCode di build.gradle.kts). Commit dulu sebelum eksperimen besar, atau simpan patch di scratch agar bisa di-apply ulang.
- **Compose ambiguous imports**: `Arrangement`, `Alignment`, `Modifier`, `Color`, `FontWeight`, `TextAlign` exist in multiple packages — import explicitly from `androidx.compose.foundation.layout` / `androidx.compose.ui` / `androidx.compose.material3`.
- `Modifier.weight()` hanya di `RowScope` — definisikan composable sebagai `fun RowScope.Name(...)`.
- `var x by remember { mutableIntStateOf(0) }` bukan `mutableStateOf(0)` (delegate type mismatch).
- `@OptIn(ExperimentalMaterial3Api::class)` wajib untuk `Switch`, `SwitchDefaults`.
- `Scaffold` content lambda terima `padding` — gunakan `Modifier.padding(it)` di root column.
