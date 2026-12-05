---
name: android-tv-operations
description: Use when managing Android TV/Google TV debloat or launcher
---

# Android TV & CleanYourTV Operations

Prosedur standar untuk debloat Android TV/Google TV, manajemen launcher CleanYourTV (com.gathin.tvhome), kustomisasi tampilan, dan verifikasi ADB.

## 1. Koneksi & ADB Setup
TV terkoneksi melalui ADB over TCP di port 5555 (default local IP: `192.168.1.220:5555`).

- Gunakan virtual environment Python bawaan repo untuk tool ADB-over-TCP:
  ```bash
  source /root/cleanyourtv/tools/venv/bin/activate
  TV_HOST=192.168.1.220 python3 /root/cleanyourtv/tools/tv.py --probe
  ```
- Jika menggunakan binary `adb` sistem, selalu pastikan terkoneksi terlebih dahulu sebelum command install/shell:
  ```bash
  adb connect 192.168.1.220:5555
  ```

## 2. Aturan Debloat
- **Jangan pernah** uninstall paket sistem (`pm uninstall`), gunakan selalu:
  ```bash
  adb shell pm disable-user --user 0 <package_name>
  ```
- Cek daftar paket yang dinonaktifkan:
  ```bash
  adb shell pm list packages -d
  ```
- Selalu simpan file backup dan script undo/restore (`restore.sh`) yang berisi daftar perintah `pm enable --user 0 <package_name>`.
- Jangan matikan komponen esensial: Input TV framework, HDMI CEC, Bluetooth remote service, Settings, dan Chromecast core jika masih dibutuhkan.

## 3. Build & Install Launcher CleanYourTV
Direktori source: `/root/cleanyourtv/launcher`
SDK Path: `/opt/android-sdk` (memerlukan JDK 17).

- **Build APK Release:**
  ```bash
  cd /root/cleanyourtv/launcher
  ANDROID_HOME=/opt/android-sdk ./gradlew assembleRelease --no-daemon
  ```
  Build lambat (bisa >3 menit), jadi jalankan `background=true, notify=true` — jangan tunggu di foreground.
- **Kirim APK ke user:** kirim `/root/cleanyourtv/launcher/app/build/outputs/apk/release/app-release.apk` dengan `MEDIA:<path>`.
- Sebelum bilang "APK-nya ketinggalan perubahan" atau build ulang, bandingkan `stat -c '%y'` APK dengan mtime source yang berubah (`git status --short`). Kalau mtime APK lebih baru dari semua source yang dimodifikasi, isinya sudah terbaru — Gradle akan melaporkan `UP-TO-DATE` dan APK yang sama persis. Jangan bingungkan user dengan "kirim APK lama" ketika tidak ada APK baru yang perlu dibuat.
- **Install & Set Home Default:**
  ```bash
  adb connect 192.168.1.220:5555
  adb install -r /root/cleanyourtv/launcher/app/build/outputs/apk/release/app-release.apk
  adb shell cmd package set-home-activity com.gathin.tvhome/.MainActivity
  ```
- Setelah reinstall APK, jalankan ulang `tools/theme.sh` jika TV menggunakan theme overlay agar preferensi tema tetap aktif.

## 3b. Kirim Gambar ke Layar TV
Untuk menampilkan foto dari Telegram di layar TV:
```bash
source /root/cleanyourtv/tools/venv/bin/activate
TV_HOST=192.168.1.220 python3 /root/cleanyourtv/tools/b64push.py <file.jpg> /sdcard/Pictures/tv_display.jpg
TV_HOST=192.168.1.220 python3 /root/cleanyourtv/tools/tv.py "am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///sdcard/Pictures/tv_display.jpg"
TV_HOST=192.168.1.220 python3 /root/cleanyourtv/tools/tv.py "content query --uri content://media/external/images/media --projection _display_name"
TV_HOST=192.168.1.220 python3 /root/cleanyourtv/tools/tv.py "am start -a android.intent.action.VIEW -d content://media/external/images/media/<ROW_ID> -t image/jpeg"
```
- **Pakai `b64push.py`, bukan `tv.py --push`** — `tv.py --push` hanya untuk file kecil dan menggantung (timeout) pada foto ratusan KB; `b64push.py` memverifikasi md5 dan melaporkan MATCH.
- `content query` menolak `--projection _id,_display_name` (Invalid column) di TV ini; query satu kolom saja lalu ambil Row ID dari output.
- Verifikasi dengan `tv.py --screenshot` setelah intent VIEW, jangan asumsikan gambar sudah tampil.

