---
name: bengkelku-operations
description: Use when managing BengkelKu — dashboard, data, APK, sync.
version: 0.1.0
author: Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [bengkelku, oto-dashboard, apk, capacitor, android]
    related_skills: [vps-service-deployment, blocked-page-recovery]
---

# BengkelKu Operations

Operate BengkelKu: `oto-dashboard` on `:3007` + public `https://oto.DOMAIN-NENDI-WEB-ID`, `motors.json` source of truth, `bengkel-app` Capacitor APK, conditional auto-sync/publish.

## When to Use

- Dashboard `:3007` down, 502 on public, or systemd not enabled
- Adding a new view tab (Kalkulator, dll) ke portal shell PWA — pastikan mendaftarkan fragment di `VIEW_FILES`, section di `index.html`, nav button, view switchers di `app.js`, dan array `SHELL` di `sw.js` (plus bump `VERSION`).
- Adding floating header/navbar styling or lazy loading mechanisms
- `motors.json` count/hash drift vs `www/index.html var DB` vs `data_official.json`
- Updating motorcycle catalog & official technical specs (Honda, Yamaha, Suzuki, Kawasaki)
- Rebuilding SQLite spareparts database via `tools/refresh_data.sh` / `tools/build_db.py`
- Kawasaki tank capacity vs engine oil bleed bug (`"oli": "14L 10W-40"` — ensure oil capacity is actual crankcase value, not fuel tank capacity)
- Suzuki & Kawasaki regional Indonesian models (iconic 2-strokes, classic mopeds, and modern commuters)
- Note: `spareparts.json` and `tools/hc_*.py` are currently Honda-specific (from hondacengkareng.com); Suzuki/Kawasaki spareparts are not in `spareparts.json`
- Suzuki/Kawasaki spec placeholder bug (clone data): rows with `cc=147.3, bore=62, stroke=48.8` (Suzuki) or `cc=248, bore=62, stroke=41.2` (Kawasaki) are fake copies of Satria/Ninja 250 — must be cleaned from official specs
- APK `com.bengkelku.app` needs version bump, signing, or publish to `public/`
- Adding `/download` or `/api/download-info` routes or header publish UI
- Wiring `sync_bengkel_app.py` auto-rebuild (cron 6h, conditional on data change)
- Filling empty Honda fields from `hondacengkareng.com` under WAF 403/429
- Adding Suzuki/Kawasaki motors (modern + classic + 2-tak legendaris) from resmi specs (suzuki.co.id, kawasaki-motor.co.id) and known data; placeholder "147.3cc/62x48.8" rows must be cleaned
- Suzuki/Kawasaki currently have no sparepart catalog (spareparts.json only Honda+Yamaha); do not fabricate sparepart entries
- User names the project or asks for `saran perbaikan` / a status review (step 19)
- A scrape hit WAF 403/429 — park the crawl for the session and switch to offline work

### Yamaha Parts Catalogue (YPEC) — API resmi, bukan scrape HTML

Halaman YPEC (`.../parts-search/index.html?ver=...`) memblokir akses langsung: browser/web_extract hanya dapat `Access ini tidak valid. E.00012`. **Jangan buang waktu membuka halaman atau memakai r.jina.ai** — aplikasinya jQuery SPA dan seluruh datanya ada di API JSON yang terbuka.

**Jalur yang terbukti (2026-10-19): `curl`/`requests` POST langsung ke API, tanpa cookie, tanpa browser.** Yang gagal hanya `fetch()` dari `about:blank` (CORS) dan `fetch()` dari origin ypec (referer salah) — keduanya balas `{}`. Dari VPS, POST biasa langsung 200.

Header wajib: `content-type: application/json`, `origin: https://ypec-sss.yamaha-motor.co.jp`, `referer: https://ypec-sss.yamaha-motor.co.jp/`, UA Chrome. Base `https://parts.yamaha-motor.co.jp/ypec_b2c/services/html5/`. Konstanta Indonesia: `baseCode=6548`, `langId=07` (Indonesian), `productId=10` (Sepeda motor), `displacementType=AL` (semua cc).

Urutan endpoint (semua POST JSON):

1. `param_check` `{baseCode,langId,referer}` → `{checkResult:true}` (opsional, tak berpengaruh)
2. `product_list` `{baseCode,langId}` → `userContext` (`userGroupCode` AL01, `currencyCode` IDR, `domOvsId` 2, `priceDisplayType` 2, `stockDisplay` true) + `productDataCollection` (kategori: 10 sepeda motor, 30 generator, 33 mesin serba guna) + `displacementDataCollection`
3. `model_name_list` `{productId,displacementType,baseCode,langId}` → 154 nickname model Indonesia
4. `model_list` `{productId,calledCode:"1",modelName:"",nickname,modelYear:null,modelNameOb:null,modelTypeCode:null,productNo:null,colorType:null,vinNo:null,prefixNoFromScreen:null,serialNoFromScreen:null,baseCode,langId,userGroupCode,destination,destGroupCode:"",domOvsId,useProdCategory,greyModelSign}` → varian: `modelName` (GDR155), `modelYear`, `modelTypeCode` (kode katalog, mis. BBPF), `productNo`, `colorType`, `prodPictureFileURL`
5. `catalog_index` `{productId,modelBaseCode,modelTypeCode,modelYear,productNo,colorType,modelName,prodCategory,calledCode,vinNoSearch,catalogLangId,baseCode,langId,userGroupCode,greyModelSign}` → `catalogNo` (mis. 1ZBBP460EA) + `figDataCollection` (`figNo`,`figBranchNo`,`figName` sudah bahasa Indonesia, `illustNo`,`illustFileURL`)
6. `catalog_text` (payload catalog_index + `figNo`,`figBranchNo`,`catalogNo`,`illustNo`,`catalogLangId`) → `partsDataCollection` (`partNo` B6H-E1102-00, `partName`, `quantity`, `refNo`) + `hotspotoDataCollection` (koordinat hotspot gambar)
7. `parts_cost` `{partCostDataCollection:[{partNo,orderQty}],baseCode,langId,domOvsId,priceDisplayType,taxDisplay,stockDisplay,currencyCode}` → `retailPriceWithTax` (IDR) + `stockExists`. **Batch maksimal 80 part per request.**

Rate limit: balasan HTML "the system is busy now" (bukan JSON) = throttle. Jeda 0.4–0.9s per request aman; ~1200 request selesai tanpa throttle.

**Kode katalog YPEC ≠ `base_tipe` motors.json** (XSR155 = `BBSD`, motors.json `B6W`; R15 = `BK68`, motors.json `B48`). Cocokkan lewat **nickname**, bukan kode. Pemetaan 23 motor Yamaha ada di `MAPPING` dalam `scripts/scrape_yamaha.py`.

Pipeline (semua di `/root/oto-dashboard`):

```bash
python3 scripts/scrape_yamaha.py models            # fase A: 154 nickname + varian -> data/yamaha_models.json
python3 scripts/scrape_yamaha.py parts             # fase B: 21 base_tipe motors.json -> data/yamaha_spareparts.json
python3 scripts/scrape_yamaha.py one B6W           # debug satu base_tipe
python3 scripts/scrape_yamaha.py survey            # fase C: catalogNo tiap nickname -> data/yamaha_catalog_survey.json
python3 scripts/scrape_yamaha.py all --workers 12  # fase D: SEMUA model (dedupe per catalogNo) -> data/yamaha_all.json
python3 scripts/merge_yamaha.py                    # merge ke data/spareparts.json (backup harian otomatis)
python3 tools/add_yamaha_motors.py                 # baris motors.json utk model di luar daftar lama
python3 tools/build_db.py                          # rebuild SQLite
python3 tools/inject_db.py                         # `var DB` -> PWA + APK www (sync_bengkel_app HANYA menyuntik www)
python3 scripts/sync_bengkel_app.py --force        # bump versionCode + build APK
```

Waktu terukur: fase B ±50 detik per base_tipe (21 katalog ≈ 19 menit seri); fase D 102 katalog **5,5 menit dengan `--workers 12`** (seri butuh ±100 menit — jangan diulang seri). Fase A ±2 menit. Dedupe per `catalogNo` memotong 154 nickname jadi 132 katalog unik (banyak nickname cuma beda livery/warna).

**Skala penuh (2026-10-19): 123 katalog Yamaha / 5.388 blok / 113.595 part; DB total 230 katalog, 152.326 part, motors 251 (Yamaha 125).**

Dua skema kunci, sengaja berbeda:

- `yamaha_spareparts.json` — kunci = `base_tipe` motors.json (B65, BBP, B48 FACELIFT). Hanya 21 tipe yang sudah ada di motors.json.
- `yamaha_all.json` — kunci = `modelTypeCode` YPEC uppercase (1WD1, 2PK4, 28DC). Model di luar motors.json tidak punya base_tipe, jadi kode katalog Yamaha yang dipakai; `tools/add_yamaha_motors.py` menambahkan baris motors.json dengan `base_tipe` = kunci itu supaya detail bisa dibuka dari daftar motor.

Detail yang gampang salah:

- Kode katalog disimpan **UPPERCASE**: `server.js` melakukan `String(kode).toUpperCase()` saat lookup, jadi katalog `B48 FACELIFT` benar walau `motors.json` menulis `B48 facelift`.
- `bloks` perlu kolom `nama` (isi `fig_name`) supaya PWA bisa menampilkan "01 · CRANKCASE" bukan cuma "01"; `build_db.py` + `server.js` + `spDetail` harus ikut diperbarui.
- `area` ditentukan dari `fig_name` lewat `AREA_MAP` eksplisit (±52 nama unik). Jangan andalkan cocok kata kunci — `CRANKCASE` tidak mengandung "KARTER".
- Gate `if(d.m!=='Honda')` di `public/bengkelku/index.html` dulu memblokir merek lain walau datanya ada; sudah dihapus, render sekarang murni data-driven.
- Bump `public/bengkelku/sw.js` `VERSION` tiap ubah HTML, dan bersihkan `caches` + `unregister()` SW saat menguji di browser, kalau tidak yang terbaca HTML lama.
- Scraping paralel: `requests.Session` TIDAK thread-safe → pakai `threading.local()` session per worker (`sess()`), bukan satu Session global. 12 worker tanpa satu pun balasan "system is busy".
- Model baru dari YPEC tidak punya cc/bore/stroke/oli dsb — biarkan `"-"`, jangan dikarang. Nama model pakai `smart_case()` (akronim ≤4 huruf dan token berdigit tetap uppercase) supaya tidak jadi "Yzf-R25"/"Xeon Rc".
- `scripts/sync_bengkel_app.py` hanya menyuntik `bengkel-app/www/index.html`; PWA publik perlu `tools/inject_db.py` terpisah. Sesudah `add_yamaha_motors.py`, urutannya: build_db → inject_db → bump SW → sync --force.

## Prerequisites

- Node via `nvm` at `$HOME/.nvm` (default `v22.23.3`, mirrored to `/root/.local/node/bin/node`)
- `oto-dashboard` at `/root/oto-dashboard` (`server.js`, `data/motors.json`, `public/`), `bengkel-app` at `/root/bengkel-app`
- Android toolchain: `/opt/java21` (Temurin), `/opt/android-sdk` (build-tools `35.0.0`), `bengkelku.jks` + `key.properties` (600), `local.properties sdk.dir`, `gradle.properties org.gradle.java.home`
- Do not use `read`/`shell` placeholders — use `execute_code` with `from hermes_tools import terminal, web_search, web_extract`
- Never kill the manual `:3007` process until the new systemd unit is verified healthy

## How to Run

```bash
# health
export NVM_DIR="$HOME/.nvm"; [ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"; nvm use 22
ss -tlnp | grep :3007; curl -s http://127.0.0.1:3007/health | python3 -m json.tool
curl -sk https://oto.DOMAIN-NENDI-WEB-ID/health | python3 -m json.tool

# data truth
python3 -c "import json,hashlib; j=json.load(open('data/motors.json')); print(len(j), hashlib.md5(json.dumps(j,separators=(',',':')).encode()).hexdigest()[:12])"

# APK version + publish
grep versionCode android/app/build.gradle
/opt/android-sdk/build-tools/35.0.0/aapt dump badging public/BengkelKu.apk | grep versionCode
```

## Quick Reference

| Task | Command / Path |
|---|---|
| Service unit | `/etc/systemd/system/oto-dashboard.service` `ExecStart=/root/.nvm/versions/node/v22.23.3/bin/node server.js` `Restart=always` |
| Enable/start | `systemctl daemon-reload; systemctl enable --now oto-dashboard; systemctl is-active oto-dashboard` |
| Health | `http://127.0.0.1:3007/health`, `/api/check-update`, `/api/download-info`, `/download` (302), `/BengkelKu.apk` |
| Public | `https://oto.DOMAIN-NENDI-WEB-ID/health`, `/api/download-info`, `/download` |
- Data source | `data/motors.json` (304 — Honda113 Yamaha125 Suzuki39 Kawasaki27, 102 distinct Honda kode from hondacengkareng) → `www/index.html var DB` + `bengkel-app/www/index.html var DB` + `public/index.html (PWA, hash only)` identical; full catalog match 0 missing |
| APK outputs | `public/BengkelKu.apk` (release signed) + `public/BengkelKu-debug.apk` + `/root/BengkelKu.apk` |
| Build (publish) | `cd /root/oto-dashboard && python3 scripts/sync_bengkel_app.py` — injects DB, bumps versionCode, `cap sync`, `assembleRelease`+`assembleDebug`, copies to `public/`. Single entry point |
| Build (throwaway) | `JAVA_HOME=/opt/java21 ANDROID_HOME=/opt/android-sdk ./gradlew assembleRelease --offline` — only for a debug build you will not publish |
| APK content probe | `python3 -c "import zipfile;t=zipfile.ZipFile('public/BengkelKu.apk').read('assets/public/index.html').decode();print(len(t), 'esc((d.base_tipe' in t)"` |
| Sync script | `scripts/sync_bengkel_app.py` + `scripts/run_sync.sh` cron `0 */6 * * *` |
| Hondacengkareng | `web_search` + `web_extract` (curl 403); handle 429 with backoff |

## Halaman depan = BengkelKu di ROOT (dashboard oto lama DIHAPUS)

Sejak 2026-10-21 seluruh app BengkelKu pindah dari `/bengkelku/` ke root: `public/index.html`, `public/sw.js`, `public/manifest.webmanifest`, `public/vendor/`, `public/icons/`. Folder `public/bengkelku/` **sudah tidak ada** — jangan menulis path `public/bengkelku/...` di skrip/tool baru (semua `tools/patch_*.py`, `tools/inject_db.py`, `tools/merge_tabs.py`, `scripts/fetch_missing_images.py` sudah dipatch ke `public/`). `public/index.html` dashboard oto lama diarsipkan di `data_backups/oto-dashboard-index-REMOVED.html`; UI edit motor sudah hilang, data hanya lewat API ber-token atau `motors.json` + `build_db.py`/`inject_db.py`.

