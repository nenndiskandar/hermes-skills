name: github-pat
description: GitHub Personal Access Token storage and reuse for iskanFlix operations.

# GitHub PAT (Personal Access Token)

### Storage
- PAT disimpan di: `PATH-TO-GITHUB-PAT`
- File ini memiliki permission `600` (hanya owner yang bisa baca/tulis).
- JANGKA PAHAM: Jangan pernah commit file ini ke GitHub, jangan kirim ke orang lain, jangan ekspor ke environment yang tidak aman.

### Cara Gunakan
- Untuk `git push` ke GitHub repositories USER, gunakan PAT ini sebagai password saat diminta.
- CLI akan meminta: `Username for https://github.com: USER` dan `Password for https://github.com: [token]`.
- Atau gunakan `git credman` atau konfigurasi git credential helper:
  ```bash
  git config --global credential.helper 'store --file ~/.git-credentials'
  # atau
  git config --global url."https://iscan:@github.com/".insteadOf "https://github.com/"
  ```

### Rotasi & Pemulihan
- Jika PAT curang (ter-expose atau expired), generate token baru di GitHub Settings → Developer Settings → Personal Access Tokens.
- Simpan token baru ke `PATH-TO-GITHUB-PAT` dengan `chmod 600`.
- Update di seluruh repo yang menggunakan token lama.

### Contoh Script Validasi
```bash
# Cek apakah PAT ada dan tidak expired
if [ -f PATH-TO-GITHUB-PAT ] && [ -s PATH-TO-GITHUB-PAT ]; then
    PAT=$(cat PATH-TO-GITHUB-PAT)
    echo "PAT tersedia: ${PAT:0:8}...${PAT: -4}"
else
    echo "ERROR: PAT tidak ditemukan di PATH-TO-GITHUB-PAT"
    echo "Generate token baru di: https://github.com/settings/tokens"
fi
```

### References
- Digunakan di skill `iskanflix-operations` untuk `git push` dan `git operations`.
- Tidak pernah disertakan dalam summary atau output publik — selalu [REDACTED] di luar file `github_pat`.