## 3c. Restyle Tampilan Launcher (liquid glass)
User menilai kartu aplikasi berlatar hitam pekat itu jelek; arah desainnya **liquid glass ala Apple TV** — permukaan tembus pandang, sheen, dan rim terang, bukan blok warna solid.

- **Kartu app** = background `res/drawable/tile_bg.xml`, dipakai `layout/item_app.xml` (`@+id/card`). Susun sebagai `layer-list` 3 lapis, bukan `<solid>`:
  1. body glass — gradient putih `#3DFFFFFF → #0FFFFFFF` (sudut 16dp) supaya wallpaper menembus;
  2. bottom scrim — `item android:gravity="bottom" android:height="44dp"`, gradient `#00000000 → #59000000`, agar label putih di dalam kartu tetap kontras di atas wallpaper terang;
  3. rim — `<stroke android:width="1dp" android:color="#47FFFFFF">` dengan radius sama.
  Scrim persegi aman karena `AppAdapter.Holder` sudah `card.setClipToOutline(true)` dan outline-nya round-rect (`AppAdapter.cornerRadius`).
- **Band dock** solid near-black diganti frosted glass dengan `dock_glass: true`; **glow fokus per tile** ikut warna artwork app dengan `app_glow: true`. Set keduanya di `res/values/config.xml` **dan** `themes/<theme>/config.json` — theme menimpa config.xml saat start, jadi kalau hanya di config.xml, `tools/theme.sh` akan mengembalikannya.
- **Hapus band dock sepenuhnya** (`dock_band: false`, key baru): band dan edge line tidak digambar, tile mengambang langsung di wallpaper — ini yang diminta user untuk gaya minimalis. Implementasi: field `dockBand` di `Config` (baca `R.bool.dock_band` + override `dock_band` dari theme JSON), parameter terakhir konstruktor `DockDecoration(dockSize, density, translucent, names, opacity, lightGlass, bandOn)`, dan `onDraw()` langsung `return` bila `!bandOn` (spacing dock tetap; getItemOffsets tidak disentuh).
- **Menambah key config baru** menyentuh lima titik di `Config.java`, semua harus disentuh atau build gagal/JSON diabaikan: field `final boolean`, parameter konstruktor privat, assignment `this.x = x` (cek juga blok assignment kedua di badan konstruktor — field yang di-assign dua kali membuat baris lama tetap menunjuk variabel lama), `res.getBoolean(R.bool.x)` di `read()`, override `bool(json, "x", x)`, lalu argumen di `new Config(...)`. Tambahkan `<bool name="x">` ke `res/values/config.xml` dengan komentar.
- **Menghapus blok layout besar** (`activity_main.xml`): cari nomor baris persisnya dengan `python3 -c "lines=open(p).read().split('\n'); ..."` lalu `del lines[a:b]`, bukan patch string multi-baris rawan gagal. Cari batas akhir blok dengan menghitung kedalaman tag (`'<LinearLayout'` +1, `'</LinearLayout>'` -1 sampai kembali 0) dari baris pembuka — jangan menebak nomor akhir secara manual.
- **Hapus widget = layout + kode, bukan salah satu:** setelah blok layout dihapus (mis. panel Persib), bersihkan juga field `findViewById`, panggilan di runner per-menit (`minuteTick`) dan di `onCreate`, method updater-nya, lalu pastikan `grep -c` untuk nama widget itu = 0 di layout **dan** `MainActivity.java`. Id yang dihapus tanpa membereskan `findViewById`-nya jadi NPE; dan updater yang masih dipanggil tiap menit membakar CPU TV untuk view yang sudah tidak ada. Setelah itu `python3 -c "import xml.etree.ElementTree as ET; ET.parse(p)"` untuk memastikan XML masih valid, dan cari id yang dihapus dengan `search_files` — `findViewById` yang tersisa akan null dan bisa NPE; biarkan hanya bila pemanggilnya sudah null-guard (mis. `if (persibKicker == null) return;`).
- **Nada glass mengikuti keluhan user, jangan default tebal:** kalau user bilang wallpaper "blur/tidak jelas", penyebabnya hampir selalu `sky_intensity` (lapisan gradient gelap 0–100) atau `wallpaper_dim` (persen), bukan tile-nya. Set `sky_intensity: 0` dan `wallpaper_dim: 0` dulu, lalu tipiskan body glass (`#2EFFFFFF → #0AFFFFFF`) dan pendekkan scrim (`38dp`, `#4D000000`). Setelah itu baru nilai ulang dari screenshot.
- **Glow fokus berwarna:** user sempat minta dihilangkan lalu minta dihidupkan lagi. Kendalinya murni config (`app_glow` untuk highlight per tile, `ambient_glow` untuk glow di belakang dock) — tidak perlu build APK, cukup `tools/theme.sh`. Kalau user bilang "warnanya berubah tiap pindah cursor", itu `app_glow`.
- **Pitfall:** `tile_bg` hanya terlihat pada tile yang tidak punya banner opaque — `onBindViewHolder` memanggil `card.setBackground(null)` bila `banner.getOpacity() == OPAQUE`. Mengubah `tile_bg.xml` tidak akan mengubah tampilan app yang bawaannya banner penuh (Netflix, YouTube TV, dll). Kalau user mengeluh "masih hitam" pada app tertentu, itu bannernya, bukan drawable-nya.
- Perubahan drawable/XML saja tetap butuh rebuild APK (`parseReleaseLocalResources` + `processReleaseResources` jalan, ~2 menit); jalankan `background=true, notify=true`, lalu kirim APK-nya.

