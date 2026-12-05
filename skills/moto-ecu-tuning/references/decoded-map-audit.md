# Auditing and repairing an already-decoded map collection

Use when the decoded collection already exists and the user says some maps have wrong
fuel / ignition / switch addresses, or after bulk-importing tunes into `DECODED/`.
Discovery of new offsets is a different job — see `map-offset-discovery.md`.

## 1. Audit first, with hard invariants

Run one pass that checks every decoded JSON and prints `label / ecmId / problems`:

- axis_rpm: length == rows, strictly rising, first 400..3000, last 3000..16000.
- axis_tps: length == cols, non-decreasing, last value 50..8300.
- fuel1: dims == rows x cols, max > 0, 0 <= min, max < 20000.
- ignition: non-zero, not alternating between two levels.
- params (switch/o2/iacv/ect/iat/vss/mapp/bass): present and every offset != 0.

Print a per-type count (`{'params': 31, 'ign': 22, ...}`) before touching anything. The
classification is the deliverable; a repair without it hides which families are broken.

## 2. Dry run, then tight triggers

- Back up the whole `DECODED/` dir first (`cp -r DECODED DECODED.bak`).
- Run the repair in report-only mode first. **If the script proposes changing more than
  ~20% of the files, the triggers are too loose** — a loose "write the profile value"
  rewrite silently replaces data that was already correct under a different encoding.
- Keep only defects that are provable from the data: axis not rising, grid all-zero,
  ignition alternating, unit clearly out of family range. Anything softer is a report
  line, not an edit.

## 3. Ignition width: u8 vs u16 in the same collection

Some families store ignition as bytes, others as uint16 at the same profile offset.
Wrong width shows up as a two-level alternation: `[140, 1, 140, 1, 140, 1]`.

```python
def alt_score(g):           # 1.0 = alternating (byte view of a 16-bit table)
    bad = n = 0
    for row in g:
        for j in range(len(row) - 2):
            n += 1
            if abs(row[j] - row[j + 1]) > 20 and abs(row[j] - row[j + 2]) <= 4:
                bad += 1
    return bad / max(1, n)
```

Rule: if `alt_score(current) > 0.25`, re-read the same offset as u16 (and as u8 if the
current is u16), keep the candidate with `alt_score < 0.12` and the lower relative
smoothness, and record which width was chosen. Repaired values look like `396, 396, 396…`
instead of alternating noise.

## 4. Axis TPS has no single unit

Observed in one collection: percent `0..100`, ADC `0..743`, 13-bit `0..8192`, `0..1456`.
So **max > 4000 is not a defect** and `0..100` is not "the correct" scale. Store the raw
ADC from the profile (non-decreasing uint16, 100 <= last <= 4000 when relocating) and
normalise per map for display: `deg = raw / max(axis) * 90`.

## 5. Relocating an axis

When the profile offset does not yield a valid axis, scan `offset ± 80` in 2-byte steps
for a rising uint16 run of length rows ending 3000..16000 and take the nearest hit
(PCX families were off by 4–12 bytes).

## 6. Verify, and never trust `if changes: write`

- Count fixes per field kind (`rpm`, `tps`, `fuel`, `ign1..ign4`), not per file. A file
  with one field fixed still gets written while a second field silently no-ops.
- Key naming differs between sources: profiles use `ig1..ig4`, the decoded JSON uses
  `ign1..ign4`. A mismatch produces `d.get(key) == None`, the loop `continue`s, and the
  run reports 0 ignition fixes while the audit still shows the defect.
- Re-run the audit after the repair and expect the count to drop (45 -> 31 in practice).
- Eyeball one repaired map per family: fuel must fall as TPS rises, ignition must rise
  with RPM.

## 7. Report what cannot be fixed

Families whose profile has zero switch offsets (`o2/iacv/ect/iat/vss/mapp/bass` all 0)
cannot be repaired by arithmetic — those need per-family config-block discovery. State
the count and the family names instead of writing guesses into the collection.
