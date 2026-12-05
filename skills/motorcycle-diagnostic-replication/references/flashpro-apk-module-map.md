# Standalone FlashPro APK (`com.flashpro`) — class inventory

Source: `FLASHPRO [1.0].apk` (~50 MB, Kotlin + Jetpack Compose, 10 `classes*.dex`).
Use this to answer "does FlashPro have feature X" / "port X" without re-tearing the APK.

## Transport (`com.flashpro.bt`)

- `EspBluetoothService` (+ `uploadBin$3`, `uploadOta$3`, `startReading$1`, `connect$2`) — the single
  BT/serial channel to the ESP32 dongle. All ECU work is remote-controlled through it.
- `EspEvent` — sealed event set; the wire vocabulary in one place:
  `Connected/Disconnected/Detected/DeviceId/Features/Status/Log/Progress/RawJson/Confirm`,
  `LiveData/LivePointer`, `DiagSensor/DiagSensorExt/DiagSensorStopped`,
  `DiagDtcStart/Item/End`, `DiagClearResult`, `DiagResetResult`,
  `Obd2ConnectResult/Obd2LiveData/Obd2DtcResult/Obd2VinResult/Obd2ClearResult`,
  `OpenBinResult/WriteResult/UploadReady/UploadAck/UploadResult`,
  `SmkEcmDetected/SmkStatus/SmkReadProgress/SmkReadResult/SmkResetProgress/SmkResetResult`,
  `Ymh*` (Yamaha: KeyOn/KeyOff/EcuOnFirst/Menu/Detecting/Connected/CoData/CoEntered/CoSaved/
  DiagData/DiagEntered/ResetIscResult/ClearDtcResult/RawRx),
  `Ymsz*` (Suzuki: ConnectResult/CopyReadResult/CopyWriteResult/FileWriteResult/DeleteResult/SuzukiResult/YamahaResult).
- `RemapViewModel` — orchestrates connect → detect → upload bin → write flash, plus
  `downloadFirmwareFromServer` and `startDownloadOta`.
- Wire payload types are FlatBuffers-shaped, not JSON: `BT_INT/UINT/FLOAT/BOOL/BLOB/STRING/KEY/MAP`,
  `BT_INDIRECT_*`, and `BT_VECTOR_{INT,UINT,FLOAT,BOOL,STRING,KEY}{,2,3,4}`.
- Feature licensing is reported by the dongle at pair time (`EspEvent.Features`, `HONDA_FEATURES`):
  the UI/parser ships complete but the screen shows "FITUR TIDAK TERSEDIA" when the bit is off.

## Per-brand parsers

- `HondaSmkAndroidParser` (+ `$Algo/$Model/$Result`) — Honda smartkey key read/erase algorithms.
- `ScuAndroidParser` — SCU/EEPROM copy read/write.
- `YamahaLiveFrame`, `YmhCoReading`, `YmhDiagItem`, `YmhRawEntry` — Yamaha CO + diag frames.
- `OBD2LiveFrame`, `DtcTableKt` — generic OBD2 live data and DTC description table.

## Model / map layer

- `data/BinLoader` — AES-decrypts the `.map` assets at runtime (key/IV are ASCII strings in the
  crypto class; see the main SKILL.md decryption section).
- `data/BinParser`, `domain/flashproDomain`, `model/{MapSection,ParsedSection,ValueCodec,AxisDescriptor,ByteOrderType,MapViewType,VomConfig}`.
- `ParsedSection` variants define exactly what the editor renders: `Table2D`, `Scalar2`, `List1D`,
  `LimiterGroup`/`LimiterItem`, `Switch1Bit`. A port needs these shapes, nothing more.
- `assets/*.map` are the encrypted containers (65,552 B for a 64 KB ECU, 393,232 B for a 256 KB ECU,
  432 B for `public_encrypted.map`).

## Screens (`com.flashpro.ui.screen`)

`MainActivityKt` (host + `NumpadDialog`, `WriteFlashConfirmDialog`, `EcuLoadingDialog`, `OpChip`, `TabChip`),
`YamahascreenKt` (Ymh main/live/diag/graph/CO/guide), `Obd2screenKt` (menu/live/graph/DTC/clear/petunjuk),
`ScuPageKt`, `SmartkeyPageKt`, `PinEcuPageKt` (`HondaPinPage`/`YamahaPinPage` + `EcmPinCard`/`YmhPinCard`),
`UpdatePageKt` (ESP32 firmware OTA).

## Feature checklist derived from the inventory

Honda K-Line diag/live/DTC, Honda smartkey, Honda PIN-ECU, Yamaha CO adjust, Yamaha diag,
Suzuki SCU copy, generic OBD2 (live/graph/DTC/VIN/clear), map editor (2D/scalar/limiter/switch),
write-flash with confirm, ESP32 firmware OTA.

## Honda Smartkey wire protocol (Immo_*) — verified from `EspBluetoothService`

Request JSON (`type` discriminator key) → ESP32; replies are JSON events:

- `{"type":"Immo_read_auto"}` → auto-detect ECM, then `Immo_read_progress{current,total,pct}`
  and `Immo_read_result{ok,vendor,size,data(hex),error,key_id,ecm_id,model,model_idx}`.
- `{"type":"Immo_read","model_idx":N}` → manual model pick (index into the 13-model table).
- `{"type":"Immo_reset"}` → `Immo_reset_progress{...}` + reset result.
- Key ID is 9 decimal digits, produced by `HondaSmkAndroidParser` from 4 bytes at per-model
  offsets (PCX: little-endian u32 of the 4 bytes; KEIHIN: `((0x10000*part1)>>2) - 0x20000000 + (0x8000^part2)`).
- A host port WITHOUT the ESP32 can issue the same read over USB K-Line with the ID query
  `72 05 00 F0 99` and parse the reply with the same 13-model offset table — the 60 s handshake
  in the original is firmware-side only.

## Honda PIN-ECU pinout table (from `PinEcuPageKt`, 9 groups)

Each entry: label, total pins, pin12v, pinNegatif(GND), pinKline, matching models.

- `39 PIN — VARIO 125/160`: 39, 12V=6, GND=4, K-line=18 — K2VG-N32/N42/N11, K2SA-N01/N02.
- `33 PIN — ALL KEIHIN TIPE 1`: 33, 12V=1, GND=2, K-line=30 — REVO FI, BLADE FI, BEAT FI,
  VARIO 110 FI, SUPRA X 125 FI, VERSA FI, CRF, CB150R, MEGA PRO FI.
- `39 PIN — BEAT NEW K1A / GENIO K0J`: 39, 12V=10, GND=27, K-line=37 — K1AA-N01/02/03/13,
  K0J-N01/N71/N11/N61.
- `33 PIN — SHINDENGEN PCX/ADV 150`: 33, 12V=32, GND=17, K-line=28 — PCX 150, ADV 150.
- `39 PIN — SCOOPY / PCX / ADV 160`: 39, 12V=10, GND=14, K-line=37 — K2F-N11/N91/N81/NC1,
  K1ZG-N21/N41/N31/N51, K0W-NA1.
- `33 PIN — KEIHIN TIPE 2`: 33, 12V=8, GND=4, K-line=31 — BEAT K25G-601/611, K81A-N02/N52/N12,
  SCOOPY K93-N01.
- `33 PIN — SHINDENGEN VARIO 125 KZR`: 33, 12V=4, GND=33, K-line=29 — KZRA-601/651/811/B31/B21.
- `33 PIN — SHINDENGEN VARIO 125/150 (A)`: 33, 12V=27, GND=15, K-line=14 — K59J-A71,
  K60R-B61/B71.
- `33 PIN — SHINDENGEN VARIO 125/150 (B)`: 33, 12V=27, GND=15, K-line=18 — K59A-A01/A11,
  K59F-A01, K60K-B21/B51, K60A-B01/B11.

Yamaha side (`YmhPinData`) carries the same three pin fields plus `pin12vB`, `pin12vIgp`,
`pinCanH`, `pinCanL`, `pinGnd2`, `pinImmo`.

## ValueCodec decode table (from `data/BinParser.java`, port target)

`encode(display, codec, ctx)` → raw uint; `decode(raw, codec, ctx)` → physical value.

| Codec | Decode (raw → value) | Encode (value → raw) |
|---|---|---|
| U8_RAW | raw | clamp round(v), 0..255 |
| U16_RAW | raw | clamp round(v), 0..65535 |
| U16_DIV10 | raw / 10 | round(10·v) |
| U16_DIV1000 | raw / 1000 (fuel: seconds; UI shows ms) | round(1000·v) |
| RPM_AXIS | raw / konversiRpm (profile `konversrpm`: 1.0 or ~3.64086) | round(konversiRpm·v) |
| LIMITER | raw / konversiLimiter | round(konversiLimiter·v) |
| IAP_AXIS | round(2.514 · raw), clamp 0..255 | inverse |
| IGNITION_255 | (raw/255)·19.827 − 11.53 (AFR scale) | ((v + 11.53)/19.827)·255 |
| IGNITION_U8_ALT | raw (u8 degrees; FLASHPRO also defines a lambda variant (raw/255)·87.85 − 14.7) | inverse |

Byte order is per-offset, not per-ECM: TPS axis is BIG-endian only at offsets {238056, 233644} (`tpsBigEndianOffsets`); fuel BE at {239620, 233756, 238168, 235208}; RPM BE at {238108, 233696}; ignition BE at {244144, 238572}; limiters BE at {235344, 235684, 235836, 236008, 230932, 231272, 231424, 231596, 237002, 241414}. All other offsets little-endian.

Section→codec mapping in `flashproDomain`: rpm axis = RPM_AXIS; tps axis = U16_DIV10;
fuel tables = U16_DIV1000; ignition tables = IGNITION_255 (u16 LE at listed offsets) or
IGNITION_U8_ALT (u8 at the remaining offsets — `ignition255LittleEndianOffsets` decides).

## iscanner port status (updated)

