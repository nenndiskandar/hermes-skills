# BIN / .map formats & extracting maps out of tuner tools

Applies when the user hands over a tuner installer/exe or a folder of `.map` files and
wants to know what is inside, or wants the binaries folded into the app collection.

## 1. Dedupe by sha256 BEFORE analysing anything

Commercial tools ship reference BINs that are often byte-identical to what the
collection already holds (one tool: 6 of 7 embedded BINs matched existing files
exactly, 0 differing bytes). Hash every candidate against
`core/src/main/assets/analist_ecu_maps/*.bin` first; only the non-matching ones are
worth decode work. Reporting "identical to what we already have" is a valid result.

```python
import hashlib, os
ours = {hashlib.sha256(open(os.path.join(d,f),'rb').read()).hexdigest(): f
        for f in os.listdir(d) if f.endswith('.bin')}
ours.get(hashlib.sha256(candidate).hexdigest(), 'NEW')
```

## 2. Unpack an Inno Setup installer headlessly (wine + Xvfb)

Reuse one wineprefix; start Xvfb once. Always pass `/LOG=` — the log is the only
authoritative file manifest (an installer that looks "empty" really does ship 7-8
files, and the log proves it instead of guessing).

```bash
pgrep -f 'Xvfb :99' || Xvfb :99 -screen 0 1024x768x24 &
export WINEPREFIX=/root/.wine-analist DISPLAY=:99
wine SETUP.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART \
     /DIR='C:\target' /LOG='C:\install.log'
```

Then parse the manifest:

```python
import re
log = open('/root/.wine-analist/drive_c/install.log','rb').read().decode('utf-8','ignore')
print(re.findall(r'Dest filename: (C:\\[^\r\n]+)', log))
```

Screenshot a running wine GUI with `DISPLAY=:99 import -window root out.png`
(needs ImageMagick; `xwd | convert` as fallback). Launch long-running wine apps with
the terminal tool in background mode, never `&` in a foreground command.

## 3. Is the exe .NET or packed? One cheap test

- `data.find(b'BSJB') >= 0` → managed, parse metadata with `dnfile`.
- No `BSJB` **but** `DotNetZip.dll` / `Newtonsoft.Json.dll` / `zxing.dll` shipped
alongside → it IS .NET wrapped by a protector (metadata encrypted). Do not burn time
grepping for strings; section names/sizes are deliberately corrupted and only base
Win32 imports (`kernel32`, `user32`, `advapi32`, `gdi32`, `ole32`, `shell32`,
`version`) remain.
- In the metadata, a `#US` stream of ~32 bytes means every user string was stripped
and is rebuilt at runtime (XOR/decryptor in `.cctor`). Static protocol extraction is
not feasible at that point — say so early instead of grinding.
- A license/"Hardware ID + Registration Key" dialog blocks the dynamic path too.
Recognise it in the first minute and tell the user the trade-off.

## 4. Pull embedded .NET resources (BINs, DBs) with dnfile

`pe.net.resources` is a list of `InternalResource`; use `.name` and `.data` directly.
Do NOT hand-parse `ManifestResource.Offset` — the CLI-header resource RVA lookup is
not exposed the way you expect and the offsets come out wrong.

```python
import dnfile
pe = dnfile.dnPE(path)
for r in pe.net.resources:                      # 13 items incl. 8 embedded BINs
    open(f'res_{r.name}','wb').write(r.data)    # data is already the raw blob
```
`dnfile` prints `stream is too small: wanted: 0xffff found: 0x8cac` on these
protected files — harmless, ignore it.

## 5. FlashPro `.map` — decryption (already solved elsewhere, reuse it)

`.map` = AES-128-CBC over the **whole file**, key `0123456789ABCDEF`, IV
`ABCDEF0123456789`, then strip PKCS#5 padding manually. Consequence: `.map` size is
payload + 16 because a full padding block was appended, so the 16 extra bytes are NOT
a header — do not try to skip them.

```python
from Crypto.Cipher import AES
pt = AES.new(b'0123456789ABCDEF', AES.MODE_CBC, b'ABCDEF0123456789').decrypt(open(f,'rb').read())
if 1 <= pt[-1] <= 16 and pt[-16:] == bytes([pt[-1]])*16: pt = pt[:-pt[-1]]
```
Validate by magic: `e0 02` (256 KB flash dump, same family as Analist BINs),
`00 5a 00 5a` (BeAT POP 256 KB), `00 e2` (48 KB MCU). A few dumps start with a
part-number string right after a one-byte tag (`c3 K84A202`, `e6 K56A603`) — that is a
valid dump, not a failed decrypt. High entropy (≈8.0) on the encrypted file is normal
and says nothing about decrypt success.

## 6. Discovering a map layout in an unknown BIN

Order of attempts, cheapest first:

1. If a profile exists for that ecmId in `flashpro_profiles_full.json`, read tokens at
   its `rpmh` / `feul1` / `tpsh` offsets — done, no guessing.
2. Otherwise scan for **monotonically rising uint16 runs**: ≥20 entries, 300–13000, step
   ≤600. That finds axis candidates without knowing the layout.
3. **Test little-endian AND big-endian.** A whole model family (BeAT POP K61) stores
the same tables big-endian while its siblings are little-endian; an LE-only scan finds
nothing and looks like "no map here". This was the single blocking mistake.
4. Reject false positives: runs whose values are `(n+2,n+1)` byte pairs (`0x0202`,
   `0x0303`, …) are fill patterns, not axes.
5. Structure that validated end-to-end: axisY (29 rpm) → grid rows×25 uint16 → axisX
   (25 tps), i.e. `[axisY][grid][axisX]`. Row boundaries show up as a >40 % value drop
   or saturation at `0x2000` (8192) repeating per row; a "row" that looks short is
   usually the next row starting inside your assumed column count.
6. Confirm the grid is real by checking each row rises toward saturation and the next
   row restarts low — never trust a single interpolated row.

## 7. Registering a new map in the app

Big-endian maps are silently skipped by the normal BIN path (the parser reads uint16
LE, the axis check fails, it returns null). They still need two artifacts:

- a profile entry appended to `core/src/main/assets/flashpro_profiles_full.json`
  (`label`, `ecmId`, `rows`, `cols`, `rpmh`, `tpsh`, `feul1`, `konversrpm`),
- a hand-built `core/src/main/assets/flashpro_maps/DECODED/<name>.decoded.json`
  (`axis_rpm`, `axis_tps`, `fuel1` as nested lists, `valid: true`).

Copy the BIN into `analist_ecu_maps/` as well so the file exists for future compare,
then `:app:assembleRelease -x lint`, sign with the debug keystore, verify the new JSON
is actually inside the APK with `unzip -p app.apk assets/... | head -c 120`.