## 4. Theme & Config Push (Tanpa Rebuild)
`tools/theme.sh` menimpa config.json, wallpaper, dan seluruh isi `wallpapers/` di TV, lalu force-stop + start ulang Home. Cocok untuk perubahan tampilan tanpa rebuild APK; key baru yang belum ada di APK tetap perlu build.
Untuk mengubah pengaturan tampilan (wallpaper, jumlah kolom, stats, koordinat langit):
- Edit `themes/<theme>/config.json` (contoh: `themes/scenes/config.json`).
- Push ke TV menggunakan `tools/theme.sh`:
  ```bash
  cd /root/cleanyourtv
  source tools/venv/bin/activate
  TV_HOST=192.168.1.220 tools/theme.sh themes/scenes
  ```
- Mengembalikan ke config default:
  ```bash
  TV_HOST=192.168.1.220 tools/theme.sh --reset
  ```

## 4b. Wallpaper Pemandangan & Rotasi
Koleksi wallpaper theme ada di `themes/<theme>/wallpapers/*.jpg` + `captions.txt` (`<namafile>TAB<keterangan>`), di-push oleh `tools/theme.sh` (folder itu di-`rm -f` dulu, jadi isinya harus lengkap tiap push).
- **Rotasi:** `wallpaper_rotation_minutes` di theme JSON (0 = mati, maks 1440). `WallpaperPlayer.update()` dipanggil dari `minuteTick` tiap `MINUTE_MS`, jadi interval 1 menit memang jalan — tapi hanya selama **Home tampil** (`start()`/`stop()` di onResume/onPause). Buka app lain = wallpaper berhenti ganti; itu desain, bukan bug. `wallpaper_order`: `shuffle` atau `sequential`.
- **Ganti koleksi:** siapkan 7–10 foto 1920×1080 pemandangan, nama `NN-nama.jpg` (regex `^[A-Za-z0-9_.-]+$`), lalu `TV_HOST=... tools/theme.sh themes/scenes`. Verifikasi dengan `adb shell "ls /sdcard/Android/data/com.gathin.tvhome/files/wallpapers/"`.
- **Kurasi dulu sebelum push:** user menolak koleksi bawaan. Unduh kandidat dari `picsum.photos/id/<id>/1920/1080`, bikin contact sheet dengan ffmpeg (`hstack`/`vstack`), lalu nilai tiap gambar dengan `vision_analyze`. Buang yang bukan pemandangan (satwa, makro, still-life) dan yang berkontras rendah/penuh detail halus — di TV dari sofa terlihat kusam.
- **Foto Indonesia:** user minta gunung Indonesia ditambahkan. Sumber lisensi bebas: Wikimedia Commons API — `https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search&gsrsearch=filetype:bitmap%20mount+bromo&gsrlimit=3&gsrnamespace=6&prop=imageinfo&iiprop=url|size&iiurlwidth=1920`, ambil `thumburl`, unduh dengan `curl -sL -A "HermesWallpaper/1.0"`, lalu crop seragam: `ffmpeg -i in.jpg -vf "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080" -q:v 3 out.jpg`. Yang sudah dipakai: Rinjani/Segara Anak, Bromo sunrise, kaldera Tengger, Merapi, Kawah Ijen, Danau Toba, Broken Beach (Nusa Penida) — beri nomor `08-`…`14-` supaya urutan filenya di belakang yang lama.
- **Pitfall:** app lain di foreground (mis. `com.iskanflix.tv`) membuat screenshot jadi layar app itu atau hitam, dan itu bukan bukti wallpaper/launcher rusak. Pastikan `dumpsys activity activities | grep mResumedActivity` menunjukkan `com.gathin.tvhome` sebelum menilai screenshot.

