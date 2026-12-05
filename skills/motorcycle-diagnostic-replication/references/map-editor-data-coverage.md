# Map editor data coverage: flags & limiters for ALL motors

How the Remap Studio editor's per-ECM data (ECU flags / SWITCH tab, rev limiters)
gets coverage across the whole map set, and where the limits are.

## Sources of per-ECM data

1. **DECODED JSON** (`flashpro_maps/DECODED/*.decoded.json`) — the primary path.
   Carries `params`, `limiters_rpm` (`{"limit1": [bawah, atas], ...}`), and
   (newer) `ecu_flags`.
2. **FlashPro profile + BIN** (`flashpro_profiles_full.json` +
   `analist_ecu_maps/*.bin`) — the fallback. Profiles carry limit offsets
   (`limit1..7`, each a PAIR of uint16s: value at `limitN` = BAWAH, at
   `limitN+2` = ATAS) and scalar params; BINs carry the actual bytes.
3. **XDF files** (user's Drive dataset) — the only source of flag definitions
   (`XDFFLAG` = title + `EMBEDDEDDATA mmedaddress` + `mask`). 74 of ~111 model
   folders carry flags; only those whose type-code matches a BIN in assets
   yield usable flag definitions.

## Flag coverage reality (do not overpromise)

- Flag addresses are ECU-layout-specific. Reading one family's verified flag
  offsets against another family's BIN returns program bytes, not flags —
  scanning all BINs for the source family's flag-byte pattern found only 3 of
  157 sharing the K56 pattern.
- Result: 14 motors have real, switchable flags (SONIC K56-N01/M01, SUPRA
  GTR150 K56-N11/NJ1, CB150R K15-903/921, BeAT K25-901, GROM K26-911/B02,
  BLADE K41-N01, VERZA K18-961, WAVE-110 K03-T61/K58-TC2, FUTURE-125 KYZ-T03,
  MEGAPRO KYE-942, VARIO-BEAT K46-N01).
- The SWITCH tab shows for EVERY map; maps without definitions render an
  explanatory note instead of fake flags.
- Extending coverage requires XDFs for the missing models (user's Drive has
  folders per model — many XDFs carry zero XDFFLAG, using XDFCONSTANT instead).

## Limiter coverage: the stale-DECODED fallback

Many decoded JSONs shipped without `limiters_rpm` even though their profile
has limit offsets and their BIN is in assets. Fix in `MapLibrary.load`:

```
if (m.limitersRpm.isEmpty()) fillLimitersFromBin(context, m) else m
```

`fillLimitersFromBin`: look up `BinMapParser.profiles(context)[ecmId]`, find
the asset BIN whose `ecmIdFromFileName` matches, read each `limitN` pair as
two uint16s, convert with the profile's rpmDivisor, keep pairs whose converted
RPM is in 500..13000. Coverage went 114 → 154/160. The 6 without are BIN-less
UNKNOWN files.

### Validation pitfalls

- Validate the CONVERTED RPM, not the raw uint16. ECUs with rpmDivisor ≈3.64
  store ~33496 raw for a 9200 RPM limit; a raw-range check (1000..30000)
  silently drops every limiter for that family.
- Cap at 13000 RPM: without it, wrong-offset reads leak garbage pairs like
  13464 or 16977/578 into the UI.
- Every limiter is a pair — the editor must render separate BAWAH/ATAS inputs
  (plus `setLimiter` and `setLimiterLo` bridge methods). A single-input row
  reads as a bug to the user.

## Editor tab structure (user-specified)

- Group tabs: FUEL · IGNITION · LIMITER · SWITCH (was: one tab per table).
- Sub-tabs show only the numbers present in the active group (FUEL: 1/2/3,
  IGNITION: 1/2/3/4).
- LIMITER group is driven by `mapData.limiters` (not by grid tables), so its
  `hasGroup` check must test the limiters object, and clicking it shows the
  limiter panel instead of a grid.
- SWITCH tab always visible; content per ECM as above.
- Back button in the editor header: large pill with a label ("‹ Kembali"),
  not a bare glyph — the user asked for it bigger.

## Verification without a device

Simulate in Python against the real assets before building:

1. For limiters: load each DECODED JSON, apply the fallback logic, count
   coverage and print sample pairs — values should look like 8900–11500 RPM
   pairs; garbage (13464, 16977) means an offset/range problem.
2. For flags: read each matched BIN at the XDF offsets; values should VARY
   per model (some OFF, some mixed). Uniformly identical reads = wrong offsets.
3. Only then build; deliver with an honest coverage number ("154/160") and
   name which maps remain uncovered and why.