- **Remap workflow: DONE.** FLASH READ auto-saves dumps to `context.filesDir/backups`
  (`dump-<ecmId>-<ts>.bin`, bridge `saveBackup/listBackups/readBackup/deleteBackup`) + Backup
  Manager card (RESTORE hands the dump to the write page via a `dataset.b64` handoff that
  bypasses the native file picker); FLASH WRITE re-reads the flashed area and compares
  byte-per-byte (`FlashResult.verified`, UI `VERIFIED ✓` / mismatch offset in hex);
  RESTORE = load backup → write. Work order: backup → write+verify → AutoMap.
- **Switch/limiter audit vs FLASHPRO: DONE (v1.0.68).** Mechanical audit over the live dataset
  (`flashpro_profiles_full.json` vs `flashpro_maps/DECODED/*.json`, scripted key-set compare —
  never by eye): limiter 100% consistent, 0 ECM mismatch (combos: limit1-5 ×69, 1-6 ×52,
  1-7 ×25 ECM); params vs profile 0 mismatch. The real gap was SWITCH coverage: XDF `ecuFlags`
  cover only 14 models, while FLASHPRO's 14 scalar switches (`o2/o2c/immo/bass/iacv/ect/iat/
  vss/mapp` + `mode0..4`, each with offset+mask in the profile) cover 130 ECM. Fix pattern:
  `renderFlags` merges both sources into one row list (XDF flag rows + params-with-mask rows,
  label map `SWITCH_LABELS`); toggle on a switch row flips the masked bit
  (`value & mask` ↔ `value & ~mask`) in the working copy only. Params were already exposed
  through `WebBridge.getMapData()` — no Kotlin change needed, JS-only.
- **BinParser codec parity vs FLASHPRO: DONE.** TPS decode now matches FLASHPRO exactly: `raw / tpsd` (profile field `tpsd`, default 10.0 = U16_DIV10, `0` = legacy 0-100 normalization) with BIG-endian read at the `tpsBigEndianOffsets` {238056, 233644}; fuel stays raw/1000 → ms (U16_DIV1000, already correct); ignition tables whose grid max > 300 are AFR (IGNITION_255: `(raw/255)·19.827 − 11.53`, unit "AFR", divisor 1.0) else degrees (raw/10) — 15 ECMs affected (SCOOPY/PCX/ADV 160, BeAT, Click 125 family). When auditing an axis decode, compare the REFERENCE TOOL's decode formula (lift it from the decompiled `ValueCodec`/`BinParser` switch), not just the offsets — matching offsets with a different divisor/normalization still shows wrong numbers to the user ("Baca TPS Axis kayaknya beda").
- **Still unported:** AutoMap (live-sensor grid correction), OBD2 generic screens, Yamaha CO adjust,
  Suzuki/Yamaha SCU copy, ESP32 OTA. Recommend AutoMap next — live telemetry + grid editor +
  write/verify already exist in the app.

### Auditing a parser against the reference tool (do this before "porting" features)

When the user asks "cek apakah X sudah sama atau ada perbedaan per ECM", answer with a MECHANICAL audit over the live dataset, never by eye or from the docs: script a compare of the profile JSON (offsets, limiter key-sets, params/masks per ecmId) against the DECODED outputs (decoded limiter keys, params, ecuFlags), print the mismatch count, and audit multi-file ECMs for internal consistency. The class of finding is usually COVERAGE, not correctness: iScanner's limiter data matched FLASHPRO 100% while its SWITCH tab covered only the 14 XDF-flag models vs FLASHPRO's 130-ECM scalar-switch set — the fix was merging both sources in the editor JS (XDF flag rows + params-with-mask rows, label map for display, masked-bit toggle `value & mask` ↔ `value & ~mask` in the working copy), not touching Kotlin, because `WebBridge.getMapData()` already exposed `params`. Run the audit script BEFORE writing any port code; it tells you which gap (coverage vs codec) you actually have.

### Remap workflow order (flash safety)

Build remap features in this order: (1) backup — auto-save every ROM dump to app-internal storage (`context.filesDir/backups`, `dump-<ecmId>-<ts>.bin`) with a manager UI (list/restore/delete); (2) write+verify — after block write, re-read the flashed area and compare byte-per-byte (`FlashResult.verified`, UI `VERIFIED ✓` or the mismatch offset in hex); (3) AutoMap. A restore is a 1-tap load-backup→write path (hand the dump to the write page via a `dataset.b64` handoff that bypasses the native file picker). Never ship a write path without verify — the user flashes real ECUs.

### Mining skipped decompile methods with jadx `--show-bad-code`

When a reference method is too large for the normal jadx pass (it prints `Method dump skipped,
instructions count: N` with N in the thousands — e.g. a Compose screen that builds a big list
inline), re-run jadx with `--show-bad-code` (`/opt/jadx/bin/jadx --show-bad-code -d <out> --no-res
-j 4 <apk>`). The skipped body is then emitted as inline Java and the data literal (e.g. a
`CollectionsKt.listOf(new EcmPinData[]{...})` constructor call) is readable verbatim — grep the
recovered file for the constructor name to lift the whole table without hand-decoding smali.