## 5. Screensaver Jam (ClockDream)
Aktifkan ClockDream bawaan launcher sebagai screensaver sistem:
```bash
adb shell settings put secure screensaver_components com.gathin.tvhome/.ClockDream
adb shell settings put secure screensaver_enabled 1
```
*Catatan:* `ClockActivity` tidak di-export untuk peluncuran langsung dari shell luar (`SecurityException`); screensaver dipicu via `DreamService` sistem atau idle timeout `home_idle_clock_minutes`.

## 6. Widget & Konfigurasi Lokal
- **Jam dengan detik:** `TextClock` (`@+id/clock`) di `res/layout/activity_main.xml` memakai `format12Hour="h:mm:ss"` / `format24Hour="HH:mm:ss"`. Ubah di **dua** layout — `res/layout/activity_main.xml` dan `res/layout-iw/activity_main.xml` (mirror RTL punya blok jam sendiri) — atau satu varian akan tetap tanpa detik. `TextClock` sudah tick tiap detik sendiri, jadi tidak perlu timer tambahan. Detik `00` yang jatuh tepat saat screenshot bukan tanda jam mati.
- **Kolom Grid:**, Kab. Indramayu, Jawa Barat (`latitude: -6.39583`, `longitude: 108.16806`, WIB UTC+7).
- **Greeting Personal (Bahasa Sunda):** Bahasa Sunda (`Wilujeung Enjing` 04-10, `Wilujeung Siang` 10-15, `Wilujeung Sonten` 15-18, `Wilujeung Wengi` 18-04) dengan nama `BANG NENDI` (`greeting_name`). Karena locale sistem TV seringkali `en-US`, render teks Sunda eksplisit dalam huruf kapital di `updateGreeting()`.
- **Kolom Grid:**
  - 4 atau 5 kolom: ukuran kartu besar, memunculkan judul app tebal dan efek *ambient glow* warna-warni ala Apple TV di atas dock.
  - 7 kolom (`columns: 7`): kartu mengecil dan merapat ke samping.