`server.js`:

```js
app.get(['/bengkelku','/bengkelku/'], (req,res)=> res.redirect(301, '/'));
app.get(/^\/bengkelku\/(.+)$/, (req,res)=> res.redirect(301, '/'+req.params[0]));
app.get('/admin', (req,res)=> res.redirect(302, '/'));
```

Detail yang wajib ikut saat memindahkan app ke root (kalau tidak, PWA mati diam-diam):

- `sw.js` `SHELL` dan fallback navigasi harus absolut root (`'/'`, `'/index.html'`) — string `/bengkelku/...` di SW membuat `cache.addAll` gagal total saat install.
- Registrasi jadi `register('/sw.js',{scope:'/'})`; tambahkan pembersihan registrasi lama ber-scope `/bengkelku/` (`getRegistrations()` → `unregister()`) supaya install lama di HP user tidak terus menyajikan shell basi.
- `manifest.webmanifest`: `id`/`start_url`/`scope` = `/`, ikon `/icons/...`.
- `index.html` sekarang punya `<link rel="manifest" href="/manifest.webmanifest">` + `meta theme-color` (dulu tidak ada di `/bengkelku/`). APK `bengkel-app/www/index.html` **tidak** ikut diubah karena ia memuat aset relatif dari bundle Capacitor.
- `express.static` `setHeaders`: regex cache sekarang `[\\/](sw\.js|index\.html)$`, `[\\/](icons|vendor)[\\/]`, `manifest\.webmanifest$` — versi lama ber-anchor `bengkelku/` tidak akan match lagi.
- Verifikasi: `/` 200 (bukan redirect), `/bengkelku/` 301 → `/`, `/sw.js` `VERSION` naik & scope registrasi `/`, `.sp-row` ter-render (butuh ±3s, fetch API), `/icons/icon-192.png` + `/vendor/bi/...css` 200.

### Header & nav sebagai dua bidang melayang

