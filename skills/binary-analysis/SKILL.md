---
name: binary-analysis
description: Use when analyzing PE binaries or .NET assemblies.
---

# Binary Analysis

Analyze compiled binaries, PE executables, and .NET assemblies to inspect structure, extract metadata, identify obfuscation, and locate license or authentication validation routines.

## Getting the binary out of an installer first

Installed payloads differ from the installer; never analyse the setup executable itself.

- **Inno Setup** (detect: `strings -el` contains "This installation was built with Inno Setup"):
  install silently into a throwaway directory and always pass a log, which is the only
  authoritative file manifest — an "empty-looking" installer often really ships 7-8 files.

  ```bash
  pgrep -f 'Xvfb :99' || Xvfb :99 -screen 0 1024x768x24 &
  export WINEPREFIX=/root/.wine-analist DISPLAY=:99
  wine SETUP.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR='C:\target' /LOG='C:\install.log'
  ```

  ```python
  import re
  log = open('/root/.wine-analist/drive_c/install.log','rb').read().decode('utf-8','ignore')
  print(re.findall(r'Dest filename: (C:\\[^\r\n]+)', log))
  ```

  Launch GUI payloads with the terminal tool in background mode (never `&`), then read the
  screen with `DISPLAY=:99 import -window root shot.png`.

- **Packed-proxy signal:** if shipped DLLs imply one runtime (`DotNetZip.dll`,
  `Newtonsoft.Json.dll` → .NET) but `data.find(b'BSJB')` is `-1`, the metadata is encrypted
  by a protector. Section names and sizes are deliberately corrupted and only base Win32
  imports (`kernel32`, `user32`, `advapi32`, `gdi32`, `ole32`, `shell32`, `version`) survive.
  A tiny `#US` stream means all user strings are re-materialised at runtime, so string
  hunting is a dead end — switch to dynamic analysis or stop and report.

## Procedure

1. **Identify File Type and Architecture:**
   - Run `file` or inspect PE headers (MZ, PE signature, machine type, sections, COM descriptor for .NET assemblies) to determine platform, architecture, and compiler/framework (.NET, native, Go, Rust, etc.).
   - Check entropy and section names for packers or protectors (e.g. ConfuserEx, SmartAssembly).

2. **Extract ASCII and Unicode Strings:**
   - Extract both ASCII (`\x20-\x7e`) and UTF-16LE strings (standard in .NET assemblies).
   - Filter strings against relevant domain keywords: license, key, auth, token, config, eval, error messages, debug PDB paths.

3. **Inspect Metadata and Code Logic:**
   - For .NET assemblies, inspect namespaces, classes, methods, and dynamic code generation (`CSharpCodeProvider`, `CodeDomProvider`).
   - Locate asset or license file references (e.g., `kunci.anl`, configuration files, embedded resources).
   - Analyze cryptographic primitives (`DESCryptoServiceProvider`, hashing, token verification) associated with license checks.

## Key/IV Extraction from Binary

When analyzing a .NET assembly for hardcoded encryption parameters:

1. **Search for the `szIV` / `KEY` patterns in raw bytes** — these often contain 80-byte hardcoded values (16-byte key + 16-byte IV + 48-byte payload/metadata).
   - Example: `KEY` at offset `0x360490` → 80 bytes starting with `4b4559d6a7543f81dfc824372a525c38...`
   - `szIV` at offset `0x77e650` → 48 bytes starting with `537a4956ca8b0fc4c84172b0be571b7a...`

2. **Split 80-byte blocks into key/IV/ciphertext:**
   - First 16 bytes → key candidate
   - Next 16 bytes → IV candidate
   - Remaining bytes → payload/ciphertext or metadata

3. **Use the `kunci.anl` segments as a reference:** The file format itself often reveals the key/IV split:
   - Segment 1 (16 bytes) = key
   - Segment 2 (16 bytes) = IV
   - Segment 0 (80 bytes) = ciphertext (key + IV + encrypted data)

4. **Decrypt and verify:**
   - Use Python `Crypto.Cipher.AES` or `Crypto.Cipher.DES` (pycryptodome) to decrypt Segment 0 with the extracted key/IV.
   - Check if plaintext contains expected structure (HWID, name, phone, etc.).
   - If decryption fails, try different combinations (key/IV swapped, DES vs AES, different key lengths).

5. **Patching the MD5 in the binary (when needed):**
   - The MD5 hash is often stored as a 16-byte raw value (not ASCII string) in the .NET metadata or code section.
   - Search for the hash in various forms: raw bytes, reversed bytes, XOR'd with a constant, or as a UTF-16LE string with length prefix.
   - Use a hex editor or Python `bytes.replace()` to patch the binary with the new MD5.
   - **Caution:** The .NET assembly may compute MD5 at runtime; if the comparison is hardcoded in IL, patching the string/byte array may not work without IL rewriting.

## Packed samples & .NET tooling

- For packed PE/Windows GUI samples, obfuscated .NET assemblies, and extracting encrypted embedded resources, read `references/unpacking-packed-pe.md` — covers the Wine + Xvfb + `/proc/$PID/mem` dump that recovers self-unpacking packers, RAR5 extraction, `ikdasm` over `monodis`, and the Mono-reflection technique for calling an obfuscated app's own string/resource decoders without deobfuscators.

## Pitfalls

- **Do not trust ASCII-only string extraction on .NET or Windows binaries:** UTF-16LE Unicode strings are default in .NET assemblies; always search both or unicode strings will be missed.
- **Do not confuse packers with obfuscation:** High entropy or custom section names indicate protectors or packers that require unpacking or specialized de-obfuscation before method bodies can be decompiled.
- **Creating a new `kunci.anl` with different HWID/owner/phone:** The file MD5 will change from the hardcoded value in `ANALIST Pro.exe` (`c7e41136cbabcb0efc958f5e6d17c367`). The application checks MD5 of the entire file at startup; a mismatch will cause license validation to fail. To use a custom `.anl`, you must also update the MD5 hash embedded in the binary (via .NET resource edit or hex-patch), OR reuse the existing file structure without altering its contents.
- **Stand-alone client keygen generation without Python on target:** When providing a license key generator (.bat) for Windows users, drive PowerShell's `[System.Security.Cryptography.Aes]::Create()` directly inside the batch script using embedded base64 keys/IVs; this avoids dependency on installed Python/PyCryptodome on the user's workstation.