- **Jadwal Sholat:** Standar Kemenag RI (Subuh 20°, Isya 18°, 2 menit ihtiyat) via `PrayerTimes.java` (Aladhan online + fallback astronomis offline).
- *Layout & Ukuran:* Hindari teks satu baris kecil (13sp). Gunakan layout 5 kolom tersusun rapi: label nama sholat di atas (12sp regular), jam di bawah (15sp medium), disertai garis pemisah vertikal dan badge countdown sholat berikutnya (`Ashar · 54 menit lagi`, aksen `#79C5FF`). Letakkan tepat di bawah `leftBlock` agar terbaca jelas dari sofa.
- **Live Network Speed:** TrafficStats Android (`STATS_MS = 3_000L`) terpasang di baris stats (`↓ rx  ↑ tx`).
- **Ukuran label tile:** nama app di bawah tile ada di `res/layout/item_app.xml` `@+id/name` (`textSize`). Default repo 14sp; user minta lebih kecil → **12sp**. Judul di dalam kartu (`@+id/label`, 13sp) hanya tampil untuk tile tanpa banner.
- **Weather:** Open-Meteo tanpa API key untuk koordinat Losarang.
- **Git Author:** Pastikan commit menggunakan `USER <USER-EMAIL>`.

## 7. Verifikasi & Analisis Layar
- **Jangan baca screenshot tanpa `vision_analyze`.** Kalau tool itu mengembalikan "saya tidak melihat gambar apa pun / no image came through", itu kegagalan model vision, bukan bukti layar kosong: ambil ulang screenshot baru lalu panggil sekali lagi. Kalau masih gagal, verifikasi lewat sumber pasti (`grep -c` di source, `dumpsys activity activities | grep mResumedActivity`, isi direktori di TV) dan kirim PNG-nya ke user — jangan menebak isi layar.
- **Cek hasil visual dengan `vision_analyze` pada file PNG, bukan dari ukuran file.** Screenshot sehat ~250 KB–1.3 MB; PNG ~3–15 KB berarti layar blank/hitam atau app lain di depan — bangunkan layar (`input keyevent 26`/`82`), `am force-stop` app yang menutupi, `am start -n com.gathin.tvhome/.MainActivity`, lalu ambil ulang.
- Ambil screenshot dari TV:
  ```bash
  TV_HOST=192.168.1.220 python3 /root/cleanyourtv/tools/tv.py --screenshot shots/current.png
  ```
- Kirim file screenshot ke user dengan format `MEDIA:/absolute/path/to/shot.png`.
- **`adb devices` yang masih mencantumkan `192.168.1.220:5555` bukan bukti TV hidup** — itu entri basi. Kalau `tv.py` gagal `OSError: [Errno 113] No route to host` atau `adb shell` balas `error: closed`, cek `ping -c 2 192.168.1.220`; unreachable = TV mati/standby. Jangan kirim screenshot lama sebagai "ss terbaru" — ambil ulang dan sebutkan TV offline.
- Sebaliknya, ping sukses + `adb shell` sempat `error: closed` bukan alasan menyerah: `tv.py --screenshot` (adb_shell) sering berhasil pada percobaan berikutnya. Coba `tv.py` dulu sebelum melapor gagal.
- Jangan asumsikan device di `adb devices` itu TV-nya: perangkat lain bisa nyangkut (mis. `SoftwinerEvb` Android 4.2.2). Cek `adb -s <serial> shell getprop ro.product.model` sebelum mengirim perintah.

