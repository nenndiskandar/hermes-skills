# License Key File Formats (`.anl` and Similar)

Files like `kunci.anl` (used by ANALIST Pro and similar .NET apps) have a predictable structure. Recognize the format before attempting any decode or hash comparison.

## Format

1. **Version prefix:** A leading token before `|`, e.g. `1|` or `2|`. Not always present.
2. **Base64 segments separated by `//`:** Each segment decodes to raw bytes (often 16- or 80-byte chunks). The first segment is typically the primary payload; subsequent segments are auxiliary data (IV, HMAC, salt, etc.).
3. **Segment lengths:**
   - 16-byte segment → DES/AES key or IV (single block)
   - 24-byte segment → 3DES key
   - 32-byte segment → AES-256 key
   - 80-byte segment → encrypted payload block

## Validation workflow

1. **Read the raw bytes** of the license file (do not treat as text — use `File.ReadAllBytes` equivalent).
2. **Compute MD5 and SHA-256 of the entire file** (or of each segment). The primary hash (MD5 of the whole file) is typically the one checked against a hardcoded value in the application.
3. **Check which segments are keys vs. IVs:** In DES, a 16-byte segment is the key; in AES, a 16-byte segment is the IV or key depending on position. If two 16-byte segments exist, one is likely the key and one the IV.
4. **Look for hardcoded keys/IVs in the binary:** Search the .NET assembly strings for `DES`, `Rijndael`, `AES`, `DESCryptoServiceProvider`, `CreateDecryptor`, `CreateEncryptor`, `FromBase64String`, `Convert.FromBase64String`. These indicate the decryption routine.
5. **Identify the validation method:**
   - `DESCryptoServiceProvider` → DES (8-byte block, key typically 8 bytes, IV 8 bytes)
   - `Rijndael`/`AesCryptoServiceProvider` → AES (16-byte block, key 16/24/32 bytes, IV 16 bytes)
   - `Rfc2898DeriveBytes` → PBKDF2 key derivation from a passphrase

## Decryption attempts

When you have the license file and suspect DES:

```
Key (16 bytes): <segment 1>
IV  (16 bytes): <segment 2>
Ciphertext:     <segment 0, first 80 bytes>
```

Run DES decrypt with the extracted key/IV. If the decrypted output contains readable ASCII or known structure (e.g., JSON, XML, plain text with hardware ID), you have the right combination.

If DES fails, try AES with 16-byte key from segment 1 and 16-byte IV from segment 2.

## Generating Native Keygens / Batch Scripts

When delivering keygens for Windows environments without requiring Python or third-party dependencies:
- Use a `.bat` wrapper running an embedded PowerShell script invoking `[System.Security.Cryptography.Aes]::Create()` with CBC mode and PKCS7 padding.
- Embed base64-encoded static Key and IV directly:
  ```powershell
  $aes = [System.Security.Cryptography.Aes]::Create();
  $aes.Mode = [System.Security.Cryptography.CipherMode]::CBC;
  $aes.Padding = [System.Security.Cryptography.PaddingMode]::PKCS7;
  $aes.Key = [Convert]::FromBase64String('<base64_key>');
  $aes.IV = [Convert]::FromBase64String('<base64_iv>');
  ```
- Reassemble the 3 segments: `Base64(Ciphertext) + '//' + Base64(Key) + '//' + Base64(IV)` and output to `kunci.anl`.

## Pitfalls

- **Do not confuse the whole-file MD5 with segment hashes.** The application typically checks the MD5 of the entire file (or of a specific segment). Compute both and compare.
- **Base64 decode is not encryption.** The file is base64-encoded binary data; always decode before attempting cryptographic operations.
- **`kunci.anl` is not a text file.** Do not use text-reading tools; always read as binary and decode segments individually.
