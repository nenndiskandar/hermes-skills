#!/usr/bin/env python3
"""Decrypt a cf-manager stored Cloudflare API token.

Usage:
  ENCRYPTION_KEY=<container env value> python3 decrypt_cf_token.py /path/to/cf-manager.db [account_id]

Prints the plaintext token to stdout (handle with care — do not paste into chat).
Wire format: ivHex:encHex (tag appended to ciphertext) or legacy ivHex:tagHex:encHex.
"""
import sys, os, sqlite3, hashlib

try:
    from Crypto.Cipher import AES
except ImportError:
    sys.exit("pycryptodome required: pip install pycryptodome")

db = sys.argv[1] if len(sys.argv) > 1 else "/root/cf-manager/data/cf-manager.db"
account_id = sys.argv[2] if len(sys.argv) > 2 else "1"
key_raw = os.environ.get("ENCRYPTION_KEY")
if not key_raw:
    sys.exit("set ENCRYPTION_KEY env var (from: docker inspect cf-manager)")

key = (bytes.fromhex(key_raw) if len(key_raw) == 64 and all(c in "0123456789abcdefABCDEF" for c in key_raw)
       else hashlib.sha256(key_raw.encode()).digest())

row = sqlite3.connect(db).execute(
    "SELECT api_token FROM accounts WHERE id=?", (account_id,)).fetchone()
if not row or not row[0]:
    sys.exit(f"no api_token for account {account_id}")

parts = row[0].split(":")
if len(parts) == 2:
    iv, combined = bytes.fromhex(parts[0]), bytes.fromhex(parts[1])
    cipher = AES.new(key, AES.MODE_GCM, nonce=iv)
    plain = cipher.decrypt_and_verify(combined[:-16], combined[-16:])
elif len(parts) == 3:
    iv, tag, ct = (bytes.fromhex(p) for p in parts)
    cipher = AES.new(key, AES.MODE_GCM, nonce=iv)
    plain = cipher.decrypt_and_verify(ct, tag)
else:
    sys.exit("invalid ciphertext format")
print(plain.decode())
