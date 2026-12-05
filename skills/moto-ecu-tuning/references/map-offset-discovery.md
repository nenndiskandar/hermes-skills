# Discovering map offsets in an unknown BIN family

Use when a BIN matches no existing profile (different MCU size, new engine family), or a
batch of tuned BINs from a tool has to be folded into the app collection as real maps.

## 1. Diff two tunes of the same base BIN

Two variants of the same ECU (different tunes, same source) localise the tables far
faster than scanning the whole image:

- Confirm the files share a common prefix before diffing; if not, they are different
  base ROMs and the offsets will not transfer.
- Byte-diff, merge differing bytes into blocks with a ~16-byte gap tolerance.
- Big blocks (thousands of bytes) = tuned tables. Tiny 2-4 byte blocks = switches,
  flags, rev-limit scalars.
- A ~70 byte block is an axis: 35 entries x 2 bytes. It differs between tunes because
  the rev limit differs — that is often the easiest pointer to the whole map group.
- Block size / 2 = value count. Factor it with the family dims: 4060 bytes = 2 x 35 x 29,
  i.e. two 35x29 fuel tables stored back to back at one offset and offset+2030.

## 2. Find the rev axis by its top value, then reuse the delta

- The RPM axis is a strictly rising uint16 run whose last value is the tune's rev limit
  (11000, 10500 ...). The filename usually states the same number — use it as the search
  target instead of guessing.
- Scan every 2-byte offset for N values (try 24/25/29/35/40) rising monotonically, last
  value in {10000..12000}, first value 300..2500. One hit per file is the normal result;
  many hits means the run length or endianness guess is wrong.
- Once one file in the family is solved, `axis_offset - fuel_offset` is constant for the
  rest of the family. Derive the fuel/TPS offsets arithmetically for the other files and
  verify on one of them instead of re-scanning.
- Same part family does NOT imply same layout. A newer MCU revision of the same engine
  can move everything; re-run step 1 whenever the dims (rows x cols) change.

## 3. Validation gates before a map enters the collection

- Axis must be strictly rising. If it is not, the offset is wrong — stop.
- Fuel cells inside 100..20000; a literal 0 is legal (decel fuel cut) and must not be
  treated as corruption.
- Do **not** gate on "every row monotonic in TPS": real tunes dip, and some families
  store rows descending in RPM. Judge the shape instead — columns rising with TPS while
  rows vary smoothly. A monotonic counter that reports 15/35 is not proof of misalignment.
- Ignition tables are uint8 and their scale differs per family (raw 71..236 in one, 92/114
  in another). Store raw values; do not invent a divisor to make them look like degrees.
- Never synthesise missing limiters from the rev axis. Leave `limiters_rpm` empty and say
  the limiter was not read from the BIN.
- If no layout converges, keep that BIN out of the map list and report it as undecoded.
  A wrong map in the user's list costs more than a missing one — the user accepts "belum
  ketemu, layout MCU ini belum disentuh" but not a map that renders nonsense.

## 4. Writing a decoded map into the iscanner app (Kotlin, /root/iscanner)

- The Remap Studio list is built from `assets/flashpro_maps/DECODED/*.decoded.json`
  (`MapLibrary.list` reads `label` / `ecmId` / `valid`). Adding a map = adding one JSON
  file; no Kotlin change.
- Schema: `label, ecmId, source_file, mcu_family, rpm_divisor, rows, cols, axis_rpm,
  axis_rpm_raw, axis_tps, axis_iap, fuel1 (rows x cols), fuel2/fuel3 (nullable),
  ign1..ign4 (nullable, uint8 grids), limiters_rpm {limitN: [lo, hi]}, valid: true,
  params {iap, o2, bass, iacv, ect, iat, vss, mapp}`.
- To decode a twin ECU, reuse an existing profile from
  `assets/flashpro_profiles_full.json` (keyed by `ecmId`; `rpmh/tpsh/iaph/feul1/ig1..4/
  limit1..7` are byte offsets, counts come from `rowCount`/`columnCount`).
- When the layout is newly discovered, also append a profile entry. If the real ECM ID is
  not readable from the BIN, use a clearly synthetic key (`FLP-<part-number>`); never
  reuse an existing ECU's `ecmId` with different offsets — it silently breaks the profile
  that already owns that key.
- Build/release: bump `versionCode`/`versionName` in `app/build.gradle`, `assembleRelease`,
  sign the unsigned APK with the debug keystore, then verify the new asset actually landed
  in the APK with `unzip -l app-release.apk | grep DECODED` before shipping.
