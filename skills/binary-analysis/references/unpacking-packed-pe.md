# Unpacking packed PE binaries on a Linux host

When a sample reports as packed (e.g. `file` says "PECompact2 compressed",
ASPack, UPX, FSG), static `strings` returns only packer/Delphi runtime noise.
Most packers unpack themselves into memory at launch — exploit that instead of
fighting a static unpacker.

## Working recipe (verified for PECompact2 + Delphi)

```bash
# 1. Headless Windows GUI runtime
apt-get install -y wine32 wine64 xvfb x11-apps imagemagick tesseract-ocr
dpkg --add-architecture i386 && apt-get update -qq && dpkg --configure -a

# 2. Run the sample under a virtual display; leave it running
Xvfb :99 -screen 0 1024x768x24 &
DISPLAY=:99 wine "SAMPLE.exe" &

# 3. Find the wine process for the exe and dump its mapped image base
ps aux | grep -i SAMPLE.exe
# PE image base is usually 0x401000; find the end from objdump -h sections
# (e.g. CODE @0x401000 size 0x6d000, .rsrc @0x595000)
grep -E '^[0-9a-f]+-[0-9a-f]+ rw' /proc/$PID/maps
dd if=/proc/$PID/mem bs=4096 skip=$((0x401000/4096)) \
   count=$(((0x595000-0x401000)/4096)) of=unpacked.bin

# 4. Read the unpacked strings (UTF-16LE matters for Delphi/.NET Windows GUI)
strings -a -e l -n 4 unpacked.bin | grep -iE 'license|key|serial|hwid|valid|register'

# 5. Optional: screenshot + OCR the UI to learn its purpose and input fields
DISPLAY=:99 xwd -root -out s.xwd && convert s.xwd s.png
tesseract s.png stdout
```

## Pitfalls

- `dpkg --add-architecture i386` then `apt-get install wine32` may land in a
  half-configured state (`iU`); finish with `dpkg --configure -a` before `wine`
  works.
- Without Xvfb, Wine GUI apps fail with `nodrv_CreateWindow` and never unpack.
- The `.rsrc` section is usually NOT compressed; its strings are readable from
  the original file and reveal the toolkit (e.g. Delphi `TntWare` controls,
  `DelphiApplication` manifest).
- A labeled sample may be a third-party plugin, not the named product: identify
  it from unpacked strings (registry keys like `Software\\TheEnigmaProtector2\\...`,
  plugin API names such as `Enigma_Plugin_OnSaveKey`) before describing it.
- RAR5 archives with method `v6:2M:m3` are rejected by p7zip ("Unsupported
  Method") and the extracted files come out 0-byte. Build unrar from rarlab
  source (`unrarsrc-*.tar.gz` → `make`) and use `./unrar/unrar x -o+ archive`.

## .NET assemblies

- `monodis` can segfault on larger modern assemblies; `ikdasm` handles them.
  Pipe to a file and grep `ldstr` for the app's string table and method names.
- For late-bound VB-style calls (`Microsoft.VisualBasic.CompilerServices.NewLateBinding::LateGet`),
  config keys like `checksum_offset` are read from JSON by name — the constant
  is in the resource/config, not inlined in the IL.

## Obfuscated .NET: use the app's own decoder via Mono reflection

When `ikdasm` succeeds but every meaningful `ldstr` is gone (strings virtualized
behind calls like `string A.'\u0002\u0003'::'nt32)(int)`), and the encrypted
managed resource refuses static parsing, drive the app's OWN decoder methods
with reflection. This works on rename-obfuscated .NET where method bodies are
intact — no ConfuserEx/de4dot required.

### Recover virtualized strings

Enumerate all types/static methods; candidate decoders return `string` and take
one `int`:

```csharp
var asm = Assembly.LoadFrom("sample.exe");
foreach (var t in asm.GetTypes())
  foreach (var m in t.GetMethods(BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Static)) {
    var ps = m.GetParameters();
    if (m.ReturnType != typeof(string) || ps.Length != 1 || ps[0].ParameterType != typeof(int)) continue;
    for (int i = 0; i < 0xF000; i++) {
      try {
        var s = m.Invoke(null, new object[]{i}) as string;
        if (!string.IsNullOrEmpty(s) && s.Length > 2 && s.All(c => c >= 32 && c < 127))
          Console.WriteLine(i + "\t" + s);
      } catch { }
    }
  }
```
Run with `DISPLAY=:99 mono dumpstrings.exe` — native Mono loads the assembly
even when WinForms fails to render. Sample a wide index range first, then
narrow to the range that holds the labels you need. The printable-ASCII filter
drops binary garbage.

### Decrypt embedded resources

Find the decoder by signature — typically `byte[] (long, Stream)` or
`byte[] (int, Stream)` — and call it with `Assembly.GetManifestResourceStream(name)`:

```csharp
var asm = Assembly.LoadFrom("sample.exe");
var dec = /* the byte[](long, Stream) method found by reflection */;
foreach (var n in asm.GetManifestResourceNames())
  using (var s = asm.GetManifestResourceStream(n)) {
    var bytes = (byte[])dec.Invoke(null, new object[]{97L, s});
    File.WriteAllBytes("decoded_" + n, bytes);
  }
```
- **Feed the assembly's resource STREAM, not raw bytes carved from the PE.**
  A hand-extracted blob (found by searching for the 4-byte length prefix in
  the file) makes these decoders return a zero-length array — they consume
  stream position/format metadata the raw blob lacks.
- The key argument can be a red herring: try 0/1/any constant; if every value
  yields the same output length, the decoder ignores it or derives the real
  key elsewhere. Don't over-invest in reverse-engineering that argument.

### Decoded resource is often another assembly

Check the output with `file` — an embedded `ResourceAssembly.dll` can itself be
a PE32 .NET assembly. Load THAT with `Assembly.LoadFrom` and enumerate
`GetManifestResourceNames()` again: data files (map BINs, databases, images)
that were invisible in the outer binary appear here. Recurse until the
resources are plain data.

### Pitfalls

- `mcs` targets an older C# language level: `using var x = ...;` fails with
  CS1525. Use `using (Stream s = ...){ ... }` blocks.
- Mono throws NotImplementedException on WMI (`ManagementObjectSearcher.Get()`),
  so a WinForms app may crash at its license/HWID gate on UI load. That does NOT
  block reflection-based extraction — don't chase the license gate to reach
  embedded data.
- Prefer native `mono` over Wine for reflection tooling; Wine Mono may be
  absent while the native runtime is present and sufficient.