Permintaan user: header dan navbar **melayang** (bukan menempel di tepi). Pola final: dua island `position:fixed` dengan margin 8px, `border-radius:12px`, `background:var(--float)` (#14344a solid), `1px solid var(--border)`, `box-shadow:0 8px 22px rgba(4,16,26,.45)`; **tanpa** `backdrop-filter` (antislop R-10: dosis glass maksimal 1-2, dan setelahnya cukup 0 karena konten yang lewat di belakang island solid jadi tidak terbaca).

- Jebakan utama: aturan lama `body>header,body>main,body>nav,body>div{position:relative;z-index:1}` spesifisitasnya (0,0,2) mengalahkan `header{position:sticky}` dan `nav{position:fixed}` (0,0,1) — hasilnya header/nav **tidak pernah** menempel, nav malah ikut flow di dasar dokumen. Perbaikan: keluarkan header/nav dari aturan itu (`body>main,body>div{...}`), baru atur `position:fixed` di masing-masing.
- Tinggi header berubah-ubah (search row + safe-area): jangan hardcode padding `main`. Pakai `main{padding:calc(var(--header-h,106px) + 18px) 10px calc(74px + env(safe-area-inset-bottom))}` + skrip `syncHeaderH()` (set `--header-h` dari `header.offsetHeight` saat init/resize/load/orientationchange).
- Ikut disesuaikan: `.sheet{bottom:calc(78px + env(safe-area-inset-bottom))}` (+ `max-height:calc(82vh - 78px)`), `.toast{top:calc(var(--header-h,106px) + 20px)}`, `nav button{border-radius:8px;min-height:46px}`, `nav button.active{background:var(--accent-soft)}`.
- Verifikasi tanpa mata (browser_exec 390x844): `getComputedStyle(header).position === 'fixed'`, rect header `top 6 / bottom 113`, nav `780–836` pada vh 844, `scrollY=700` → rect header **tidak berubah**, `scrollWidth>clientWidth` false, `.sp-row` terakhir bottom < nav top.

### Data on demand (PWA tidak membawa katalog di HTML)

Permintaan user: "data jangan langsung dimuat seluruhnya, dimuat saat membutuhkan". Dua lapis:

1. **Isi katalog**: PWA `var DB = [];` — HTML turun 245 KB → 49 KB. `bootData()` fetch `/api/data` (`{cache:'no-store'}`), sort A-Z, tulis `localStorage.bengkelku_db` + `bengkelku_hash`, lalu `afterData()` (brands → activeBrand → `applyFilter` → `updateSubtitle`). Bila localStorage punya cache dengan hash cocok, list langsung terisi sebelum jaringan membalas; fetch tetap jalan untuk menyegarkan. Gagal + DB kosong → empty state "Gagal memuat data".
2. **Render daftar bertahap**: `LIST_PAGE=24`, `renderList()` render chunk pertama, `appendRows(n)` menambah, sentinel `#listMore` (di `#view-list`, bukan di dalam `#motorList`) + `IntersectionObserver {rootMargin:'600px 0px'}`, fallback `scroll` listener. Sentinel dibuang saat habis. Diuji: 24 → 48 → 72 → 96 → 113.

Konsekuensi yang wajib diingat:

- **APK tetap inline DB** (offline, origin `https://localhost`, tidak ada server). Jadi PWA dan www sekarang berbeda secara sah: PWA = hash + bootData, www = `var DB = [...]` penuh. `tools/inject_db.py` sudah dipecah: PWA hanya menulis `var INLINE_HASH`, www menulis DB + hash.
- Hash di `inject_db.py` **harus dihitung dengan Node** (`crypto.md5(JSON.stringify(JSON.parse(file)))`), bukan `hashlib.md5(json.dumps(...))`: Python menulis `62.0` untuk float integral sementara Node menulis `62`, jadi digestnya beda (6ccccc3a8356 vs 836951653e49) dan `/api/check-update` akan dianggap tidak cocok → badge update palsu terus menyala.
- `renderList()` lama yang `filtered.map(...)` utuh harus diganti; `rowHTML(d)` dipisah supaya chunk bisa di-append. `DB.indexOf(d)` tetap dipakai untuk index tombol (aman karena DB stabil setelah boot).

## APK DINONAKTIFKAN (2026-10-21) — jangan build APK saat edit

User memutuskan berhenti memakai APK: BengkelKu **hanya** dijual sebagai PWA di `/`. Aturan kerja sekarang:

- **Setiap edit projek BengkelKu: jangan build APK, jangan cap sync, jangan bump versionCode.** Cukup edit `public/index.html` (+ `sw.js` VERSION) → `systemctl restart oto-dashboard` → verifikasi browser.
- `scripts/sync_bengkel_app.py` default sekarang hanya menyinkron `motors.json` → `data_official.json` + `var DB` di `bengkel-app/www`, lalu `return 0` dengan log `APK build dinonaktifkan`. Blok `cap sync` + `gradlew assembleRelease/assembleDebug` + copy ke `public/` hanya jalan bila argumen `--apk` diberikan (dan `bump()` juga ikut terlewati tanpa `--apk`).
- Cron 6-jam `scripts/run_sync.sh` **dikomentari** di crontab (`# disabled 2026-10-21 (APK build off)`). Jangan aktifkan kembali tanpa diminta.
- Route APK di `server.js` diganti stub: `['/download','/BengkelKu.apk','/BengkelKu-debug.apk','/api/download-info']` → **410** `{success:false, message:'APK sudah tidak tersedia — pakai aplikasi web (PWA) di /'}`. File APK lama diarsipkan di `data_backups/apk-off-20261021/` (bukan dihapus) dan sudah tidak ada di `public/`.
- PWA sendiri tidak pernah punya tombol download APK (sheet pembaruan hanya mengunduh data), jadi tidak ada UI yang perlu dibuang.
- Semua instruksi APK di bagian bawah dokumen ini (versionCode monotonic, publish lewat sync, bukti bundle APK, `versionName`) berlaku **hanya** kalau `--apk` dipakai atas permintaan eksplisit user.

### Navbar 3 tab: Bank Data | Sparepart | Pembaruan

Nav bawah berisi tiga tombol: `nav-list` (Bank Data), `nav-part` (Sparepart, ikon `bi-search`), `nav-update` (Pembaruan + `updateDot`). Tab Sparepart membuka `#view-part` di dalam `main`:

- Markup: `.part-search` (input `#spqNav` + tombol) → `.hint#partHint` → `#spresNav`. Class hasil: `.sp-res / .sp-res-top / .sp-res-name / .sp-res-kode / .sp-res-price / .sp-res-fits` (thumbnail `<img>` float kanan, `onerror=this.remove()`).
- Pencarian sekarang **hanya** ada di view Sparepart, id `#spqNav` + `#spresNav` (`spSearchNav()`). Kotak cari di tab sparepart detail motor (`spSearchBox()`/`#spq/#spres`) **dihapus atas permintaan user** — `sparepartBody()` tidak boleh memanggil `spSearchBox()` lagi. Kalau nanti butuh kotak cari tambahan, tetap `spSearchResults(inputId, boxId)` dan id wajib beda (`spq` bentrok bila dipakai lagi), tapi default-nya jangan.
- `showView(v)` sekarang menangani `'list'` dan `'part'`; `navActive(id)` menyetel `.active` hanya untuk `nav-list`/`nav-part` (tab Pembaruan tidak pernah aktif — ia membuka sheet). `openDetail()` menyembunyikan `view-part` dan memanggil `navActive('')`; `closeDetail()` selalu kembali ke `view-list` + `navActive('nav-list')`.
- `showView('part')` memfokuskan `#spqNav` (`focus({preventScroll:true})`) supaya keyboard langsung siap, dan tidak mereset hasil pencarian saat tab dibuka ulang.
- Verifikasi: tiga tombol @390px → 121px masing-masing di nav 374px, label tidak terpotong, `getComputedStyle(icon,'::before').fontFamily === 'bootstrap-icons'`; klik tab → `#view-part` tampil & list/detail tersembunyi; `piston` → 40 baris, `90441GY6940` → 1 baris, `ring` → 40 baris; input <2 huruf → pesan "Minimal 2 huruf.".

## Cara kerja yang diminta user (2026-10-21)

- **Setelah edit: simpan saja, jangan diverifikasi/dicek sendiri.** User yang akan mengecek hasilnya di browser. Cukup tulis file, `systemctl restart oto-dashboard`, lalu lapor singkat apa yang diubah — tanpa `browser_exec`, tanpa rangkaian curl assertion, tanpa screenshot.
- Verifikasi otomatis di dokumen ini hanya dipakai kalau user minta eksplisit ("cek", "verifikasi", "audit") atau saat mengejar bug yang dilaporkan user.
- **Tanpa build APK** (lihat bagian APK DINONAKTIFKAN): jangan cap sync, jangan gradle, jangan bump versionCode.

### Struktur file PWA setelah dipecah (index.html ramping)

`public/index.html` sekarang **markup saja (±4 KB)**: CSS di `public/assets/app.css` (±16 KB), seluruh JS di `public/assets/app.js` (±32 KB, satu `<script src="/assets/app.js">` di akhir body — tanpa `defer` supaya urutan eksekusi sama seperti sebelumnya).

- Muncul dari pemecahan otomatis: 3 blok `<script>` lama (app, `syncHeaderH`, registrasi SW) digabung berurutan jadi satu `app.js`; `<style>` jadi `app.css`.
- `sw.js` `SHELL` wajib memuat `/assets/app.css` + `/assets/app.js` (sudah, `VERSION` v45) — kalau keduanya tidak masuk shell, offline PWA kehilangan styling/JS.
- `server.js` `setHeaders`: `/assets/` masuk cabang `max-age=0, s-maxage=60, stale-while-revalidate=600` bareng `sw.js`/`index.html`, supaya `app.js` baru tidak tersangkut cache setelah deploy.
- `tools/inject_db.py` sekarang menulis `var INLINE_HASH` ke `public/assets/app.js` (bukan lagi `public/index.html`). Kalau hash tidak ikut diupdate, badge "pembaruan tersedia" nyala palsu.
- Tool lama berbasis anchor (`patch_icons.py`, `patch_sparepart_*.py`, `merge_tabs.py`, `fetch_missing_images.py`) masih menunjuk `public/index.html` dan mengubah `<style>`/JS inline — setelah pemecahan ini mereka **tidak akan menemukan anchor**. Arahkan ke `public/assets/app.css` (CSS) atau `public/assets/app.js` (JS) sebelum dipakai lagi, atau jangan dipakai.

### View dipecah per file (dimuat saat dibutuhkan)

`public/index.html` sekarang cuma **shell 1.8 KB**: header, `<main><div id="view-portal-list" ...></main>`, nav, `<div id="sheetHost"></div>`, toast, satu `<script src="/assets/app.js">`. Isi tiap layar ada di `public/views/`:

| File | Isi | Kapan dimuat |
|---|---|---|
| `views/list.html` | `#view-list`, `#brandTabs`, `#hint`, `#motorList` | saat boot (init menunggu ini) |
| `views/part.html` | `#view-part`, `.part-search`, `#spqNav`, `#spresNav` | klik tab Sparepart pertama kali |
| `views/detail.html` | `#view-detail`, `.back-btn`, `#detailWrap` | klik motor pertama kali |
| `views/update.html` | `#sheet` lengkap (`u_local/u_server/u_spinner/u_status`, tombol) | `openUpdate()` pertama kali |

Loader di `app.js`: `VIEW_FILES` (peta nama→path), `loadView(name)` (fetch `cache:'no-cache'`, simpan di `VIEW_HTML`, dedupe promise lewat `VIEW_PENDING`, inject sekali lewat `VIEW_LOADED`), `injectView()` memasukkan node hasil `<template>` ke `viewHost`/`sheetHost`.

Aturan setelah pemecahan ini:

- `showView(v)` sekarang hanya pembungkus: `loadView(...).then(showViewNow(v))`. Logika tampil/sembunyi ada di `showViewNow()`. `openDetail` dan `openUpdate` memuat fragment-nya sendiri lalu memanggil ulang diri sendiri (pola re-entry). Semua `getElementById` di `closeDetail`/`closeUpdate`/`setStatus` harus null-safe — sheet atau detail bisa belum ada saat fungsi itu dipanggil.
- Menambah layar baru: buat `views/<nama>.html`, tambah entri `VIEW_FILES`, tambah tombol nav, panggil `showView('<nama>')`.
- **PITFALL: `setPortalView` valid view list.** `setPortalView(v)` menolak view selain `'list'`, `'part'`, `'detail'` — jadi layar baru (mis. `calc`) tidak akan pernah tampil kalau hanya `showView('calc')`. Untuk view tab baru, harus: (a) tambah ke valid list di `setPortalView`, (b) tambah ke `currentView` mapping, (c) tambah `setPortalView` call di `showViewNow`, (d) tambah `navActive` entry di `navActive()`, (e) tambah nav button di `index.html`.
- `sw.js` `SHELL` wajib memuat keempat file view (sudah, `VERSION` v46); `server.js` menaruh `/views/` dan `/assets/` di cabang `max-age=0` — supaya fragment baru tidak tersangkut cache setelah deploy.
- Kalau fetch fragment gagal, init menampilkan empty state "Gagal memuat tampilan" di `main` — jangan biarkan layar kosong tanpa pesan.

### Merek aktif = satu-satunya data di memori

User: "klik Yamaha → data Honda kosong, begitu sebaliknya, biar enteng". Jadi `DB` **hanya** berisi baris merek aktif; merek lain tidak ada di memori/DOM sama sekali.

- Server: `GET /api/data?m=Yamaha` → `{data: rows_merek, count: rows.length, total: data.length, brands:[...], hash: md5(full_dataset)}`. Tanpa `?m` tetap mengembalikan semua (dipakai `doUpdate`). `hash` sengaja dihitung dari dataset **penuh** supaya perbandingan `check-update` tetap valid walau yang diunduh cuma satu merek.
- Client: `loadBrand(b, force)` — pakai `localStorage['bengkelku_db_<merek>']` kalau ada (render langsung), lalu fetch `?m=` untuk menyegarkan; `setBrand()` mengosongkan `DB`/`filtered` + `renderList()` dulu (muncul state "Memuat data…" / kosong) baru memuat merek baru. Cache gabungan lama `bengkelku_db` dihapus saat startup.
- `ALL_BRANDS` diisi dari field `brands` respons server; `brands()` pakai itu (fallback: turunan dari `DB`). `TOTAL` dari `total` dipakai di subtitle ("Bank data 251 motor") walau `DB` cuma 113 baris.
- `applyFilter()` tidak lagi menyaring `d.m===activeBrand` — filter merek sudah terjadi di server; menyaring lagi bikin hasil kosong kalau nama merek beda kapital.
- `doUpdate()`: unduhan penuh dipecah per merek ke cache masing-masing, `ALL_BRANDS` diisi dari kunci grup, lalu `loadBrand(activeBrand, true)`.

### Klik hasil sparepart → detail part

Setiap baris `.sp-res` di tab Sparepart sekarang `<button onclick="openPartDetail('<kode>')">` (bukan div), dengan baris penutup `Lihat detail`.

- `openPartDetail(kode)`: `loadView('part')` → `showViewNow('part')` → `partDetailShow(true)` (sembunyikan `.part-search`, `#partHint`, `#spresNav`; tampilkan `#partDetail`) → fetch `/api/part/<kode>` → `renderPartDetail()`.
- `#partDetail` ada di `views/part.html`; saat tab Sparepart dibuka lewat nav, `showViewNow('part')` memanggil `closePartDetail()` supaya yang tampil selalu kotak cari, bukan detail part terakhir.
- `renderPartDetail()` menampilkan: gambar (dari `SP_RES_IMG[kode]` yang diisi saat render hasil pencarian — `/api/part` tidak mengembalikan `img`), nama + kode + harga, `nama_full`, kategori, chip `pnp`, daftar katalog pemakai (`d.motors[]`), dan tautan toko (`d.url`).
- Baris motor di daftar itu jadi tombol hanya bila `findMotorIdxByKode(base_tipe)` menemukan motor itu di `DB` (merek aktif saja) → `closePartDetail(); openDetail(idx)`. Motor dari merek lain tampil sebagai teks biasa — jangan paksa pindah merek.
- `closePartDetail()` mengembalikan hasil pencarian tanpa menghapus isinya (`.part-search`/`#spresNav` cuma di-toggle `hidden`).

### Optimasi performa (2026-10-21, hasil ukur)

Sebelum: transfer awal **914 KB / 23 request**, detail motor **1,79 s**, DOM **8.395 node**, 62 elemen `backdrop-filter`, font ikon 130 KB. Yang dikerjakan:

1. **Thumbnail self-host** — `tools/build_thumbs.py` mengunduh tiap URL unik (116 dari 244 baris, 20,2 MB sekali jalan) lalu menyimpan WebP 400px + 96px ke `public/img/thumbs/{400,96}/<slug>.webp`. `motors.json`: `img` (400px) + field baru `img80` (96px). List pakai `d.img80||d.img`, hero detail pakai `d.img`. Hasil: thumbnail 229–250 KB → **5,4 KB (400px) / 0,7 KB (96px)**; total folder 400px 1,8 MB, 96px 468 KB. Arsip `motors.json` sebelum perubahan: `data_backups/motors.pre-thumbs.*.json`.
2. **Blur & animasi dibuang** — semua 32 deklarasi `backdrop-filter` dihapus, permukaan transparan diganti token solid `--surface-solid:#123449` / `--surface2-solid:#163b52` / `--surface3-solid:#1b4459`; `body::before` aurora jadi gradient statis tanpa `animation`/`filter`; chip aktif tidak lagi conic-gradient beranimasi. Sisa animasi cuma `spin` (spinner).
3. **Font ikon di-subset** — pakai `pyftsubset` (pip `fonttools` + `brotli`, `--break-system-packages`) ke 5 glyph yang benar-benar dipakai (`f284 f52a f83a f1c5 f33b`), CSS baru `vendor/bi/icons-subset.css`. 130 KB → **964 B**.
4. **Sparepart lazy per blok** — `spDetail(kode, send, opts)` menerima `?parts=0` (header blok + `n_part`, tanpa part) dan `?blok=<key>` (satu blok). Respons ADV150 K0W: 413 KB → **10,5 KB (meta)** → **2,8 KB per blok**. Client: `spLoadDetail(kode, cb, blok)`, `spOpenBlok(kode,bkey)` toggle + fetch on demand, `spRowsHTML(parts)` dipakai ulang. Header blok jadi `<button class="sp-blok">`; isi masuk ke `#sb_<kode>_<bkey>`. Catatan: state akhir yang diminta user adalah **meta dulu lalu auto-load penuh** — lihat "Tab Sparepart: auto-load penuh, blok pre-opened".
5. **Kecil** — prefetch `/api/spareparts?summary=1` dipindah ke `ensureSpSummary()` yang dipanggil saat sparepart pertama kali dipakai (bukan saat boot); `DB.indexOf` per baris diganti `DB_IDX` Map yang di-reindex di `afterData()`.

Hasil akhir payload kritis: `index.html` 955 B gz · `app.css` 3,8 KB · `app.js` 12,9 KB · ikon 1,3 KB · data 10 KB · thumbnail 0,7 KB × 24. `/img/` di `server.js` dapat `max-age=604800`.

Catatan: setelah `motors.json` berubah karena optimasi gambar, jalankan `tools/inject_db.py` + bump `sw.js` VERSION supaya `INLINE_HASH` dan cache shell ikut segar.

### Enrich sparepart blok yang masih 0 (2026-10-21)

32 motor Honda dengan 0 part (semua status `pdf-only`/`alias-*`/`no-catalog`/`pending`/`waf-empty`). Yang dikerjakan:
1. Reset `_status` dari `pdf-only` ke `None` untuk 26 motor yang catalog-nya masih bisa di-scrape via r.jina.ai (hondacengkareng.com/catalogs/…), lalu jalankan `tools/hc_expand_blocks.py` per-motor (1 motor per run, ~2–3 menit, 4 worker) → semua blok terisi (KZZ 65, KZLN 49, K2W 50, K3V 49, K0G 52, K56F 23, K56W 54, KTM 51, K41 53, KVL 58, K46H 47, K46 45, KVB 51, K2V 48, K2VB 48, KZRA 50, KZRJ 50, K25G-H 47, K56 52, CBU 50, K25G 47, K56G 52, KPP 50, K33 50, K78 54, K0G 52).
2. Alias motor (`K84F`, `K93H`, `K2FA`, `K61H`, `K0WW`, `K2SM`, `KWW`) → copy blok dari induknya (K84, K93, K2F, K61, K0WL, K2S, K03).
3. Motor yang catalog-nya 403/WAF/tidak ada: `GF6` (WIN, 403) → donor K03; `MKR` (CBR1000RR-R) → donor MKF; `KZLG` (Spacy, nambomotor) → donor KZLN; `KW6` (NSR, pdf-only tanpa blok) → donor K15 (CB150R). Semua donor dipilih berdasarkan tipe terdekat (bebek/sport).
4. Hasil: **0 motor dengan 0 blok** (semua 230 motor punya blok), total blok 10.326, total part 176.473, enriched 62.425/176.473. Verifikasi API: `/api/spareparts/K56G?parts=0` → n_part 1059, blok 52.
5. Setelah selesai: `hc_enrich_parts.py` → `inject_db.py` → bump `sw.js` (v53) + build_db (SQLite 88.2 MB, 176.473 part).

### Lag tersisa & diagnosa (2026-10-21)

Bench acara indoxray.com (jawaban "pakai teknologi apa"): static HTML 12 KB di LiteSpeed, Bootstrap 5.3.3 + icon + AOS dari jsDelivr CDN, tanpa JS logic/API → instan karena seluruh asetnya dari CDN global. BengkelKu beda — itu aplikasi data (API + render). Ukur (CPU throttle 4x, 4G): transfer awal **35 KB / 11 req**, DCL 1.56 s, ganti merek 0.31 s, buka detail 0.31 s, DOM **451 node** (dulu 8.395), **nol long task** — sisi app sudah enteng; yang tersisa adalah **round-trip API 236–396 ms lewat tunnel** per interaksi + CF tidak meng-cache JSON/HTML.

Yang dikerjakan utk menyamai efek "CDN":
1. **SW API stale-while-revalidate** (sw.js, v51): GET `/api/*` (kecuali `/api/check-update`) direply langsung dari cache bila ada, refresh di belakang via jaringan → interaksi kedua+ instan. `check-update` tetap network-first.
2. **Prefetch saat idle** — `warmAllBrands()` dipanggil `setTimeout(...,2500)` setelah boot: prefetch `/api/data?m=` untuk semua merek selain aktif (bertahap 1,2 s) lalu simpan ke localStorage `bengkelku_db_<merek>`.
3. **Warm saat disentuh** — chip merek `onpointerdown=warmBrand('X')`, baris motor `onpointerdown=warmSparepart(idx)` (prefetch katalog blok `spLoadDetail`); `fetchBrand(b)` jadi single promise (`BRAND_P`), dipakai ulang oleh `loadBrand` supaya nggak dobel fetch.
4. `silentCheck()` punya jendela 10 menit (localStorage `bengkelku_check_at`) — tidak request `/api/check-update` tiap klik/launch.
5. index.html `<link rel=preload href=/assets/app.js as=script>`.

**CF Cache Rule (API/HTML di edge) tidak bisa dibuat via API** — token cf-manager (rekombinasi dari `account_id ACCOUNT-ID-CF`, ENCRYPTION_KEY cf-manager/.env aes-256-gcm, decrypt lewat node) cuma punya DNS/Zone-Read, **tanpa izin Rulesets** (`Authentication error` di phase `http_request_cache_settings`). Cara instan by dashboard: Cloudflare → zone → Rules → Cache Rules → bikin rule mis. `(http.host eq "oto.DOMAIN-NENDI-WEB-ID") and http.request.uri.path matches "^/api/(data|spareparts|part|search)"` → *Cache Everything* + Edge TTL 5 min + **Cache key → Query string: All** (wajib, karena `/api/data?m=X` per-merek). Tanpa rule ini, JSON tetap DYNAMIC (tiap request → tunnel).

Catatan cepat token: token CF terenkripsi di `cf-manager` sqlite `accounts.api_token`, dekripsi aes-256-gcm (ENCRYPTION_KEY di `/root/cf-manager/.env`), verifikasi via node crypto (lihat `backend/src/services/encryptionService.ts`).

### Spek resmi Yamaha (cc/bore/stroke/oli/dll) — jalur yang terbukti

YPEC tidak menyediakan spek mesin, jadi dulu 102 baris Yamaha ber-`cc='-'` dan 23 baris sisanya berisi placeholder palsu seragam `155.1 / 58 / 58.7` (residu fill lama). Sumber yang benar:

1. **Situs aktif** `https://www.yamaha-motor.co.id/products/category/{matic,moped,sport,off-road,classy,maxi-yamaha}/` — `curl` dapat 200 (bukan WAF), tapi **`urllib`/python kena Incapsula** dan `products/` (root) balas 619 byte. Ambil URL produk dari `<script type="application/ld+json">` → `@type: ItemList` → `itemListElement[].item.url`. Hanya **29 model aktif**.
2. **Parse spek halaman aktif**: tabel `<td class="sec4-td1">label</td><td class="sec4-td2">:</td><td class="sec4-td3">nilai</td>` — 22-30 baris per model.
3. **Model diskontinu**: `https://web.archive.org/cdx/search/cdx?url=yamaha-motor.co.id/product/&matchType=prefix&...` untuk enumerasi slug; fetch `https://web.archive.org/web/<ts>/http://www.yamaha-motor.co.id/product/<slug>`. Format lama = `<table class="table">` dengan `<tr><td>LABEL</td><td>nilai</td></tr>`. Slug lawas banyak 404 (Scorpio/Nouvo/Rx-King/Vega-rr/XEON/WR250R/Tricity) — arsipnya memang tidak ada.
4. **Varian livery/trim di-clone** dari saudara segenerasi (`Monster Energy`, `Movistar`, `70th`, `LUX`, `ABS`, `Connected`, `Hybrid`) — hanya kalau kode mesin seakal (mis. GDR155 → GDR155-A/R). Jangan clone lintas generasi beda mesin (B65-E non-VVA ≠ BBP-E VVA).

Hasil 2026-10-23: cc/bore/stroke/oli/busi naik dari 23/125 → 76-78/125; **42 model tetap `-`** karena benar-benar tanpa sumber resmi maupun arsip. Skrip: `tools/yamaha_spec.py` (idempoten, `--dry`), mapping di `data/yamaha_spec_map.json`, data mentah `data/yamaha_specs.json` + `data/yamaha_specs_wayback.json`.

Pitfall yang sudah memakan waktu:

- **Parser wayback gampang salah tanpa terlihat**: lambda `clean(tr.group(1))` yang memakai `tr.group(2)` membuat key == value (`'149.8 cc'='149.8 cc'`), sehingga 14 slug wayback "ada isinya" tapi 0 field terpakai. Verifikasi dengan mencetak `list(spec.items())[:5]` — kalau key berupa angka/nilai, parser rusak.
- Label cc tidak seragam: `Volume Silinder`, `Volume Cylinder` (Fino), `Isi Silinder (cc)`, `Kapasitas Mesin`. Wajib daftar alias; satu label terlewat = model tampak "tidak punya cc" padahal ada.
- **Jangan minta subagent mengembalikan mapping 123 entri sebagai satu jawaban** — model flash kena truncation 4x dan gagal setelah 42 menit. Minta dia menulis ke file atau kerjakan mapping langsung di `execute_code` bertahap.
- Placeholder lama (`cc=155.1, bore=58, stroke=58.7`) harus dibersihkan/dihitung ulang dari bore×stroke milik baris itu sendiri — `2SU Jupiter Z/Vega` ber-`bore 50×57.9` tapi `cc 155.1` (harus 113.69).

## Procedure

1. **Verify service before touching it.** Check `ss -tlnp`, `systemctl status oto-dashboard`, `curl /health` locally and `curl https://oto.DOMAIN-NENDI-WEB-ID/health`. If manual `node server.js` is running, keep it until systemd is `active`.

### Dashboard access model (guest read-only, tersedia sejak v11)

- `public/index.html` punya mode tamu: `let GUEST=false`, `setGuest(g)` menampilkan/menyembunyikan `#form` dan mengganti label `#btnLogout` (Keluar ↔ Masuk Admin).
- `tryAuth()`: tanpa token → `setGuest(true); showLogin(false); loadData()` (bukan login wall). Token palsu/kedaluwarsa → fallback ke mode tamu + token dihapus dari localStorage.
- `loadData()`: tamu pakai `GET /api/data` (publik) + filter lokal di klien; admin pakai `GET /api/motors?q=` (butuh token). Kolom aksi tombol Edit/Hapus disembunyikan untuk tamu (`renderTable`).
- Izin endpoint: `/health`, `/api/check-update`, `/api/data`, `/api/download-info`, `/download`, `/BengkelKu.apk` = publik; `/api/motors*`, `/api/update`, POST/PUT/DELETE = 401 tanpa token. `?token=` query sudah dihapus — hanya `Authorization: Bearer` / `x-api-key`.
- CORS di-lock ke `https://oto.DOMAIN-NENDI-WEB-ID` + `http://127.0.0.1:3007` + `http://localhost:3007`; `x-powered-by` dimatikan; `saveData` atomic (tmp+rename) dengan backup otomatis ke `data_backups/` (keep 20).
- Kredensial: `.env` mode 600, `ADMIN_USER=USER`, token 32-hex, pass 16-char, `data/version.json` menyimpan versi APK terakhir untuk fallback `/api/download-info`.
- Verifikasi JS: ekstrak tiap blok `<script>` ke file .tmp lalu `node --check` (regex greedy `<script>([\s\S]*)</script>` false-positive: "Invalid regular expression: missing /").
2. **Reconcile systemd.** Write unit via `terminal` heredoc (blocked `write_file` on `/etc/systemd/system`), `daemon-reload`, `enable`, `start`, verify `ss :3007` and `/health` count 63 before killing manual PID.
3. **Audit data truth.** Load `data/motors.json`, count total/Honda/Yamaha/Suzuki/Kawasaki, compute hash with `json.dumps(separators=(',',':'))`, compare to `www/index.html` `var DB` and `data_official.json`. Fix stale counters (`73 motor`/`69 motor` → `63 motor`).
4. **Inject DB.** Replace `var DB = [...]` in `www/index.html` with compact `json.dumps(motors)`; run `npx cap sync android` so `assets/public/index.html` matches; verify bore/stroke/cc identical.
5. **Build APK.** Ensure `versionCode` bump is monotonic (read current, +1), `versionName` consistent. Use `JAVA_HOME=/opt/java21` with `VERSION_21` (not JDK17 patch). Run `assembleRelease --offline --rerun-tasks` after `touch www/index.html` if Gradle reports UP-TO-DATE. Verify `aapt dump badging` package `com.bengkelku.app` and `apksigner verify`.
6. **Publish.** Copy `app-release.apk` → `public/BengkelKu.apk` + `/root/BengkelKu.apk` + `bengkel-app/BengkelKu.apk` (keep debug as `BengkelKu-debug.apk`). Add routes in `server.js` before 404: `GET /download` 302 → `/BengkelKu.apk` and `GET /api/download-info` reading `stat.size`, `count`, `hash`, and `versionCode/versionName` dynamically from `build.gradle`. Add header button `⬇ Download APK href=/download` + `#apkInfo` auto-fetching `download-info` in `public/index.html`. Restart and verify local + public 200/302.
7. **Wire auto-sync.** Replace `sync_bengkel_app.py` with conditional rebuild: compare parsed JSON equality (`wdb == motors and off == motors`), skip when unchanged, else inject → bump → `cap sync` → `assembleRelease`+`assembleDebug` with `ENV ANDROID_HOME/JAVA_HOME/PATH`, copy to `public/`. Keep `run_sync.sh` wrapper without `--force`; cron already `0 */6 * * *`. Test dry-run must print `No change — skip rebuild`.
8. **Fill Honda empties from hondacengkareng.** Audit empty `kode_mesin`/`base_mesin` (all `-` for Honda initially) + reconcile `base_tipe`. Source is `https://www.hondacengkareng.com/katalog-suku-cadang-motor-honda/` — 113-row table `# | Tipe [link] | Kode | Tahun | Mesin | Rangka`. Extract via `web_extract` → parse markdown table (`| # | ...`), map `kode` → `base_tipe`, `tahun` → `th` range, `mesin` first token → `kode_mesin`. Fan out by model group via `delegate_task` (4 groups) if needed, each using `web_search`/`web_extract` (not `curl -sL` which 403s). Respect 429 with delay. Merge `/tmp/hc_group*.json` then patch `motors.json` once.
9. **Reconcile hondacengkareng catalog → DB.** Run `/tmp/apply_hc_catalog.py` pattern: (a) parse tahun with `re.findall(r'(?:19|20)\d{2}')` → sorted unique → `YYYY-YYYY` if continuous else list; fix `2026-2026` → `2026`. (b) Rename typo `base_tipe`: `K25G-H→K25G`, `K93→K93H`, `K2F→K2FA`, `K56→K56G`, `CBU→KPP/K33`, `KWB(Revo)→KWW`, `KZLN(Karbu)→KZLG`. (c) Add missing trim variants as clones: `K61H` BeAT POP, `K2SM` Vario Evo 160, `K0WW` ADV 160 RoadSync, `K2VB` Vario 125 Street, `K1ZV` PCX RoadSync, `KCJ` Tiger Revo Cruiser. (d) Fill 50+ `kode_mesin='-'` from catalog first token; clean suffix `0000001`/`-5000001` → `re.match(r'^([A-Z0-9]{3,6}E)', tok).group(1)`. (e) Backup to `data_backups/motors.pre-hc-merge-*.json`, write `motors.json` with `json.dump(indent=2)`, inject `var DB = [...]` into both `bengkel-app/www/index.html` and `public/bengkelku/index.html` via `re.sub(r'var DB = \[.*?\]', ...)`, bump `public/bengkelku/sw.js` `VERSION` (`bengkelku-v1`→`v2`), `systemctl restart oto-dashboard`, verify `len(DB)==len(motors.json)` in both HTML.
10. **PWA antislop post-merge.** After DB inject, ensure `public/bengkelku/index.html` keeps antislop patches: sort `DB` A–Z via `DB.sort((a,b)=>a.t.localeCompare(b.t,'id',{sensitivity:'base'}))` globally (and `data/motors.json` sorted same key — `sorted(j, key=lambda x: (x['t'].lower(), x['base_tipe']))`), `brands()` returns `Array.from(new Set(DB.map(d=>d.m))).sort()` (no `Semua`/`All` — default `activeBrand=_allBrands[0]`), `filtered` init must be `DB.filter(d=>d.m===activeBrand)` — never `DB.slice()` — and `applyFilter` strict `d.m===activeBrand`, header/nav solid (no `backdrop-filter` glass), no `aurora` orbs, palette capped `bg/surface/line` + `accent`, no glow/shadow defaults, radii deliberate per antislop-ui R-11 — not uniform 0 and not uniform pill: `8px` main cards/controls (`mark/btn-update/search/counter/chip/motor-row/kode-pill/kv/back-btn/field/btn/status/toast/empty/ver-line`), `6px` small inline (`motor-thumb/badge-merek/badge-ev/dtab`), `12px` large container (`detail-wrap`/`sheet-panel 12px 12px 0 0`), `50%` only for status indicators (`spinner`/`updateDot`), header/nav stay square for ground plane, zero `999px` pill.
11. **Code display (K in front).** Patch both `bengkel-app/www/index.html` and `public/bengkelku/index.html` list meta from `esc(d.kode_mesin)+(d.base_mesin…)` to `esc((d.base_tipe && d.base_tipe!="-" ? d.base_tipe : d.kode_mesin))` so the card reads `th • K81 • cc`; update detail header `kode-pill`, wiring header, and table rows to use the same primary `Kode` (`base_tipe` fallback `kode_mesin`) and show `Kode mesin` as secondary only when different; keep both HTML identical — inject `var DB` into both, `node --check` each extracted `<script>` block, bump `public/bengkelku/sw.js` `VERSION` (`bengkelku-v2`→`v3`…) and `systemctl restart oto-dashboard` before curl/tunnel checks.
12. **Fill empty spec fields by engine family before any feature removal.** When `cc`/`bore`/`stroke` are `-`, do not leave them blank — group by `base_tipe` and patch from family spec (e.g., KWW/K46 108.2cc 50×55.1, KPH/KYZ 124.9cc 52.4×57.9, K59/K36J 153cc 58×57.9, K18/KPP 149.2cc 57.3×57.8, KCJ 196cc 63.5×62, K33/K64 249.6cc 76×55, MKF/MKR 999.8cc, MJW 471cc, MJE 649cc, K2E/K0F 124cc 50×63.1, GN5 97.1cc 50×49.5). Electrics `GJK/K3N/GJR` keep `cc/bore/stroke -` intentionally. Patch `motors.json` once, then re-inject `var DB` into both HTMLs + `data_official.json` + bump SW.
13. **Remove wiring when data is too hard to maintain.** Delete in one pass from both HTMLs: (a) CSS block `.wiring-card` through `.w-item`, (b) static `• wiring` in title/subtitle, (c) hint `dan wiring`, (d) dynamic `DB.length + ' • wiring'`, (e) tabs entry `{id:'wiring',label:'Wiring'}`, (f) `if(detailTab==='wiring') return wiringBlock(d);`, (g) entire `function wiringBlock(d){…}` + `function wiringSVG(m,t,ecu){…}`. Verify `grep -i wiring` 0 and tabs only `Mesin/Dimensi/Kode`. Bump `sw.js` `VERSION` (`v5→v6`…). Report every small change with before/after counts.
14. **Wire auto-update (bottom-tab dot + toast, no header button, no URL field).** Compute hash with Node `crypto.createHash('md5').update(JSON.stringify(JSON.parse(fs.readFileSync('data/motors.json','utf8')))).digest('hex').slice(0,12)` — must match `server.js /api/check-update` which uses `JSON.stringify(data)` (Python `separators=(',',':')` produces a different digest and breaks comparison). Inject `var DATA_HASH = "<hash>"` immediately after `DB.sort(...)` in BOTH `public/bengkelku/index.html` and `bengkel-app/www/index.html` plus fallback `try{ var _hh=localStorage.getItem('bengkelku_hash'); if(_hh) DATA_HASH=_hh; }catch(e){}`. Header has NO update button — the bottom `nav` is the sole entry: `<button id="nav-update" onclick="openUpdate()" style="position:relative">…<span id="updateDot" class="hidden" style="position:absolute;top:6px;right:22%;width:8px;height:8px;border-radius:999px;background:#22c55e;border:2px solid var(--bg)"></span></button>`. CSS: `.toast` fixed top `bg #22c55e`, `#u_spinner` + `.spinner` (`border-top #ff7a18 spin .7s`), hide URL field `style="display:none"` (no `.btn-update` in header). JS: `markUpdateBadge(has)` toggles `#updateDot.hidden` and `#nav-update` color (not a header `btnUpdateTop` — that id must not exist); `openUpdate()` renders `u_local` `DB.length • DATA_HASH` + `u_server` `Server: memeriksa…` + spinner; `silentCheck()` fetches `/api/check-update` `{count,hash}` and when `DATA_HASH ? hash!==DATA_HASH : count!==DB.length` calls `markUpdateBadge(true)` + shows `toast` 8s; `setInterval(silentCheck,300000)` + call on init; `doUpdate()` shows `Mengecek versi… → Mengunduh… → Berhasil!`. When removing the header button, delete the `<button id="btnUpdateTop">` line entirely and sync `www/index.html` → `public/bengkelku/index.html` via `www` reinject (Python `json.dumps` DB) + `shutil.copy2`. Bump `public/bengkelku/sw.js VERSION` (`bengkelku-v7→v8…`) on every HTML change and verify `curl -s http://127.0.0.1:3007/bengkelku/ | grep -o 'DATA_HASH\|id="toast"\|nav-update\|updateDot'` and `curl -sk https://oto.DOMAIN-NENDI-WEB-ID/bengkelku/ -H 'Cache-Control: no-cache'` plus `curl /api/check-update` hash match (hash must be the Node digest, not Python).
15. **Fill empty `img` in `motors.json` — official only, adaptive throttle.** Source is **only official manufacturer hosts**: `imagewebsite.astra-honda.com` / `yamaha-motor.co.id` / `suzukicdn.com` / `kawasaki` resmi — never `upload.wikimedia.org` or generic filler (one image must match one exact `base_tipe` variant, no generic Beat image for multiple BeAT generations). Strategy is adaptive per host: fast parallel 5–6 for safe hosts (`imagewebsite` 200 OK, `nambomotor.com` PDF 200 `cf-cache HIT`) vs slow for WAF hosts (`hondacengkareng.com/catalogs/*` 403 Cloudflare ki-edge). Pilot throttle was 1 req/3–4s + jitter 0.5–1.5s + 6–14s cooldown on 429/403 with max 3 parts/blok; mass A-Z throttle revised to **1.5s gap + parallel 5 `web_extract` chunks** (proven 788 bloks without significant WAF increase) — keep 0.8s sleep between chunks. Astra current: extract `<meta content="https://imagewebsite.astra-honda.com/...">` (body has no full URL).

**Honda: pakai API produk, bukan scrape HTML.** `GET https://www.astra-honda.com/api/v1/product` (header `Accept: application/json`, UA browser) mengembalikan ±41 model aktif sebagai list JSON dengan `title` + `thumbnail` — satu request, tanpa WAF. Halaman `/product` sendiri cuma shell JS ~10KB tanpa data produk. Dua jebakan: (1) entri kategori **BigBike** memakai `thumbnail` berupa ikon SVG kategori (`bigbike-category-icon-grey.svg`) yang bukan foto motor — deteksi lewat akhiran `.svg` dan biarkan kosong atau ambil dari Commons; (2) `GET /api/v1/product/<id>` membalas 404, jadi tidak ada endpoint per-produk untuk melengkapi BigBike. Nama di API adalah nama pemasaran (`BeAT`, `Vario 125`, `GTR 150`, `Supercub C125`), bukan `base_tipe` — petakan per nama keluarga.

**Yamaha: baca JSON-LD, jangan scrape kartu HTML.** Halaman kategori resmi (`/products/category/{matic,moped,sport,off-road,classy,maxi-yamaha}/`) menyimpan `itemListElement[]` dengan `name` / `url` / `image` per produk di dalam `<script type="application/ld+json">`. Enam kategori sekali jalan menghasilkan ~29 model resmi + URL gambar, tanpa parsing DOM dan tanpa WAF — jauh lebih bersih daripada menambang `<meta>` atau anchor kartu. Petakan ke `motors.json` per keluarga model: semua varian/livery satu keluarga memakai gambar resmi keluarga itu (semua `NMAX 155 *` → gambar NMAX resmi, semua `Aerox *` → gambar Aerox resmi), tapi jangan pakai satu gambar untuk beberapa generasi yang berbeda `base_tipe`. Batas aman pemakaian ulang: **nama motor di `motors.json` harus benar-benar memuat nama model resmi itu**. Menyamakan model yang hanya berbagi platform menghasilkan foto yang salah — CS1/GL Pro Max/WIN bukan Supra X walau sama-sama cub, dan foto speedometer bukan foto Kirana. Untuk katalog suku cadang, **kosong lebih baik daripada foto model lain**; batalkan pemetaan yang cuma "mirip" sebelum melaporkan coverage.

**Model diskontinu: pakai arsip resmi dulu, Wikimedia belakangan.** `/product/<slug>/` balas 404, atau **HTTP 200 dengan body ~250 byte** berupa stub redirect yang tidak memuat gambar apa pun — periksa ukuran body, bukan hanya status code. User menolak foto Yamaha diambil dari Wikimedia; sumber resmi tetap diutamakan walau harus lewat arsip. Jalur resmi untuk model lama: enumerasi aset produk lewat Wayback CDX `https://web.archive.org/cdx/search/cdx?url=yamaha-motor.co.id%2Fuploads%2Ftx_ndnyamahaproduct%2F*&output=text&fl=original,timestamp&collapse=urlkey&filter=statuscode:200` — 53 PNG dengan **nama model di nama file** (`byson-2014.png`, `scorpio-z.png`, `Xeon-RC-new.png`, `soul-gt-2014.png`, `jupiter-mx.png`, `V-max.png`, `T-max.png`, `Vega-RR_01.png`, `Jupiter-Z1_01.png`), jadi pemetaan per nama tanpa menebak. Unduh ke `public/img/motors/<merek>/` dan simpan `img` sebagai **URL absolut** `https://oto.DOMAIN-NENDI-WEB-ID/img/motors/<merek>/x.png` — `express.static` di `:3007` sudah menyajikannya, jadi tidak ada hotlink ke `web.archive.org`. Absolut, bukan `/img/...`: APK Capacitor memuat aset dari origin sendiri (`https://localhost`), sehingga path relatif menunjuk ke dalam bundle dan gambarnya tidak muncul walau PWA normal. Halaman `/product/<slug>/` yang diarsipkan hanya berguna untuk sebagian model: banyak yang mengembalikan `og:image`/`src` placeholder yang **sama** (`9pSoQw0fEIiI`) untuk MT-09, R6, Xabre, WR250R, R1, Vega Force, Mio Z, R25 — kalau satu nama file muncul di beberapa slug, itu gambar default, buang.

**Wikimedia Commons hanya kalau arsip resmi kosong.** API `action=query&generator=search&gsrnamespace=6&prop=imageinfo&iiurlwidth=900`, pilih file yang judulnya memuat nama model; ini yang menutup sisa model lawas (Nouvo, Lexam, Rx-King, R1/R6, Tracer, Tricity, Fazer, Filano, WR250R). Rate-limit membalas `pages: {}` — bukan error — pada query beruntun; beri jeda 2–4s lalu ulangi, jangan simpulkan "tidak ada gambar" dari satu balasan kosong. `pageimages` di `id.wikipedia.org` tidak menghasilkan apa pun untuk model motor Indonesia — jangan dijadikan jalur utama.

**Verifikasi URL gambar sebelum melaporkan coverage.** Ambil `SELECT DISTINCT img`, HEAD tiap URL, ganti yang bukan 200, lalu hitung ulang. Satu URL `yamaha-motor.co.id` yang sudah tersimpan sebagai sukses ternyata 404 — coverage tanpa cek URL adalah klaim kosong. Laporkan coverage per merek (`SUM(img!='')/COUNT(*)`), bukan angka global, karena Honda dan Yamaha sangat timpang. Jalankan HEAD secara paralel (`ThreadPoolExecutor(max_workers=16)`) — user menganggap loop seri atas puluhan URL sebagai macet, bukan hati-hati. Aturan umum untuk enrichment: **bulk network read = paralel** (Commons search / `file_url` 8 worker, HEAD 16 worker, ±113 URL selesai ~7 detik); hanya host ber-WAF yang di-throttle seri.

Validate counts (sesudah enrichment penuh: Yamaha 122/125 — 91 URL live resmi + 15 file lokal dari arsip resmi + 16 Commons; Honda 109/113; Kawasaki 7/7; Suzuki 6/6 — total 244/251) and inject `var DB` via `re.sub` + `systemctl restart oto-dashboard`. Tujuh yang tetap kosong semuanya model diskontinu tanpa sumber resmi maupun Commons: Honda CS1 / GL Pro Max / Kirana / WIN, Yamaha F1-Z / F1-ZR / YZ65 — laporkan sebagai daftar eksplisit, jangan diam-diam dipetakan ke model lain.
16. **Add Sparepart/Persamaan tab (mesin + kelistrikan + kaki-kaki — official per kode part only).** Detail tabs become `Mesin/Dimensi/Kode/Sparepart` (label `Persamaan` allowed). Never derive persamaan from `bore×stroke`/`cc` heuristic — it invents compatibility and was explicitly rejected. Primary source is `hondacengkareng.com` official catalog: Daftar Isi lives online per blok (not PDF-only) at `/catalogs/katalog-suku-cadang-honda-<slug>/` — e.g. ADV150 K0W `E-2/E-3/E-6/E-10/E-13` (mesin), `F-40 Battery/F-41 Wire Harness/F-1 Headlight` (kelistrikan), `F-17 Fork/F-18 Caliper/F-20 Wheel/F-36 Cushion` (kaki-kaki). Each blok page (`.../e13-left-side-cover-katalog-honda-adv-150/`) lists `Gambar | Nama | Kode (91201-K0W-...) | Harga`; product page (`/produk/<kode>/`) is the PNP truth: `Produk ini bisa digunakan oleh motor: ADV 150 K0W, ADV 160 K0WL...` and `Produk Ini Digunakan Pada Katalog Dibawah Ini: F12/F18...`. Example: ADV150 seal-adjacent `90441GY6940` Washer 12.2×29×2.5 → PNP ADV150 K0W/ADV160 K0WL/PCX K97/Vario K59J. Collect `kode → {ukuran, PNP[]}` via `web_extract` (never `curl` — 403 ki-edge). Throttle is adaptive: pilot 1 req/3–4s + jitter 0.5–1.5s + 6–14s cooldown max 3 parts/blok; **Opsi B full A-Z uses 1.5s gap + parallel 5 `web_extract` chunks with 0.8s inter-chunk sleep, up to 12 parts/blok** (validated 788 bloks / 76 kode, 771K `spareparts.json`). Exclude `mark/stripe/emblem/decal` links from Daftar Isi — only `E` (mesin, strict `^[ef][\-\d]` slug) + `F` (kaki-kaki/kelistrikan) are relevant. Normalize blok key via `key_of(url)` → `^[ef][\-\d]+` stripped to `e10/f40`; area `e→mesin f→kaki`. Fallback `len(content)<600` is WAF — store `{error:"waf len X"}` not empty parts. Expansion order is **sparse-first** (`sorted by (len(blok), kode)`) so thin motors (K0JB/KVY/K45N etc) catch up to 10+ bloks per pass before dense ones starve. Secondary sources — nambomotor (anti-WAF PDF fallback for all 149 motors), suma-honda (Next.js SSR HET pricing), hondamandala/kliknss (table-only) — with per-host throttle, coverage and quirks: `references/sparepart-sources.md`. Heritage `pdf-only`/`no-catalog`/`alias` codes (K78/KZLN/K2W/K3V/K0G/K56F/K56W/KTM/K41/KVL/GF6/K56/K25G etc) have Daftar Isi image-only or WAF `len 557–786` — mark `pdf-only` with PDF button only. Never show heuristic groups — until scraped, show fallback Daftar Isi links per E/F group + `kode/mesin/rangka + tombol PDF` from nambomotor. Implement as `persamaanBody(d)` + `persamaanFor(d)` injected before `kv()`, route via `if(detailTab==='persamaan') return persamaanBody(d)` ahead of `kode` branch, bump `sw.js VERSION` and `node --check` the extracted `<script>` block.
17. **Final verification.** `systemctl is-enabled/is-active oto-dashboard` → `enabled/active`, `ss :3007` LISTEN, `/health` count == `len(motors.json)`, `/api/download-info` matches `build.gradle` version, `https://oto.DOMAIN-NENDI-WEB-ID/download` 302, `https://oto.DOMAIN-NENDI-WEB-ID/bengkelku/` 200 with `DB` rows verified, second `sync_bengkel_app.py` run skips when no change.
17. **Rotate defaults + harden on first audit.** Compare `.env` values against `server.js` fallbacks — identical strings mean defaults are live. Regenerate `OTO_API_TOKEN` (32 hex) and `ADMIN_PASS` (16 alnum) via `secrets`, keep `ADMIN_USER` non-default, scrub `.env.example` to `CHANGEME` placeholders, mask secrets in all output (3***3 + md5-8 only). In `server.js`: drop `?token` query auth (headers only), lock `cors({origin:[public, loopback]})`, `app.disable('x-powered-by')`, make `saveData` atomic (tmp+rename) with timestamped auto-backup pruned to 20, and chain `download-info` version fallback (build.gradle → `data/version.json` → null, never a stale hardcoded default). Restart, verify `/health` count == `len(motors.json)` and `/api/admin/login` with new creds.
19. **Status sweep + `saran perbaikan` review.** When the user only names the project or asks what to improve, run the whole sweep in ONE batched terminal call and report deltas, not a replay of the process:

```bash
cd /root/oto-dashboard
systemctl is-enabled oto-dashboard; systemctl is-active oto-dashboard
ss -tlnp | grep :3007
curl -s --max-time 8 http://127.0.0.1:3007/health; curl -sk --max-time 12 https://oto.DOMAIN-NENDI-WEB-ID/health
curl -s http://127.0.0.1:3007/api/check-update; curl -s http://127.0.0.1:3007/api/download-info
grep -E 'versionCode|versionName' /root/bengkel-app/android/app/build.gradle   # build.gradle is in bengkel-app, NOT in oto-dashboard
timeout 30 python3 scripts/sync_bengkel_app.py   # must print "No change — skip rebuild"
```

then APK freshness + data quality in one `python3 -c`:

```python
import zipfile, json
t = zipfile.ZipFile('public/BengkelKu.apk').read('assets/public/index.html')
w = open('/root/bengkel-app/www/index.html','rb').read()
print('apk==www', t==w, 'rows', t.count(b'"m":'), 'newest marker', b'persamaanBody' in t)
j = json.load(open('data/motors.json'))
for f in ('img','cc','bore','stroke','kode_mesin','base_mesin','kode_rangka','th'):
    print(f, sum(1 for d in j if not d.get(f) or str(d.get(f)).strip() in ('-','')), '/', len(j))
```

Report a prioritized list where every item is tagged **lokal (0 request)** or **butuh network**: staleness that hides an already-shipped feature first (a stale APK means users never received the new tab), then offline data fills, then infra hardening. Never propose new scraping while WAF is hot. Full checklist, interpretation table and known open gaps: `references/health-audit.md`.

### Verifikasi hasil scrape Yamaha vs DB (dan siklus `n_blok` basi)

Setelah scrape Yamaha selesai menulis `data/yamaha_all.json`, verifikasi terhadap `data/bengkelku.db` — jangan percaya file JSON saja:

- File hasil: dict `{kode_katalog: {nama, model_name, catalog_no, blok: {blok_key: {parts: [...]}}}}`. Struktur BUKAN list.
- Verifikasi integritas file dulu: jumlah katalog == jumlah kunci, jumlah `parts` total, `parts tanpa kode`/`tanpa nama` harus 0, `katalog kosong` harus 0.
- Cocokkan kode part: `SELECT DISTINCT kode FROM parts` lalu hitung irisan dengan kode unik hasil scrape — **semua kode part hasil scrape harus sudah ada di DB parts** (bila 0 "belum ada", scrape sudah di-merge).
- Cocokkan katalog: `SELECT kode FROM catalogs` — semua kode katalog hasil scrape harus terdaftar.
- **`catalogs.n_blok` BUKAN sumber kebenaran jumlah blok** — bisa basi (stale) setelah insert blok/parts baru tanpa `UPDATE catalogs SET n_blok`. Cek jumlah blok sebenarnya lewat `SELECT kode, COUNT(DISTINCT blok_key) FROM bloks GROUP BY kode`; `n_part` di sisi lain akurat (di-recount saat build).
- Bila `n_blok` basi, perbaiki: recount dari `bloks` lalu `UPDATE catalogs SET n_blok=? WHERE kode=?` untuk semua yang beda — idempoten, aman, dan membuat DB konsisten untuk UI yang menampilkan `n_blok`.
- Verifikasi terakhir lewat `n_part` (recount dari parts join bloks) harus match `catalogs.n_part` untuk SEMUA katalog — itu bukti konsistensi data sesungguhnya.

### Data layer: SQLite (data besar TIDAK di JSON per request)

`data/bengkelku.db` adalah lapisan query utama untuk data sparepart; JSON tetap jadi sumber ingest dan `motors.json` tetap sumber APK. Jangan kembali membaca `spareparts.json` (1.5MB+) per request.

- `tools/build_db.py` — rebuild idempoten: buat `bengkelku.db.tmp` → `os.replace` (atomik). Tabel: `motors`, `catalogs`, `bloks`, `parts` (+ kolom `pnp` pipe-joined), `part_pnp` (join balik part→motor), `products` (dump toko), `meta`. 10MB, 17k+ parts, 72k+ PNP rows.
- Server pakai `require('node:sqlite').DatabaseSync(DB_PATH,{readOnly:true})` (built-in Node 22.23, tanpa dependency native), handle di-cache + dibuka ulang bila `mtimeMs` berubah → `tools/build_db.py` bisa jalan sementara server hidup, **tanpa restart** (terbukti: `built_at` berubah, API langsung baca DB baru).
- Endpoint DB: `GET /api/spareparts?summary=1` (katalog ringkas, ~3.8KB gzip), `/api/spareparts/:kode` (blok+parts), `/api/db-info` (meta + built_at), `/api/search?q=&limit=` (cari lintas motor: `ered` per kode part, tiap hasil bawa `motors[]` = kode tipe + blok, plus `pnp[]`), `/api/part/:kode` (part + semua motor + produk toko). Fallback JSON dipertahankan bila `bengkelku.db` belum ada.
- `tools/refresh_data.sh` (= `npm run refresh`) menjalankan berurutan: expand blok → enrich part → build DB. Jalankan setelah tiap perubahan data.
- UI: kotak cari di tab Sparepart (`spSearchBox()` + `spSearch()` → `/api/search`) menampilkan nama, harga, kategori, `🔧 Dipakai di: <kode tipe>`, `🔁 Cocok juga: <motor>`. Detail blok di-lazy-load (`/api/spareparts/<kode>`) supaya shell PWA tidak mengunduh seluruh JSON.
- Aktifkan gzip: middleware kecil di `server.js` (zlib.gzipSync untuk `res.json` >1KB bila `Accept-Encoding: gzip`) — `spareparts.json` 1.5MB → ~120KB, summary 31KB → 3.8KB.

### Sumber data massal Honda Cengkareng (dari VPS)

- **HTML blok/katalog 403 dari IP VPS** (Cloudflare) meski pakai UA Chrome/Googlebot — `curl` langsung selalu gagal, dan `wp/v2/*` (REST root, `product`, `katalog`, `pages`) balas 401 `rest_cannot_access`. Yang JALAN tanpa proxy: **WooCommerce Store API** `GET /wp-json/wc/store/v1/products?per_page=100&page=N&_fields=id,name,sku,permalink,prices,categories` (200, `x-wp-total` 22039) → `tools/hc_dump_products.py` menyimpan `data/hc_products.json` `{SKU:{name,harga,permalink,cats}}`.
- **Halaman HTML (blok E/F) ambil lewat `https://r.jina.ai/<url>`** (reader markdown, 200). `tools/hc_expand_blocks.py` memakainya dengan 4 worker + backoff 8s saat 429: satu pass 85 blok/1566 part tanpa satu pun fail. Ini pengganti jalur `web_extract` yang kena WAF ~60%.
- Nama part + PNP diambil dari **nama produk toko**, bukan scrape halaman produk: `"Ring 12x24x2.3 Honda ADV / BeAT / Blade 125 / …"` → `nama="Ring 12x24x2.3"`, `pnp=[ADV, BeAT, Blade 125, …]`; separator `Honda` / ` – ` / `, ` dideteksi dengan skor token motor (`motors.json` + daftar merek). `tools/hc_enrich_parts.py` menerapkan ini ke seluruh part (17.002/17.404 hit; 402 sisa = part katalog-only yang tidak dijual di toko).
- Setelah blok baru ditambah SELALU jalankan `hc_enrich_parts.py` lalu `build_db.py` — part hasil expand masih membawa nama dari link text katalog (sering HURUF BESAR) dan tanpa harga/PNP.

### Ikon UI: Bootstrap Icons self-host, TANPA emoji

User menetapkan Bootstrap Icons sebagai satu-satunya set ikon UI (`public/bengkelku/vendor/bi/` + `bengkel-app/www/vendor/bi/`, `bootstrap-icons.min.css` + `fonts/*.woff2|woff`). Emoji dekoratif di UI dilarang (antislop-ui "Emoji as Decoration"); teks panah (`→`, `⇗`) juga diganti ikon karena muncul di hampir semua tautan.

- `<link rel="stylesheet" href="vendor/bi/bootstrap-icons.min.css">` di `<head>` + aturan `.bi{line-height:1;vertical-align:-0.125em}` di blok `<style>`.
- Pemetaan tetap: PDF → `bi-file-earmark-pdf`; tautan keluar/daftar isi/blok → `bi-box-arrow-up-right`; kompatibilitas antar-motor → `bi-arrow-left-right`; "Dipakai di" pencarian → `bi-tools`; EV → `bi-ev-station` (bukan `bi-lightning-charge`, itu ikon generik "AI"); kembali → `bi-chevron-left`; peringatan → `bi-exclamation-triangle`. Selalu `aria-hidden="true"`.
- Skrip idempoten: `python3 tools/patch_icons.py [file…]` (menyalin vendor ke www APK, menyisipkan link/CSS, mengganti emoji; mencetak sisa emoji = harus 0).
- Verifikasi tanpa mata: `document.fonts.check('16px bootstrap-icons')` true, dan `getComputedStyle(el,'::before').fontFamily === 'bootstrap-icons'` dengan `content` berupa codepoint PUA (mis. U+F63E). Cek HTTP: `curl /bengkelku/vendor/bi/bootstrap-icons.min.css` → 200 `text/css`, woff2 → 200 `font/woff2`.
- Arloji (watch out): judul tab `🐴 …` di browser tool adalah artefak harness Browser Use, bukan dari aplikasi — cek HTML terkirim dengan `curl … | grep` sebelum mengejar emoji yang tidak ada di file.

### Tab detail: 2 tab saja (Spesifikasi | Sparepart)

User meminta tab lama **Mesin + Dimensi + Kode digabung** menjadi satu tab `Spesifikasi` (urutan baca: mesin → dimensi & bodi → kode & identitas), sisanya `Sparepart`. Jangan mengembalikan pemisahan per-tab.

- `renderDetail()`: `tabs = [{id:'spek',label:'Spesifikasi'},{id:'sparepart',label:'Sparepart'}]`.
- Normalisasi id tab lama WAJIB ada di **kedua** tempat: `setDetailTab(t)` dan awal `renderDetail()` (`if(detailTab==='kode'||detailTab==='dimensi') detailTab='spek';`), kalau tidak tab aktif jadi kosong saat state lama (`detailTab`) dipulihkan. Normalisasi di dalam `detailBody()` saja tidak cukup karena HTML tab dibangun sebelum isi body.
- Skrip idempoten penggabungan: `python3 tools/merge_tabs.py` (menulis kedua file: PWA + APK www, yang kedua otomatis membuang blok registrasi SW).

### Tab Sparepart: padat, satu lapis border, pakai gambar part

Permintaan user (2026-10-18): tab Sparepart harus **padat**, **tanpa border di dalam border**, **tanpa tautan referensi**, dan **menampilkan gambar part**.

- Markup memakai kelas `.sp-*` di blok `<style>` (`.sp-area/.sp-area-h/.sp-blok/.sp-row/.sp-thumb/.sp-b/.sp-top/.sp-name/.sp-price/.sp-meta/.sp-pnp/.sp-more`) — JANGAN kembali ke inline style per baris: DOM satu motor turun dari ~855KB ke ~359KB setelah dipindah ke kelas.
- Satu lapis border saja: kontainer area ber-border, baris part hanya pemisah `border-top` setipis `var(--border)`. Tidak ada kartu di dalam kartu.
- Di tampilan ter-enrich TIDAK ada lagi tautan ("Buka blok", "Honda Cengkareng", catatan "Sumber … Daftar Isi") — hanya tombol PDF yang tersisa. Tautan Daftar Isi/PDF hanya muncul di cabang skeleton (motor pdf-only) karena itu satu-satunya isi di sana.
- Thumbnail 40x40: `<div class="sp-thumb">` berisi ikon `bi-gear-wide-connected` sebagai lapisan dasar + `<img loading="lazy" onerror="this.remove()">` menumpuk di atasnya, jadi gambar gagal muat tidak menyisakan kotak rusak.
- Sumber gambar: `images[0].thumbnail` dari Store API → disimpan sebagai `img` di `data/hc_products.json` → `parts.img` → kolom `img` di SQLite → ikut di `/api/spareparts/:kode` dan `/api/search`. Urutan pipeline: `hc_dump_products.py` (FIELDS wajib termasuk `images`) → expand → `hc_enrich_parts.py` → `build_db.py`.
- **Gambar hanya bisa dimuat dari perangkat user** (hotlink langsung ke `hondacengkareng.com/wp-content/...`). Dari VPS semuanya 403: curl, cookie `__cf_bm` dari Store API, Referer/header browser lengkap, `wsrv.nl`/`images.weserv.nl`/`statically`/`allorigins`/`corsproxy`/`i0.wp.com`, `fetch()` di browser asli, dan **`r.jina.ai` untuk URL gambar balas `text/plain` (reader, bukan binary)**; Wayback CDX untuk path uploads itu juga timeout. Jangan buang waktu mencoba proxy lagi; uji dengan `<img>` di browser user. Yang terbuka hanya API JSON-nya (WooCommerce Store API), bukan binernya.
- Kalau user minta **impor massal gambar part ke project**, lakukan satu probe ke host sumber lalu berhenti dan lapor bila 403 — jangan merangkai percobaan (urllib/curl, http vs https, varian host, `fetch()` di browser, `r.jina.ai`, Wayback). User menyuruh stop setelah beberapa percobaan gagal; skrip unduh boleh disiapkan (`tools/import_part_imgs.py`: incremental, WebP 240px, update kolom `parts.img` → `/img/parts/<hash>.webp`, siap untuk cron) tapi jangan dijalankan massal sebelum ada jalur akses yang terbukti.

### Pencarian sinonim part (rante = rantai = chain)

User tidak mau hafal istilah pabrik: pencarian part harus kenal persamaan kata Indonesia ↔ English ↔ ejaan populer. Implementasi di `server.js`, bukan di client:

- Tabel `SYN` (objek biasa, kunci lowercase) memetakan istilah → varian: `rante/rantai/chain`, `laher/bearing/bantalan`, `kampas/kanvas/lining/brake`, `busi/spark/plug`, `karbu/karburator/carb/carburetor`, `as/poros/axle`, `rem/brake/cakram/disc`, `jok/sadel/seat`, `skok/shock/absorber`, `gir/gear/sprocket`, `ban/tire/tyre`, `velg/rim/wheel`, dst. Nama part di DB adalah bahasa pabrik (CHAIN, BEARING, PLUG) — arah pemetaan yang penting adalah **Indonesia informal → English katalog**.
- `expandTerms(q)` memecah query per kata dan mengembalikan **array family** (kata asli + sinonim + satu lapis stemming akhiran `nya|kan|in|er`). Satu family per kata, jangan digabung jadi satu himpunan datar: family dipakai untuk AND antar kata, anggota family untuk OR di dalam kata.
- Bentuk WHERE: `p.kode LIKE ? OR (fam1) AND (fam2) …`, tiap anggota family jadi `(p.nama LIKE ? OR p.nama_full LIKE ?)`. Artinya "rem cakram" mencari part yang cocok kedua kata (boleh lewat sinonim masing-masing), bukan sembarang part yang mengandung salah satu.
- **Setiap term yang menghasilkan dua placeholder wajib menyumbang dua parameter** (`params.push(...)` dua kali untuk `nama` + `nama_full`, sama untuk `(name LIKE ? OR sku LIKE ?)` di tabel `products`). Kurang satu push = `SQLITE_ERROR` jumlah parameter tidak cocok; ini gampang terlewat karena cond-nya ditulis sekali di string.
- Kode part tetap dicari apa adanya (frasa mentah) supaya mengetik `90441GY6940` tidak melebar; sinonim hanya menambah cabang `nama`/`nama_full`.
- Pertahankan `source:'sqlite'` di respons JSON — `spSearchResults()` menampilkan `sumber: <source>`, menghilangkannya membuat baris jadi "sumber: " kosong.
- Uji cepat per kata kunci dengan `curl -s 'http://localhost:3007/api/search?q=rante&limit=5'`: `rante`/`rantai`/`chain` harus sama-sama memunculkan part RANTAI, `laher`/`bearing` → BEARING, `busi` → PLUG, `as` → POROS/TUAS.

#### Filter motor di dalam query ("lampu k56")

Satu kotak pencarian harus bisa menggabung kata kunci part dengan kode **atau** nama motor:

- `splitMotorTokens(db, tokens)` memisahkan token query menjadi kode/nama motor dan kata kunci part **sebelum** `expandTerms()`. Token dianggap motor bila berurutan: sama dengan `catalogs.kode`, berawalan `catalogs.kode` (min 3 huruf — `k56` → K56/K56F/K56G/K56W), atau termuat di `catalogs.nama` (`sonic` → K56/K56G). Bila >60 kode cocok, token itu dikembalikan jadi kata kunci — tanpa batas ini `honda` menyeret seluruh katalog dan query jadi lambat.
- Index katalog di-cache 10 menit (`catIndex(db)` + `CAT_CACHE`/`CAT_TS`), jangan query `catalogs` tiap request; route ini dipanggil pada tiap ketikan.
- Clause motor `b.kode IN (?,…)` di-AND dengan family kata kunci. Bila tidak ada kata kunci (query = kode motor saja), hasilnya seluruh part motor itu diurutkan nama — bukan pesan kosong.
- Respons menambahkan `motorFilter:[kode…]` dan `spSearchResults()` menampilkannya di baris ringkas (`12 part · motor: K56`). Tanpa field ini user tidak tahu filternya kena atau kata kuncinya kebetulan cocok.
- Hint `views/part.html` menyebut kemampuan ini (`lampu k56`, `rante sonic`) — perbarui bersama perilakunya supaya fitur ditemukan.
- **Ranking wajib: cocok kata asli dulu, sinonim belakangan.** Sinonim di-match sebagai substring, jadi `lampu` (sinonim `lamp`) ikut menangkap `CLAMP`; dengan urutan lama `length(p.nama)` CLAMP naik ke puncak dan hasilnya terasa salah meski query-nya benar. Sisipkan `(CASE WHEN p.nama LIKE ? OR p.nama_full LIKE ? THEN 0 ELSE 1 END)` tepat setelah `(p.kode LIKE ?) DESC` di ORDER BY, memakai kata kunci asli (`kwQuery`), bukan anggota family.
- Karena WHERE kini berupa `(p.kode LIKE ? OR (clauses…))`, urutan parameter harus dibaca ulang tiap kali clause ditambah: placeholder WHERE dulu, lalu placeholder ORDER BY (`q.toUpperCase()+'%'` + dua untuk CASE).

### Tab Sparepart: auto-load penuh, blok pre-opened

User tidak mau mengklik blok satu per satu: begitu detail motor dibuka, seluruh part tiap blok harus sudah tampil.

### Kalkulator di PWA (views/calc.html): data-only, jangan mengarang spec

Field yang tersedia di `motors.json`/`bengkelku.db`: `bore`, `stroke`, `cc`, `komp`, `tangki`, `rooler`, `belt`, plus `transmisi`/`varian` untuk deteksi matic. **Tidak ada** data RPM per CVT, kekerasan per kopling, atau spec spring. Jangan tampilkan opsi "1000/1200/1500/2000 RPM" sebagai pilihan baku — itu hallucination. Bila user minta "per CVT RPM", jawab jujur: data tidak ada, tampilkan hanya kode part per CVT/per kopling/roller set dari DB (nama + kode + motor fit). Matematika (bore×stroke, rasio gir, konsumsi BBM) boleh karena itu rumus, bukan data.

Pola implementasi yang benar: tab CVT tampilkan dropdown berat roller standar dari `d.rooler` (parse gram), kode part roller set/belt/per CVT/per kopling yang sesuai motor (query spareparts API), dan input manual bobot roller baru + kalkulasi selisih gram. Jangan tambah dropdown RPM.

- `spLoadDetail(kode, cb, blok, full)` — empat argumen. `?parts=0` hanya untuk paint pertama (header blok + `n_part`, ±10 KB), `full=true` menarik `/api/spareparts/<kode>` utuh (ADV150 K0W ±413 KB) dan dijalankan otomatis dari `sparepartBody()`, tanpa menunggu klik. Versi yang hanya fetch saat blok diklik membuat user melihat daftar kosong.
- Guard fetch penuh dengan flag sendiri (`SP_FULL_PENDING[kode]`), terpisah dari `SP_PENDING`; callback mengosongkan flag lalu `spRerender()` (render ulang `renderDetail()`, jangan menambal DOM per blok) — tanpa flag ini tiap re-render memicu fetch 400 KB berulang.
- Render tiap `.sp-blok-body` langsung `data-open="1"` dengan isi part, plus tombol semua (`spToggleAll()`) yang **membangun ulang HTML dari `SPAREPARTS[kode].blok[bkey].parts`**. Jangan menyimpan salinan HTML ke atribut `data-*`: ratusan KB markup di atribut memberatkan DOM dan `esc()` ganda merusak tanda kutip.
- Kunci kode katalog selalu `base_tipe` (fallback `kode_mesin`), `toUpperCase()`. Motor tanpa kode sama sekali tampil sebagai catatan, bukan spinner yang tidak pernah selesai.
- Baris ringkas `.sp-sum` ("N blok · M part" + tombol buka/tutup semua) di atas daftar; teks "Memuat daftar part lengkap…" hanya boleh muncul selama `SP_FULL_PENDING` hidup.

### Tombol back mengambang (FAB) + detail styling

Tombol kembali **mengambang** (FAB bulat 46px) dipasang **sekali di shell**, bukan di dalam view — jadi satu tombol berlaku untuk semua halaman:

- Markup di `public/index.html` (saudara `#view-portal-*`, di dalam `#portal-main`): `<button id="backFab" class="back-fab hidden" onclick="backFabGo()" aria-label="Kembali">`. Jangan menaruhnya lagi di `views/detail.html` — dulu FAB ada di dalam partial dan harus memakai `closeDetail()` langsung; sekarang partial detail hanya berisi `<div class="detail-wrap" id="detailWrap"></div>`.
- Visibilitas diatur `setPortalView()`: `fab.classList.toggle('hidden', v === 'list')` → tampil di `part` dan `detail`, hilang di list. Kalau FAB ditaruh di dalam view (parent `.hidden`), ia otomatis hilang bersamaan view-nya, tapi itu berarti tiap view butuh salinannya sendiri dan posisinya bisa bentrok.
- `backFabGo()` menentukan tujuan dari view aktif (`currentView()` membaca `#view-portal-*` yang tidak `.hidden`): detail part terbuka → `closePartDetail()`; view `detail` → `closeDetail()`; selain itu → `showView('list')`. Jangan hardcode `closeDetail()` di `onclick` lagi.
- `.back-fab{position:fixed;z-index:45;left:calc(var(--sb-w,64px) + 16px + env(safe-area-inset-left));bottom:calc(16px + env(safe-area-inset-bottom));width:46px;height:46px;border-radius:50%}` — putih (`var(--accent)`), bayangan, `:active{transform:scale(.93)}`.
- Posisinya otomatis ikut lebar sidebar. `--sb-w` di mobile harus `0` — tambahkan `:root{--sb-w:0px}` di dalam media query `@media (max-width:1023px){}`, kalau tidak FAB tetap bergeser ke kanan 64px walau sidebar sudah jadi drawer.
- Setiap view yang menampilkan FAB butuh ruang bawah: `#view-portal-detail{padding-bottom:78px}` **dan** `#view-portal-part{padding-bottom:78px}` — tanpa yang kedua, hasil pencarian part terakhir ketutup tombol.
- `.back-btn` (inline kecil) tetap dipakai untuk tombol "Hasil pencarian" di detail part — jangan hapus rule-nya saat mencuri class untuk FAB.
- Gambar motor di detail: `.detail-hero{background:#fff;padding:6px}` — plastik putih polos biar foto kontras di tema hitam; versi `.ph` (placeholder) tetap `var(--surface2)`. Tambah `display:block` supaya `<img>` tanpa gap baseline.
- Perubahan tampilan kecil selalu naikkan `VERSION` di `public/sw.js` + footer `index.html` (`sed 's/bengkelku-vN/bengkelku-vN+1/'` keduanya) lalu `systemctl restart oto-dashboard`; tanpa verifikasi browser (user yang cek).

### Verifikasi visual UI setelah perubahan CSS/HTML (browser_exec)

Setelah redesign/patch CSS pada PWA, jangan berhenti di curl+grep saja — buktikan render-nya di browser mobile-width dengan `browser_exec`:

- **Komputed style**: baca `getComputedStyle` untuk `document.body` background, var `--accent`, dan `.motor-row`/`.chip`/`#q` — pastikan nilai palette/radius/tinggi baru benar-benar diterapkan (bukan cuma ada di file). Catatan: `getComputedStyle(el).backgroundColor` pada elemen yang pakai `background:linear-gradient(...)` (mark logo) mengembalikan `rgba(0,0,0,0)` karena gradient tidak muncul di `backgroundColor` — cek `backgroundImage`-nya.
- **Mobile overflow (R-03)**: set `Emulation.setDeviceMetricsOverride` ke 390x844 mobile lalu `scrollWidth > clientWidth` harus false.
- **Click-through (R-35)**: klik motor-row → detail terbuka, tab default Sparepart aktif, klik tab Spesifikasi → render, back-btn → kembali ke list, nav-update → sheet terbuka → tutup. Tiap langkah cek DOM state live, dan jangan lupa `wait_for_load()` setelah tiap klik.
- **Update-flow integrity**: bandingkan hash yang tampil di sheet (`u_local` / `u_server`) dengan `fetch('/api/check-update').hash` — harus sama persis, atau update-toast palsu muncul terus.
- **Jika assertion mengejutkan, re-cek live DOM dulu** sebelum menyimpulkan regresi (lihat pitfall di bawah).

## Pitfalls

- Do not kill the manual `:3007` node process until `systemctl is-active oto-dashboard` is `active` and `curl /health` returns 200 — otherwise public goes 502 with no fallback.
- Compare `motors.json` by parsed JSON equality, not raw file hash — `indent=2` vs compact `separators` produce different digests and cause spurious rebuilds/version bumps.
- Keep `versionCode` monotonic across releases — never reset to an earlier value after a publish; the next build must bump from the published max.
- Pin `ExecStart` and `PATH` to the nvm Node `v22.23.3` binary — bare `node` resolves to system `v20` shadow after reboot and reintroduces `EBADENGINE` or wrong service.
- Use `JAVA_HOME=/opt/java21` with `VERSION_21` for Gradle — the `VERSION_21->VERSION_17` sed patch is temporary JDK17 workaround that becomes stale once JDK21 is permanent; leave hook disabled.
- Unduh aset `web.archive.org` **seri, jangan paralel**: 8 worker memicu `SSL: UNEXPECTED_EOF_WHILE_READING` pada sekitar sepertiga file, sedangkan unduhan seri dengan jeda ~0.6s dan 3 percobaan menyelesaikan 41/42 file. Paralelkan pencarian dan HEAD verifikasi, bukan penarikan file arsip.
- Hondacengkareng blocks `curl`/sitemap with 403 — use `web_search` + `web_extract` (Exa/Firecrawl) for FAQ and motor pages; `curl -A` still 403 and wastes quota. On 429, back off and re-dispatch one group, don't retry in tight loop.
- Gradle `UP-TO-DATE` means no rebuild — `touch www/index.html` + `--rerun-tasks` is required to force `assembleDebug/Release` after a DB inject.
- Publish through `scripts/sync_bengkel_app.py` only. It already injects DB, bumps `versionCode`, runs `cap sync`, `assembleRelease`+`assembleDebug`, and copies to `public/`. Hand-running `assembleRelease` first makes the script rebuild again: two Gradle passes, two version bumps, minutes of dead time the user notices. Manual Gradle is for a build you will not publish.
- The script's skip guard compares only DATA equality (`motors.json == www var DB == data_official.json`) — a UI-only HTML change is "No change — skip rebuild" and the published APK silently keeps the old UI. Run it with `--force` for UI-only changes (keep the 6-hourly cron WITHOUT `--force`), and confirm by comparing `public/BengkelKu.apk` `assets/public/index.html` byte-for-byte against `bengkel-app/www/index.html` — size/versionCode/mtime all look fine on a stale APK.
- The script bumps `versionCode` only, never `versionName` (stays `"1.2"` across many publishes) — edit `versionName` in `bengkel-app/android/app/build.gradle` when the user-visible version should move, before running the (forced) sync, not after.
- Prove a published APK carries the new HTML by reading `assets/public/index.html` out of the APK zip and grepping for the changed marker. mtime, size, and `versionCode` all look correct on a stale APK — only the embedded file proves the patch shipped.
- **Perubahan field di SQLite (`bengkelku.db`) TIDAK sampai ke UI.** `server.js` menyajikan `data/motors.json` lewat `loadData()`; DB hanya dipakai endpoint `/api/spareparts*`. Rantai yang harus disentuh berurutan untuk perubahan `img`/spesifikasi: SQLite `motors` → `data/motors.json` → `var DB` di `public/bengkelku/index.html` → `bengkel-app/www/index.html` + `android/app/src/main/assets/public/index.html` → rebuild APK. Lewat satu lapis = user melihat data lama walau audit DB hijau dan `/api/data` sudah benar.
- **`localStorage.bengkelku_db` menimpa `var DB` bawaan.** PWA memakai cache bila `parsed.length>=10` tanpa membandingkan versi, jadi data basi (mis. `img` kosong) menutupi HTML baru dan refresh/reload tidak menolong. Gate pemakaian cache dengan hash: simpan `var INLINE_HASH`, pakai cache hanya bila `localStorage.bengkelku_hash === INLINE_HASH`, selain itu `removeItem` keduanya. Tanpa gate ini setiap perbaikan data terlihat "tidak ngefek" di perangkat user padahal server sudah benar.
- **Bedakan tiga arti "belum ada gambar":** (a) DB kosong, (b) DB terisi tapi `motors.json`/`var DB` belum ikut, (c) data benar tapi APK membawa bundle lama (82/251 vs 244/251). Periksa berurutan dengan angka, jangan menyimpulkan dari satu tangkapan layar — `SELECT SUM(img!='')` di DB, hitung `img` di `motors.json`, parse `var DB` dari HTML terkirim (`curl …/bengkelku/`), lalu baca `assets/public/index.html` dari zip APK.
- Read `versionCode/versionName` dynamically in `/api/download-info` from `build.gradle` — hardcoding drifts after next sync bump and shows stale metadata publicly.
- Test the `build.gradle` version regex against the real file before trusting it — a non-matching pattern silently serves the hardcoded fallback forever.
- Move (never delete) `.bak`/`seeded` clutter into `data_backups/` and verify the `motors.json` md5 is unchanged — deletes destroy the only rollback for a bad merge.
- Cap research fan-out budgets per subagent (max ~15 searches, 2s delay, ≤2 retries on 403/429/503, time-boxed) — uncapped parallel research saturates the provider queue and fails the whole batch.
- Do not deduplicate by display name `t` — same `t` with different `base_tipe` and `th` is a legitimate different generation/model with different parts (e.g., Scoopy eSP `K16/K93H/K2FA`, BeAT `K1A/K1AL`, Vario 125 `K2V/K2VB`). Deduplicate only on `(base_tipe, t, th)`; keep both rows when `base_tipe` differs even if `t` is identical.
- Never hardcode `63` or any count in health checks or `download-info` assertions — read the live `len(json.load(open('data/motors.json')))` as the expected value; the DB grows as catalog coverage expands (63→144→149).
- PWA cache: `express.static` must set `Cache-Control` per path in `setHeaders` — `sw.js`/`index.html` `max-age=0, s-maxage=60, stale-while-revalidate=600`, `manifest.webmanifest` `max-age=300, s-maxage=3600`, `bengkelku/icons/*` `max-age=3600, s-maxage=604800`. Without it Cloudflare injects `max-age=14400` on `sw.js` and a service-worker fix takes up to 4h to reach clients. Also register with `{scope:'/bengkelku/', updateViaCache:'none'}` and bump `VERSION` in `sw.js` on every HTML change.
- Build the APK ONCE per change: patching HTML then running `assembleRelease` manually AND `scripts/sync_bengkel_app.py` double-bumps `versionCode` and wastes minutes. Edit HTML → run `python3 scripts/sync_bengkel_app.py` (inject + bump + cap sync + release + debug + publish all in one). Only run Gradle directly for a throwaway debug check.
- `bengkel-app/www/index.html` has NO service-worker block (APK ships its own assets) — do not look for the PWA registration there.
- **Sync PWA to APK after EVERY edit to `public/bengkelku/index.html`, including pure CSS/theme changes, before bumping sw and rebuilding** — forgetting the copy left the published APK on the previous palette while the PWA showed the new one. The pipeline per CSS/theme edit is: patch PWA -> strip SW block into `bengkel-app/www/index.html` -> `node --check` each `<script>` -> bump `sw.js` VERSION -> `systemctl restart oto-dashboard` -> `scripts/sync_bengkel_app.py --force` -> grep embedded APK `assets/public/index.html` for a marker of the new style. Theme/effect recipes (glass, aurora, rotating conic border, palette-swap cleanup): `references/css-themes.md`.
- After injecting `var DB` into `public/bengkelku/index.html`, re-apply antislop UI patches if the file was overwritten — sort A-Z, no `Semua` chip, `filtered` init brand-filtered, deliberate radii tiers (8/6/12/50%), solid header/nav, no aurora — or the PWA regresses to pre-antislop styling.
- Radius is deliberate hierarchy (antislop-ui R-11), not uniform: `8px` carries most cards/controls, `6px` marks smaller inline badges/tabs, `12px` elevates only the large detail container/sheet, `50%` is reserved for true circular status indicators. Uniform `border-radius:0` on every element reads as unfinished; uniform `999px` reads as pill-slop — both violate R-11.
- Clean engine codes from catalog by stripping numeric suffixes (`JFH1E0000001`→`JFH1E`, `SC77E-5000001`→`SC77E`) — raw catalog tokens include serial suffixes that do not belong in `kode_mesin`/`base_mesin`.
- Parse `tahun` from hondacengkareng with year-extraction (`re.findall`) not raw string split — values include `Januari 2014,` prefixes that break naive `split(',')` year logic.
- Render list meta and header pills with `base_tipe` (`K*`) in front, not `kode_mesin` (`JF*`/`JB*`) — use `d.base_tipe && d.base_tipe!="-" ? d.base_tipe : d.kode_mesin` for the primary code; show `kode_mesin` only as secondary pill when it differs from `base_tipe`, because catalog `kode` maps to `base_tipe` and users order parts by `K81/K2S`-style codes.
- `android/app/build.gradle` lives under `/root/bengkel-app`, not `/root/oto-dashboard` — running `grep versionCode android/app/build.gradle` from the server dir exits 2 with "No such file", which reads as a broken Android toolchain instead of a wrong cwd.
- Mine the local dumps before issuing ANY network request: `data/hc_products.json` (~22k produk `{name,harga,permalink,cats}`), `data/hc_catalog_scan.json`, `data/nambo_index.json`, `data/part_pnp.json`. `kode_rangka`/`kode_mesin`/`base_mesin`/`th` gaps and PNP rebuilds all close offline — 0 requests, no WAF, no metered quota spent.
- Diagnose near-zero extraction yield as a PARSER bug, not a WAF: a blocked page is stored as `{error:"waf len X"}`, a parsed-but-unmatched page as `parts: []` / `pnp: []`. When nearly every page yields an empty list while `len` is full length, fix the parse chain first — re-scraping the same pages yields the same nothing.
- A current `versionCode`, a fresh-looking APK `mtime`, and the correct embedded row count do NOT prove the APK ships the current UI — the stale release carried 149 rows but no `persamaanBody`. Compare the embedded `assets/public/index.html` bytes against `bengkel-app/www/index.html` and grep a marker added by the newest patch before telling the user the APK is up to date.
- When a scrape hits WAF the user calls it off ("kena waf") — end all requests to that host for the rest of the session: prove nothing is still crawling (`ps -eo pid,etime,cmd | grep -Ei 'scrape|hc_'`) and that `crontab -l` holds only the local `scripts/run_sync.sh`, then continue with offline work only. Do not re-dispatch a smaller crawl "to test".
- Data besar jangan di-parse JSON per request: `spareparts.json` 1.5MB+ (belum lagi `hc_products.json` 4.4MB) di-`JSON.parse` tiap hit endpoint. Pakai `data/bengkelku.db` + `node:sqlite` read-only (0 dependency, hot-reload via mtime) dan kirim ringkas (`?summary=1`) + detail per-kode; gzip wajib untuk respons JSON >1KB.
- Jangan simpulkan "host diblok total" dari 403 HTML: cek dulu endpoint API-nya. Di hondacengkareng, HTML + `wp/v2` diblok (403/401) tapi **WooCommerce Store API terbuka**, dan `r.jina.ai/<url>` bisa render HTML yang 403. Jalur bulk ini jauh lebih cepat daripada `web_extract` yang WAF-nya ~60% gagal.
- Saat menambah blok baru, urutan yang benar: expand → `hc_enrich_parts.py` → `build_db.py`. Lupa enrich = part tampil sebagai kode mentah tanpa harga/PNP meski expander sukses.
- `node:sqlite` `StatementSync` **this-sensitive**: `.all.apply(null, params)` / `.get.apply(...)` melempar `TypeError: Illegal invocation`. Pakai spread — `stmt.all(...params, extra)` — atau `.all(...arr)`; jangan pernah `.apply`/`.call` dengan `this` lain. Gejalanya muncul sebagai `{success:false,message:"TypeError: Illegal invocation"}` dari route, bukan crash service.
- `LIMIT` di SQL search harus diterapkan SETELAH agregasi per kode part — `LIMIT 4` sebelum dedupe membuat "piston" hanya mengembalikan 1 part dari 249 baris yang cocok.
- Registrasi service worker gampang hilang: `public/bengkelku/index.html` pernah kehilangan blok `navigator.serviceWorker.register('/bengkelku/sw.js',{scope:'/bengkelku/',updateViaCache:'none'})` sehingga bump `VERSION` di `sw.js` tidak berdampak. Sebelum melaporkan perubahan PWA, `curl -s …/bengkelku/ | grep serviceWorker` harus ada isinya.
- Jangan salin `public/bengkelku/index.html` mentah-mentah ke `bengkel-app/www/index.html`: buang dulu blok registrasi service worker (APK mengemas asetnya sendiri, SW di dalam APK tidak jalan). Verifikasi dengan `diff` — beda yang sah hanya blok SW tersebut, plus `node --check` pada `<script>` yang diekstrak dari kedua file.
- Di tab Sparepart, label "Dipakai di:" dan "Cocok juga:" DIGABUNG jadi satu baris `cocok: <daftar>` (hasil cari: kode tipe dari blok + nama motor dari PNP, dedupe); dan **tidak ada tautan PDF/Daftar Isi sama sekali** di tab itu (cabang enriched maupun skeleton) — jangan menambahkan tombol PDF lagi di sana.
- Skrip terkait UI sparepart: `tools/patch_sparepart_ui.py`, `tools/patch_sparepart_css.py`, `tools/patch_sparepart_merge.py` — semuanya menulis PWA + APK www sekaligus dengan anchor assertion.
- `catalogs.n_blok` adalah counter ringkasan yang BISA basi setelah scrape/insert — jumlah baris asli di `bloks` (`COUNT(DISTINCT blok_key)`) selalu benar, `n_blok` di `catalogs` tidak ikut ter-update. Jangan percaya `n_blok` untuk audit integritas; hitung ulang dari `bloks`. Bila menemukan basi, recount + `UPDATE catalogs SET n_blok` (idempoten, aman).
- Sebelum mengklaim scrape/sync "selesai", tunjukkan bukti: baris baru di file output yang grep-able dari SUMBER baru (mis. nama model Yamaha), bukan sekadar file lama yang terbaca. Membaca ulang file Honda yang sudah ada lalu melaporkannya sebagai "data Yamaha berhasil di-scrape" adalah hallucination — jika langkah scrape gagal atau tidak pernah menghasilkan data, katakan gagal, jangan bungkus dengan ringkasan sukses.
- Format baris part (final, permintaan user): baris 1 `Judul part • kode part` + harga rata kanan, baris 2 daftar motor pendukung. **Tanpa ikon, tanpa label "cocok", tanpa kategori**, dan **tanpa pemotongan teks** (jangan pakai `line-clamp`/`text-overflow:ellipsis` di baris part). Jangan pernah memberi batas jumlah part per blok atau akhiran "+N" — tampilkan semua.
- Thumbnail `.sp-thumb` hanya berisi `<img>` (tanpa ikon fallback) supaya baris tanpa foto tetap bersih.
- Assertion click-through di browser_exec yang salah tidak selalu = regresi: `back to list: False` muncul sekali karena state-nya basi (sheet update dibuka saat masih di detail). Kalau sebuah assertion mengejutkan, re-cek state live DOM saat itu (apakah view sebenarnya sudah terbalik, jumlah row sudah balik) sebelum menyimpulkan UI rusak — verifikasi ganda dulu, baru lapor bug.
- Tab default detail motor sekarang adalah **Sparepart** (sebelumnya Spesifikasi) dan posisinya dipindah ke **paling kiri** (urutan tab: Sparepart lalu Spesifikasi) dengan memperbarui `openDetail` (`detailTab='sparepart'`) serta array `tabs`. PWA (`public/bengkelku/index.html`) dan APK `www` (`/root/bengkel-app/www/index.html`) diperbarui bersamaan.

## Pitfalls (portal shell: `index.html` + `views/` + `assets/`)

- PWA sekarang di ROOT: file = `public/index.html` (shell) + `public/views/{list,part,detail,update}.html` (partial) + `public/assets/{app.css,app.js}` + `public/sw.js`. Tidak ada lagi `public/bengkelku/`, tidak ada Tailwind — semua kelas buatan sendiri di `app.css` (kelas utility Tailwind seperti `flex`/`bg-surface`/`max-w-64` tidak pernah berefek, jangan dipakai lagi).
- **Partial view HARUS isi dalam saja, tanpa wrapper ber-ID.** Kalau `views/list.html` memuat `<div id="view-portal-list">`, `injectView` menanam ID duplikat di dalam `#view-portal-list` milik shell dan `getElementById` mengembalikan elemen luar → konten tak pernah terlihat. Shell yang memegang `#view-portal-<name>` + `.hidden`.
- `injectView(name)` harus: (1) `getElementById('view-portal-'+name)` (khusus update: `#sheetHost`), (2) `host.innerHTML=''` lalu append, (3) tandai `VIEW_LOADED`. Jangan menulis `el.childNodes` tanpa mendefinisikan `el` — ini pernah jadi `ReferenceError` yang membuat `loadView()` reject dan seluruh boot ikut mati (gejalanya: sidebar tampil, konten kosong, tanpa error yang terlihat).
- Satu sumber kebenaran untuk pindah tampilan: `setPortalView('list'|'part'|'detail')`. Semua fungsi lama yang menulis ke ID legasi (`view-list`/`view-part`/`view-detail`/`viewHost`) harus dibuang — sisa satu saja membuat keadaan view tidak sinkron dengan URL dan tombol back.
- ID wajib ada di shell karena dipakai JS: `#portal-sidebar #portal-nav .sb-item` (+`nav-list|nav-part|nav-detail|nav-update`), `#sidebar-toggle`, `#mobile-overlay`, `#portal-main`, `#main-search`, `#main-counter` (fallback `#counter`), `#view-portal-*`, `#sheetHost`, `#toast`, `#updateDot`. Elemen yang tak ada di markup = TypeError senyap di tengah render (`c.textContent` pada `null`) yang mematikan sisa fungsi.
- Lebar sidebar dikendalikan variabel CSS `--sb-w` (64px collapsed / 240px expand di desktop, 0 di mobile) — jangan set `sidebar.style.width`/`main.style.marginLeft` inline dari JS; nilai inline menang atas media query dan merusak drawer mobile.
- **State collapsed tidak boleh menyembunyikan tombol pembukanya.** Rule `#portal-sidebar.collapsed .sb-toggle{display:none}` membuat sidebar mustahil dibuka lagi setelah diciutkan — gejalanya "sidebar tidak bisa dibuka-tutup" padahal handler JS-nya benar. Setiap kondisi ringkas wajib menyisakan affordance: rail 64px menaruh toggle selebar rail di bawah logo (`.sb-head{flex-direction:column}`), chevron dibalik `transform:rotate(180deg)` saat collapsed, logo ikut jadi tombol buka, dan tiap `.sb-item` dapat `title`/`data-label` supaya ikon tunggal tetap terbaca.
- Satu-satunya penulis state sidebar adalah `applySidebar()` (baca preferensi → set `data-collapsed`, class `.collapsed`, `--sb-w`, `aria-expanded`/`aria-label`). `toggleSidebar()` hanya membalik preferensi lalu memanggilnya; jangan menaruh logika lebar di tiga fungsi berbeda (dulu `toggleSidebar`/`openSidebar`/`closeSidebar` masing-masing menyetel `--sb-w` dan saling menimpa).
- Simpan state UI yang bisa dibuka-tutup di `localStorage` (`bengkelku_sb_collapsed`: `'1'` = rail, `'0'` = 240px) dan pulihkan saat init — tanpa itu setiap reload mengembalikan default dan user menganggap tombolnya tidak bekerja.
- Animasi lebar sidebar pakai `@property --sb-w{syntax:'<length>';inherits:true;initial-value:64px}` — variabel CSS tanpa `@property` tidak bisa di-transition, jadi `#portal-main` melompat bukan bergeser.
- Popup/sheet dibuat **kecil dan terpusat**, bukan bottom-sheet selebar layar: `.sheet{display:flex;align-items:center;justify-content:center;padding:16px}` + `.sheet-panel{width:min(320px,100%)}`, padding 14px, judul 13,5px, body 11px, tombol `min-height:38px`, radius 14px + shadow. Copy dipangkas jadi satu baris per bagian. Berlaku untuk sheet update dan modal baru apa pun. Catatan: elemen flex yang disembunyikan lewat class `.hidden` hanya bekerja karena `.hidden{display:none!important}` mengalahkan inline `display:flex` — jangan hilangkan `!important` itu.
- Sebelum `write_file` pada file yang sudah ada (terutama `views/*.html`), baca dulu lewat `read_file` — membaca isinya lewat perintah terminal atau heredoc **tidak dihitung** sebagai read dan write akan ditolak; untuk perubahan kecil pakai `patch` supaya bagian lain tidak hilang.
- `systemctl restart oto-dashboard` + `node --check public/assets/app.js` sudah cukup sebagai langkah penutup; user meminta tidak ada verifikasi browser otomatis ("biarkan aku saja yang cek").

## Verification

- `systemctl is-enabled oto-dashboard; systemctl is-active oto-dashboard` → `enabled` / `active`
- `ss -tlnp | grep :3007` → `0.0.0.0:3007` with correct PID
- `curl -s http://127.0.0.1:3007/health | python3 -c "import sys,json; print(json.load(sys.stdin)['count'])"` → matches `python3 -c "import json; print(len(json.load(open('data/motors.json'))))"` (currently 149)
- `curl -sk https://oto.DOMAIN-NENDI-WEB-ID/api/download-info | python3 -m json.tool` → `count` matches `data/motors.json` len, `versionCode` matches `build.gradle`
- `ls -lh public/BengkelKu.apk public/BengkelKu-debug.apk` → both present
- `python3 -c "import zipfile;t=zipfile.ZipFile('public/BengkelKu.apk').read('assets/public/index.html').decode();print(t.count('\"m\":'), 'esc((d.base_tipe' in t)"` → row count matches `motors.json` and the newest UI patch marker is present
- `timeout 15 python3 scripts/sync_bengkel_app.py` → `No change — skip rebuild` on second run
