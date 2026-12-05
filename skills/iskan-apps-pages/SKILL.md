---
name: USER-apps-pages
description: Use when adding a new public page to USER-apps (port 3008).
---

# Adding pages to USER-apps

Every new public page under /root/USER-apps/public/ MUST follow the house layout:

## Header + Footer (wajib)

Semua halaman di bawah `apps.DOMAIN-NENDI-WEB-ID` (baik `index.html` maupun halaman tool / subdomain apps seperti `quota.html`, `konverter.html`) WAJIB menggunakan header dan footer global yang seragam:

```html
<body>
<header class="hd">
  <div class="hd-in">
    <span class="logo" aria-hidden="true">✦</span>
    <div>
      <h1>Iskan Apps</h1>
      <p>Semua aplikasi digital dalam satu tempat</p>
    </div>
  </div>
</header>
...konten...
<footer class="ft">v1 &middot; &copy; 2026 USER &middot; <a href="https://DOMAIN-NENDI-WEB-ID">DOMAIN-NENDI-WEB-ID</a></footer>
<script src="nama.js"></script>
</body>
```

- Judul spesifik halaman / tool (misal "Konverter Config", "Cek Kuota") ditaruh di dalam body/panel konten bersama icon badge SVG squircle, BUKAN menggantikan header global `.hd`.
- `<link rel="stylesheet" href="app.css?v=N">` di `<head>` (selalu naikkan `?v=N` saat ada perubahan visual).
- Link footer halaman tool bisa kembali ke `"/"` atau `https://DOMAIN-NENDI-WEB-ID`.
- Daftarkan app card-nya di /root/USER-apps/server.js array `apis` dengan `url:'/nama.html'` + `icon:'key'`. **Icon = STRING key, bukan emoji.** Registry `icon` field holds a key into the `ICONS` SVG map in `app.js` (e.g. `'bike','gauge','signal'`). Halaman tool pakai inline SVG Lucide (stroke currentColor) di icon panel konten, bukan emoji. Emoji di UI = slop, dilarang.

## House design tokens (iOS Style Dark Mode — Ringan & Enteng)
Gunakan native system font stack tanpa webfont eksternal berat (0 KB Google Fonts) agar secepat kilat:
`font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "Helvetica Neue", Arial, sans-serif;`

- **Background**: True Black `#000000` (iOS OLED look, tanpa heavy animated gradients).
- **Surface Card**: `#1c1c1e` (iOS dark surface), radius `20px` (mobile `18px`), hairline border `0.5px solid rgba(255, 255, 255, 0.08)`.
- **Icon Squircle**: `#2c2c2e` (iOS app icon shape), radius `14px` (mobile `12px`), ukuran `58px` (mobile `50px`), icon SVG `stroke="currentColor"`.
- **Tombol Action (Buka)**: iOS App Store capsule button (`border-radius: 20px`), background `rgba(255, 255, 255, 0.12)`, text Apple Blue `#007aff`, `align-self: center`, `min-width: 88px`.
- **Pemisah Hairline**: `0.5px solid rgba(255, 255, 255, 0.12)` antar grup kartu.
- **Sentuhan Interaktif iOS**: `transition: transform 0.12s ease`, saat aktif/ditekan `transform: scale(0.98)`.

## Referensi halaman yang sudah benar

- /root/USER-apps/public/quota.html (Cek Kuota)
- /root/USER-apps/public/konverter.html (Konverter Config: flex column 100vh biar textarea output memaksimalkan ruang)

## App registry & index grid

- index.html render #appList dari /api/apps via app.js; static file di /api/apps TIDAK punya URL -> warning
- app.js menampilkan; sortir URL-first.
- **Icon kartu = SVG Lucide, bukan emoji.** `app.js` punya map `ICONS` (kunci: `bike, clapperboard, gauge, film, layoutGrid, globe, cpu, folder, bot, cloud, smartphone, gamepad, convert, signal, music, tv, terminal`) berisi SVG Lucide inline (stroke `currentColor`, size via CSS `.card .ico svg`). Di server.js `apis`, field `icon:` = string key ke map itu (bukan emoji). Unknown key -> fallback icon layout-grid. CSS `.card .ico` = squircle 40px (mobile 34px) background `--surface2` + border, icon 22px (mobile 18px) warna `--muted`. Header `.logo` halaman tool juga pakai inline SVG Lucide, bukan emoji.
- Grid: desktop auto-fill minmax(260px,1fr); mobile (<=480px) WAJIB 2 kolom `repeat(2,1fr)` — jangan diubah ke 1fr.
- app.css media query <=480px menyesuaikan card tipis (padding 13px, font kecil, tombol open full-width)
- PITFALL: `#appList` di index.html JANGAN dikasih class `grid` — app.js sudah render section `.sec` yang berisi `.grid` sendiri. Kalau `#appList` tetap `grid`, tiap `.sec` jadi grid-item dan layout kacau. Biarkan `#appList` jadi block biasa.
- **App registry sortir:** di `app.js`, pisahkan aplikasi menjadi 3 section terpisah menggunakan divider visual (`border-top: 1px solid var(--border)`), TANPA judul section atau label kategori (jangan beri label "Private", "Hosted", dsb):
  1. **Hosted apps**: URL diawali `/` (cth: `/konverter.html`, `/quota.html`).
  2. **Non-hosted / Subdomain apps**: URL diawali `http` (cth: `https://oto...`, `https://clip...`).
  3. **Private apps**: Tanpa URL (tidak ada link Buka).
  Di dalam tiap kelompok, urutkan secara alfabetis.
