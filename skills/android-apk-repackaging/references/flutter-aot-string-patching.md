# Flutter AOT string patching (libapp.so)

Verified on MFB-PRO (Flutter, Dart 3.14, arm64-v8a). Translating UI labels without source.

## String format

Dart `OneByteString` in the AOT snapshot `.rodata`:

```
[ 0x80 + 2*len ][ string bytes (len) ][ next object ... ]
```

- Prefix byte encodes length: `len 8 → 0x90`, `len 9 → 0x92`, `len 10 → 0x94`, `len 12 → 0x98`.
- Object sizes are fixed within the snapshot cluster; changing the length byte or byte count corrupts the snapshot. **Same-length replacement only.**
- For a shorter translation, pad with trailing spaces to the original length (the prefix byte stays unchanged).

## Locate a string

```python
import re
data = open('lib/arm64-v8a/libapp.so','rb').read()
for m in re.finditer(rb'MAP EDITOR', data):
    s = m.start()
    print(hex(s), data[s-1])  # prefix byte should be 0x80 + 2*len
```

## Patch (same-length, verify prefix)

```python
import re, json
MAP = json.load(open('/tmp/tr_map.json'))  # [[english, indonesian], ...]
lib = open('lib/arm64-v8a/libapp.so','rb').read()
for eng, ind in MAP:
    if eng == ind: continue
    e, i = eng.encode(), ind.encode()
    if len(i) > len(e): continue           # cannot fit same-length
    padded = i + b' ' * (len(e) - len(i))
    for m in re.finditer(re.escape(e), lib):
        s = m.start()
        if s >= 1 and lib[s-1] == 0x80 + 2*len(e):
            lib = lib[:s] + padded + lib[s+len(e):]
open('lib/arm64-v8a/libapp.so','wb').write(lib)
```

## Extract candidate UI strings

```python
import subprocess
subprocess.run(['strings','lib/arm64-v8a/libapp.so'], stdout=open('/tmp/all.txt','w'))
# ALL-CAPS labels and Title Case sentences are the UI; filter framework noise
```

Filter out Dart/Flutter framework strings (`@<digits>`, `flutter.*`, `dart:*`, `Widget`, `Render`, `Socket`, `HttpClient`, `Stream`, `Closure`). ALL-CAPS short strings and Title Case sentences that are not framework identifiers are the app's UI labels.

## TwoByteString (Thai/CJK) strings

Thai and CJK UI text is stored as `TwoByteString`: UTF-16LE bytes, same fixed-size rule as OneByteString — replacement must be ≤ original UTF-16 byte length, pad with `\x20\x00` (U+0020 space). Extract with `re.findall(rb'(?:[\x01-\x5b]\x0e){2,}', data)` (Thai codepoints 0x0E01–0x0E5B → low byte + `\x0e`), decode `'utf-16-le'`. A 1234-string app yielded ~50 login/menu strings worth translating; the rest are long tail — translate the visible screens first, iterate on user screenshots.

## Bulk auto-translate Thai/CJK via Google Translate (googletrans)

`googletrans` 4.0.0rc1 is installed but crashes on import with `httpcore 1.0.9` (`module 'httpcore' has no attribute 'SyncHTTPTransport'`). Fix the bad type annotation, then it works for bulk th→en:

```bash
sed -i 's/proxies: typing.Dict\[str, httpcore.SyncHTTPTransport\] = None/proxies: typing.Dict[str, typing.Any] = None/' \
  /usr/local/lib/python3.11/dist-packages/googletrans/client.py
```

Loop every extracted Thai string through `Translator().translate(t, src='th', dest='en')` with `time.sleep(0.12–0.2)` between calls (rate limit). A 1202-string pass takes ~5–8 min — run it with `background=true, notify_on_complete=true`, foreground caps at 600s. `googletransx` is also installed but its token acquirer is broken (`RE_TKK` None) — use `googletrans`, not `googletransx`.

## Force-fit long translations (same-length constraint defeated)

Most English is longer than the Thai original, so naive same-length skips ~75% (282/1202 fit). To force nearly all in, truncate the English to fit the original UTF-16 byte length: drop trailing words first, then hard-cut characters, then pad with `\x20\x00`. This pushed coverage to 2270 patches with only 182 untranslatable left. Tradeoff: truncated labels can read oddly ("CONTACT" → "CONTA"), so warn the user some strings are clipped.

```python
def fit_short(eng, o16):
    e16 = eng.encode('utf-16-le')
    if len(e16) <= len(o16): return e16
    words = eng.split()
    for n in range(len(words), 0, -1):
        cand = ' '.join(words[:n]).encode('utf-16-le')
        if len(cand) <= len(o16): return cand
    return e16[:(len(o16)//2)*2]
```

## Notes

- Route strings (`u/login`, `u/me`, `u/reg`, `u/st`, `u/pkgs`, `u/pw`) are also `OneByteString` objects; patching them to a different-length route is unsafe for the same fixed-size reason. No direct xrefs from `.text` (Dart AOT uses an object pool, not raw pointers) — `r2 axt` on the string address returns nothing, so manual redirect patching is impractical.
- After patching, rebuild + align + sign per the parent skill; verify `.so` stays `Stored`.