## 8. Fallback TV Power & IR Blaster (OpenWrt USB Phone Modem)
Jika TV offline / tidak dapat dijangkau via jaringan IP (`192.168.1.220` timeout/unreachable):
- Cek perangkat ADB yang terhubung ke router OpenWrt (`ssh root@192.168.1.1 "adb devices"`).
- HP modem yang terhubung via USB (`usb0`/`usb1`) bisa menjadi IR blaster bila melaporkan `android.hardware.consumerir` dan `/dev/lirc0` atau `/dev/irtx`. Cek dengan `ssh root@192.168.1.1 "adb devices -l"` lalu `adb -s <serial> shell 'pm list features | grep -i ir'` — jangan menebak model: HP yang sama keluarannya bisa berbeda, dan device node-nya beda (`/dev/lirc0` vs `/dev/irtx`).
- Device ADB di router terdaftar dengan serial USB (`54cc688c`), sedangkan dari server terdaftar dengan IP tethering (`192.168.42.129:5555`). Pilih jalur yang ada `adb devices`-nya; `adb -s <serial>` dari server akan gagal dengan `device not found`.
- Menulis langsung ke `/dev/lirc0` dari shell ADB gagal (`can't create ... Permission denied` / `No such file or directory`) tanpa root. Broadcast `am broadcast -a android.intent.action.REMOTE_COMMAND` **tidak** menyalakan TV TCL — jangan klaim berhasil tanpa verifikasi (ping IP TV / `adb devices`).
- Kirim keyevent lewat HP justru mengenai HP itu sendiri, bukan TV: `input keyevent 26` di Redmi Note 5A Lite mematikan layar HP-nya sendiri, bukan TV. Satu-satunya perintah yang sampai ke TV adalah ADB langsung ke IP TV.

### Inventaris HP modem (OpenWrt `192.168.1.1`)
| HP | Serial ADB (router) | Alamat dari server | Node IR | Catatan |
|---|---|---|---|---|
| Redmi Note 5A Lite `ugglite` | `54cc688c` | `192.168.42.129:5555` (usb1) | `/dev/lirc0` | Nusantara LTS, Android 10; modem USB utama |
| Redmi Note 9 `merlin` | `717e070a0405` | — | `/dev/irtx` | IR ada, tapi bukan `lirc0` |

- `adb devices` di server sering hanya menampilkan TV. HP hanya terlihat lewat `ssh root@192.168.1.1 "adb devices -l"` atau `adb connect <ip-tethering>:5555`. Jangan simpulkan HP tidak terpasang sebelum cek kedua jalur.
- **Kalau user bilang HP/interface "ada kok", jangan berdebat atau minta colok ulang** — periksa dulu dari router: `ssh root@192.168.1.1 "ip a; ls /sys/class/net/; adb devices -l"`. Interface `usb0`/`usb1` hanya ada di OpenWrt, dan ADB USB tidak pernah muncul di server. Baru setelah dua jalur itu kosong boleh melapor tidak terdeteksi.
- **Jangan menulis skrip yang memakai API library yang belum diverifikasi**: `adb_shell` 0.4.4 mengekspos `adb_shell.adb_device.AdbDeviceTcp` (bukan `adb_shell.device`), konstruktornya tanpa `default_timeout_s` (timeout dikirim ke `connect(rsa_keys=..., transport_timeout_s=..., auth_timeout_s=...)`), dan `tv.py` punya `get_signer()` yang hanya bisa diimpor bila `sys.path` menyertakan `tools/` serta `TV_HOST` di-set. Untuk perintah sekali jalan pakai `tv.py "<shell command>"`, bukan menulis ulang klien ADB.
- Layar HP modem bisa blank putih (framebuffer mati) padahal perangkat sehat: `screencap` mengembalikan PNG ~3.6 KB. Bangunkan dengan `input keyevent 26` + `input keyevent 82`, lalu `screencap` ulang — bukan tanda HP rusak.
- Debloat HP modem (boleh `pm uninstall`, beda dengan aturan TV): `com.google.android.gms`, `com.google.android.gsf`, `com.android.vending`, `com.google.android.soundpicker`, `com.arlosoft.macrodroid*`, `com.chrome.beta`. `DELETE_FAILED_DEVICE_POLICY_MANAGER`/`INTERNAL_ERROR` diatasi dengan `rm -rf /data/app/*<pkg>*` sebagai root. Launcher pengganti: KISS (`fr.neamar.kiss`), lalu `cmd package set-home-activity fr.neamar.kiss/.MainActivity`.