- **Card visual & alignment:**
  - Card rata tengah (`align-items: center; text-align: center`).
  - Icon squircle berada di atas judul (`52px` desktop, `42px` mobile), icon SVG ukuran `24px`/`20px` dengan warna `var(--lime)`.
  - Tombol CTA `Buka` membentang full-width dengan `margin-top: auto` agar presisi di dasar card.
  - Hover effect mewah: subtle glow `var(--lime-dim)` dan transform lift.
- **Kalkulator & Tools dalam PWA (cth. BengkelKu):** Saat menambahkan halaman/fitur kalkulator atau tools khusus ke PWA (cth. `views/*.html` di `oto-dashboard`), ikuti pola modular: view file di `public/views/`, registrasi di `VIEW_FILES` (app.js), tambah tombol tab/nav di shell (`index.html`), update fungsi navigasi (`setPortalView`, `currentView`, `showViewNow`, `showView`, `backFabGo`), dan pastikan service worker `sw.js` memasukkan file view baru ke dalam `SHELL` array agar caching PWA offline tetap utuh.
- **Data-only UI rule (Dilarang Halusinasi/Mengarang):** Semua komponen teknis harus strictly by data:
  - Data yang ada di `motors.json`/`bengkelku.db`: `bore`, `stroke`, `cc`, `komp`, `tangki`, `rooler`, `belt`, plus `transmisi`/`varian` untuk deteksi matic.
  - **TIDAK ADA** data RPM per CVT (1000/1200/1500/2000 RPM) atau kekerasan per kopling di database resmi pabrikan. Jangan buat opsi RPM fiktif sebagai pilihan baku. Tampilkan hanya kode part OEM asli per CVT/per kopling/roller set dari DB (`parts` table).
  - Perhitungan teknis (bore-up cc, rasio gir, selisih bobot roller) harus berupa rumus matematis baku murni (`π/4 × Bore² × Stroke`, `Gigi Belakang ÷ Gigi Depan`), tanpa teks klaim performa yang mengada-ada.
- **Konverter Proxy (Subconverter Backend):**
  - Gunakan `MetaCubeX/subconverter` (v0.9.2+) sebagai service lokal (`127.0.0.1:25500`), bukan binary tindy lama yang gagal mem-parse VLESS Reality.
  - Sumber link jangan pakai skema `data:` URI (ditolak sebagai invalid subscription) — gabungkan link proxy mentah dengan pemisah pipa `|` (`vmess://...|vless://...|trojan://...`) lalu URL-encode ke parameter `url=`.
  - Format output Clash standar subconverter adalah single-line inline (`- {name: ...}`). Agar rapi expanded block-style per baris, parse bagian `proxies:` dengan `js-yaml` (`import * as jsyaml from 'js-yaml'`) lalu dump via `jsyaml.dump({ proxies: [...] }, { indent: 2, lineWidth: -1, noRefs: true })`.

## Sparse output
Kalau halaman hasilnya panjang (mis. converter YAML), body flex column height 100vh + .cv-wrap overflow-y auto supaya textarea mengisi layar, header/footer tetap nempel.

## Sub-app integration check (diagnose broken deployed apps)

Kalau app di registry (mis. music.DOMAIN-NENDI-WEB-ID) "acak-acakan" atau tidak berfungsi:

**Langkah diagnostik WAJIB sebelum meng提议 fix:**

1. Cek apa yang running di port target:
   ```bash
   # Contoh: music.DOMAIN-NENDI-WEB-ID → port 3009
   ss -tlnp | grep 3009
   # Lihat cmdline process di port itu
   cat /proc/<PID>/cmdline | tr '\0' ' '
   ```
2. Cek working directory process — apakah merujuk ke direktori yang BENAR:
   ```bash
   ls -la /proc/<PID>/cwd
   ```
3. Bandingkan dist/ yang di-serve dengan source code working directory:
   ```bash
   # Dist yang serve vs source
   diff <(find /path/to/dist -type f | sort) <(find /path/to/src/../dist -type f 2>/dev/null | sort)
   # Atau cek apakah git log di working dir cocok dengan tanggal deployment
   cd /path/to/working/dir && git log --oneline -3
   ```
4. Cek apakah app butuh backend API (Cloudflare Workers, proxy, dll):
   - Cari `fetch()` ke endpoint eksternal di dist/assets/*.js
   - Cek apakah `M.api` atau konstanta serupa merujuk ke URL yang ada
   - Kalau app butuh CF Workers tapi belum di-deploy → app akan render tapi tidak berfungsi

**Pitfall:** Service bisa "running" (port listen, HTTP 200) tapi serve dist/ yang salah (stale, dari repo upstream bukan fork kustom). Browser melihat UI rendering tapi API calls gagal → "acak-acakan". Cek dist/ deployment, bukan hanya process status.

## Setelah edit
User yang cek sendiri di browser — jangan self-verify (preference user). Tapi restart service + cek HTTP 200 boleh untuk memastikan tidak crash.
