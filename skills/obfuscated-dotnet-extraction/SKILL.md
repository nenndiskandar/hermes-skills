---
name: obfuscated-dotnet-extraction
description: Use when extracting data from obfuscated .NET/PE apps.
---

# Extracting data from obfuscated .NET applications

Proven on ANALIST Pro 5.1 (Kline-Remap, 16 MB PE32+ .NET, obfuscated with
Unicode class/method names and virtualized strings). Full findings live in
`/root/iscan/docs/RESEARCH_NOTES_ECU_KEYLESS.md` §11 and
`/root/iscan/docs/ANALIST_ECU_MAPS.md`; the container decryption is
documented in `/root/iscan/docs/FLASHPRO_DECRYPTION.md`.

## Environment

- `mono`, `mcs` are installed. Native Mono runs .NET assemblies directly.
- Wine CAN run .NET GUI apps after installing wine-mono — do not record "Wine has no CLR" as a limitation. Install once per prefix: download `wine-mono-11.3.0-x86.msi` from the wine-mono GitHub releases, then `DISPLAY=:99 WINEPREFIX=<prefix> wine msiexec /i wine-mono.msi /qn`. If `mscoree` still reports `CLRRuntimeInfo_GetRuntimeHost Wine Mono is not installed`, that step was missed or was run against a different prefix.
- Run GUI .NET apps headless: start `Xvfb :99` (background), then
  `DISPLAY=:99 mono app.exe`. Apps calling WMI
  (`ManagementObjectSearcher.Get()`) crash on Mono — expect license/HWID
  gates to fail; static + reflection analysis still works.
- `ikdasm <exe> > out.il` dumps IL even for obfuscated assemblies
  (217k lines was fine). `7z l` reads PE version info.

## Workflow

1. **Dump IL** (`ikdasm`) and ASCII/UTF-16 `strings`. Look for: PDB paths
   (reveals original project name), `FT_*` imports, version info.
2. **Virtualized strings**: `ldstr` disappears; strings are decoded at
   runtime by a static method `string Decoder(int index)` inside an
   obfuscated class. Do NOT try to name-match it via reflection
   (names are escapes like `A.\u0002\u0003`). Instead brute-probe:
   enumerate ALL static methods with signature
   `string(int)` via reflection, invoke each across an index range, and
   keep outputs that are printable ASCII. A known plaintext (e.g. a UI
   string seen elsewhere) pins the right method+index. Note: probe
   results vary per run — retry the exact working script shape if a
   refinement returns nothing.
3. **Encrypted managed resource**: find the 4-byte little-endian length
   prefix in the file to locate the blob. Plain XOR with the key byte does
   NOT work — there is always an extra transform. Instead call the
   obfuscated decoder directly: enumerate static methods with signature
   `byte[](long, Stream)` via reflection, invoke with
   `asm.GetManifestResourceStream(name)` and candidate keys. The decoded
   blob may itself be a nested PE (was: 15 MB blob → 34 MB
   ResourceAssembly.dll).
4. **Nested assembly**: `Assembly.LoadFrom(decoded.dll)`, then list and
   extract `GetManifestResourceNames()` — the real payload (maps,
   databases, images) is usually there as named resources.
5. Write probe scripts to /tmp, compile with `mcs`, run with DISPLAY set.
   Keep the working .cs — refinements of a working script beat rewrites.

## Cracking container encryption with known-plaintext pairs

When two tools ship the same ECU/data file in different states (one encrypted,
one plaintext), the same-named pairs are a known-plaintext attack setup:

1. **Detect the pairing by size delta.** Normalize names (lowercase, strip
   spaces, equalize extensions) and compare file sizes. A constant delta
   across every pair confirms the pairing but is NOT necessarily a header:
   a delta of exactly the cipher block size (16 for AES) is typically one
   full PKCS#5 padding block appended before encryption. Decrypt the WHOLE
   encrypted file first and strip trailing padding; only assume a leading
   header if whole-file decryption fails.
2. **Classify each side by entropy** before assuming which is which:
   Shannon entropy ≈ 7.9–8.0 bits/byte means encrypted or compressed
   (unusable directly); ≈ 6–7 with a large printable-ASCII fraction means
   plaintext/compressed data. `strings` on the low-entropy side often shows
   firmware identification strings (e.g. Keihin `^K03S201`) that confirm it
   is the decoded form.
3. **Rule out trivial transforms first**: try the body as a substring of the
   other file, single-byte XOR (count unique XOR values across differing
   bytes — 255 unique values means not a constant XOR), and block-wise
   common-substring scans. Only after these fail conclude real crypto.
4. **Characterize the cipher with differential pairs before attempting key
   recovery.** Find pairs whose plaintexts are near-identical (sort all
   name-matched pairs by byte-diff count; the best pairs differ in a handful
   of bytes). Then compare ciphertexts:
   - ct identical up to the pt-diff point and ~100% different after → block
     cipher with chaining (CBC/CFB-like); byte-wise ct⊕pt keystream recovery
     is useless.
   - ct differing at a fixed offset BEFORE the pt-diff point → the container
     layout is not 1:1 with the plaintext (interleaved header/metadata); there
     is no position-linear mapping to exploit.
   - Inconsistent offsets across different pairs confirm a structured
     container rather than a stream cipher over the raw file.
   - Identical ciphertexts for different plaintexts → the container normalizes
     content, or the two plaintext exports differ only in bytes the cipher
     never sees; do not treat those pairs as attack material.
5. **Reverse the encrypting app's own crypto code EARLY — it beats key
   derivation from pairs.** In apktool smali output run
   `grep -rl 'Cipher\|SecretKeySpec\|IvParameterSpec\|AES' smali*/`; the
   crypto class names the mode (`AES/CBC/NoPadding`) and usually holds the
   key and IV as plain ASCII `const-string` values right beside
   `Cipher.getInstance` (real example: key `0123456789ABCDEF`, IV
   `ABCDEF0123456789`, 128-bit key from a 16-char string). Verify at once:
   decrypt one encrypted file and byte-compare against its plaintext twin.
   Keep the known-plaintext pairs for this verification, not for deriving
   keys — position-linear reasoning about where ct-diff starts relative to
   pt-diff produced elaborate wrong container-layout theories (phantom
   headers, imaginary internal offsets) that whole-file AES with the
   code-found key invalidated in a single step.
6. **Decrypt the WHOLE file; a constant size delta is padding, not a
   header.** When the encrypted file is exactly 16 bytes (one AES block)
   larger than its plaintext twin, that is a full PKCS#5 padding block
   appended before encryption — decrypting the entire ciphertext and
   stripping trailing padding reproduces the plaintext byte-for-byte.
   Stripping a "leading header" first guarantees failure. Cross-check the
   decryption against ALL name-matched pairs, not just one: near-identical
   is expected (different tool versions differ in a few bytes), and an
   exact match against a *differently-named* twin is legitimate too (two
   filenames, one image).
7. **Decryption is the end of the extraction story, not the end of the
   work** — the decoded files still need structural decoding into usable
   tables (axis/grid offsets from a companion profile; see the map-decode
   section of `motorcycle-diagnostic-replication`).

## Pitfalls

- Never fabricate decoded output; if reflection returns empty, say so and
  try another candidate method/key.
- Save extracted blobs outside `/tmp` scratch if they matter (24 h prune):
  repo `assets/` or a backup tarball.
- Commit extracted data with author `USER <USER-EMAIL>` only.