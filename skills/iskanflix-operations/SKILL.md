---
name: iskanflix-operations
description: "Use when working on iskanFlix APK, rebrand, or tunnel ingress."
version: 1.0.0
author: Hermes Agent + USER
license: MIT
platforms: [linux]
---

# iskanFlix Operations

## 1. Cloudflare Tunnel Ingress Update

### Trigger
- Error `1033` saat `curl https://iskanflix.DOMAIN-NENDI-WEB-ID/health`
- Log Cloudflare: `connIndex timeout`, `TLS handshake timeout` ke edge `IP-ARGO1:7844` & `IP-ARGO2:7844`
- Domain publik tiba-tiba mati setelah router OpenWrt Clash fake-IP (IP-FAKE-15) mengganti DNS ke IP palsu.

### Steps
a. Cek current ingress config via cf-manager API:
   ```bash
   curl -s -X GET 'http://127.0.0.1:3010/api/tunnels/accounts/1/tunnels/<tunnel-id>/config' \
     -H 'Authorization: Bearer PFRkIW8aboZSaKCT' | python3 -m json.tool
   ```
b. Identifikasi aturan hostname yang perlu di-update (misal: `iskanflix.DOMAIN-NENDI-WEB-ID`):
   ```python
   python3 -c '
   import urllib.request, json
   url = "http://127.0.0.1:3010/api/tunnels/accounts/1/tunnels/TUNNEL-ID-MAIN/config"
   headers = {"Authorization": "Bearer PFRkIW8aboZSaKCT", "Content-Type": "application/json"}
   with urllib.request.urlopen(url, headers=headers) as resp:
       data = json.loads(resp.read().decode())
       for rule in data["config"]["ingress"]:
           if rule.get("hostname") == "iskanflix.DOMAIN-NENDI-WEB-ID":
               rule["service"] = "http://127.0.0.1:5376"   # same host: loopback, never a 192.168.x.y address
   # PUT back
   data = json.dumps({"ingress": data["config"]["ingress"]}).encode("utf-8")
   req = urllib.request.Request(url, data=data, headers=headers, method="PUT")
   with urllib.request.urlopen(req) as put_resp:
       print(put_resp.read().decode())
   '
   ```
c. Verifikasi kembali:
   ```bash
   curl -s -m 5 https://iskanflix.DOMAIN-NENDI-WEB-ID/health 2>&1
   ```

### Pitfall
- **Ingress service must be `http://127.0.0.1:<port>`, not a `192.168.x.y` address.** The host's LAN IP is DHCP and has moved between leases; a hardcoded LAN address silently turns every request into a 502 while the tunnel itself looks healthy.
- **QUIC gagal karena PMTU black hole**: Switch ke `--protocol http2` + turunkan MTU ke 1280 (`ip link set enp2s0 mtu 1280`).
- **DNS resolv.conf overritten**: Jangan hanya `echo nameserver 1.1.1.1 > /etc/resolv.conf` tanpa cek sebab utama (router fake-IP).
- **Entri /etc/hosts salah**: Tambahkan hanya `IP-ARGO1 REGION1-ARGO` dan `IP-ARGO2 REGION2-ARGO`; jangan tambah IP palsu acak.

## 2. Project Rebranding (IDLIX → iskanFlix)

### Trigger
- User meminta mengganti nama IDLIX jadi iskanFlix untuk TV dan mobile.

### Steps
a. Rename package systematically:
   ```bash
   # Replace all package declarations systematically
   find /root/idlix-androidtv -name "*.kt" -o -name "*.xml" -o -name "*.kts" | xargs sed -i 's/com\.idlix\./com\.iskanflix\./g'

   # Rename directories
   mv /root/idlix-androidtv/app-tv/src/main/java/com/idlix /root/idlix-androidtv/app-tv/src/main/java/com/iskanflix
   mv /root/idlix-androidtv/app-mobile/src/main/java/com/idlix /root/idlix-androidtv/app-mobile/src/main/java/com/iskanflix
   ```

b. Update string resources di seluruh modul:
   ```bash
   # Contoh replace di strings.xml
   sed -i 's/IDLIX/iskanFlix/g' /root/idlix-androidtv/app-tv/src/main/res/values/strings.xml
   sed -i 's/IDLIX/iskanFlix/g' /root/idlix-androidtv/app-mobile/src/main/res/values/strings.xml
   sed -i 's/IDLIX/iskanFlix/g' /root/idlix-androidtv/app-tv/src/main/res/values-id/strings.xml
   sed -i 's/IDLIX/iskanFlix/g' /root/idlix-androidtv/app-mobile/src/main/res/values-id/strings.xml
   ```

c. Generate asset branding baru via `make_brand_assets.py`:
   ```bash
   cd /root/idlix-androidtv
   python3 make_brand_assets.py
   ```
   Menghasilkan: logo wordmark merah "USER" + "Flix" putih, font Bold, warna #E50914.

d. Commit & push ke GitHub:
   ```bash
   git add .
   git commit -m "rebrand: complete iskanFlix rebranding, assets, and settings locking"
   git push origin main
   ```

### Pitfall
- **Gradle java.home error**: Pastikan `org.gradle.java.home=/opt/jdk21` di `gradle.properties` sebelum build.
- **JDK 17 vs 21**: Install JDK 21 dari Adoptium/Temurin ke `/opt/jdk21`, `update-alternatives --set java /opt/jdk21/bin/java`.
- **Logo terlalu kecil**: Regenerate dengan `make_brand_assets.py` hingga lebar teks <= 92% lebar canvas.
- **Launcher icon margin**: Pastikan margin ~18% kiri/kanan (teks ~63% lebar dari 1024px canvas).

## 3. APK Release Build & Deploy

### Trigger
- User meminta build dan install ke device TV/HP.

### Steps TV
a. Set JDK & Gradle home:
   ```bash
   export JDK_HOME=/opt/jdk21
   export GRADLE_OPTS="-Dorg.gradle.java.home=$JDK_HOME"
   ```

b. Build release:
   ```bash
   cd /root/idlix-androidtv
   ./gradlew assembleRelease --no-daemon
   ```

c. Cek APK di build output:
   ```bash
   ls -la app-tv/build/outputs/apk/release/app-tv-release.apk
   ls -la app-mobile/build/outputs/apk/release/app-mobile-release.apk
   ```

d. Transfer ke device:
   ```bash
   cd /root
   cp app-tv/build/outputs/apk/release/app-tv-release.apk /root/iskanflix-tv-release.apk
   cp app-mobile/build/outputs/apk/release/app-mobile-release.apk /root/iskanflix-mobile-release.apk

   # Connect & install ke TV
   adb connect 192.168.1.220:5555
   adb -s 192.168.1.220:5555 uninstall com.iskanflix.tv
   adb -s 192.168.1.220:5555 install -r /root/iskanflix-tv-release.apk
   ```

### Steps Mobile (jika device terpisel)
a. Install ke device mobile (jika berbeda dari TV):
   ```bash
   adb connect 10.193.238.38:5555
   # Jika device offline, cek kabel/USB atau wait
   adb -s 10.193.238.38:5555 install -r /root/iskanflix-mobile-release.apk
   ```

### Pitfall
- **INSTALL_FAILED_UPDATE_INCOMPATIBLE**: APK signature berbeda dengan versi lama. Harus uninstall dulu baru install.
- **Device offline**: Cek `adb devices`, reconnect, atau cek `adb kill-server && adb start-server`.
- **Lalu-lalunya build lama masih ada**: Hapus APK lama dari `~/` sebelum install baru agar tidak bingung versi mana yang aktif.

## 4. Backend Service Management

### Stop & Disable Backend
```bash
systemctl stop idlix-backend.service
systemctl disable idlix-backend.service --no-pager
```

### Restart Backend setelah IP berubah
```bash
systemctl restart idlix-backend.service
sleep 5
systemctl status idlix-backend.service --no-pager | head -5
```

### Cloudflare Tunnel Status Check
```bash
# Cek health via domain
curl -s -m 5 https://iskanflix.DOMAIN-NENDI-WEB-ID/health 2>&1

# Atau cek status tunnel lokal
curl -s -X GET 'http://127.0.0.1:3010/api/tunnels/accounts/1/tunnels/TUNNEL-ID-MAIN/config' \
  -H 'Authorization: Bearer PFRkIW8aboZSaKCT' | python3 -m json.tool
```

### Pitfall
- **Error 1033**: Akar utama adalah pembatasan jaringan lokal (gateway memblokir outbound port 7844/TCP ke edge Cloudflare), bukan konfigurasi tunnel.
- **QUIC vs HTTP/2**: QUIC gagal di router OpenWrt Clash fake-IP; selalu gunakan `--protocol http2` sebagai fallback.
- **PMTU black hole**: After switch ke HTTP/2, turunkan MTU interface ke 1280 untuk menghindari paket yang terpotong.

## 5. Settings Locking (Release Build Protection)

### Implementation
- Tambah field `BuildConfig.SETTINGS_LOCKED` di `core/data/build.gradle.kts`:
  ```kotlin
  val settingsLocked = BuildConfig.SETTINGS_LOCKED
  ```

- Modifikasi `ApiClient.getBaseUrl()` untuk menghormati field ini:
  ```kotlin
  override fun getBaseUrl(): String {
      if (BuildConfig.SETTINGS_LOCKED) {
          return DEFAULT_BASE_URL  # nilai tetap, tidak boleh diubah user
      }
      return super.getBaseUrl()
  }
  ```

- Modifikasi `SubdlRepository.getApiKey()`:
  ```kotlin
  override fun getApiKey(): String {
      if (BuildConfig.SETTINGS_LOCKED) {
          return DEFAULT_API_KEY  # fallback kaku
      }
      return fetchApiKeyFromConfig()
  }
  ```

- UI Settings menampilkan teks read-only "Server configuration is fixed..." dan menyembunyikan field input saat terkunci.

### Verifikasi
```bash
# Cek di logcat bahwa SETTINGS_LOCKED aktif
adb logcat -s BuildConfig:S *:S

# Coba ubah URL di UI Settings saat release build
# Harusnya menampilkan teks read-only dan tidak bisa menyimpan
```

## 6. Screenshot & Verifikasi Visual

```bash
# Pastikan device terconnect
adb connect 192.168.1.220:5555

# Ambil screenshot
adb -s 192.168.1.220:5555 shell screencap -p /sdcard/tv.png
adb -s 192.168.1.220:5555 pull /sdcard/tv.png /root/tv-screenshot.png
```

### Verifikasi dengan vision_analyze
- Screenshot sehat ~250 KB–1.3 MB; PNG < 3 KB kemungkinan layar blank/hitam.
- Selalu verifikasi `dumpsys activity activities | grep mResumedActivity` menunjukkan `com.iskanflix.tv` sebelum menilai.
- Kirim file PNG ke user dengan format `MEDIA:/absolute/path/to/shot.png`.

## Key Files Reference
- `/root/idlix-androidtv/` — root proyek
- `/root/idlix-androidtv/make_brand_assets.py` — generator asset branding
- `/root/idlix-androidtv/core/data/build.gradle.kts` — BuildConfig fields
- `PATH-TO-GITHUB-PAT` — PAT untuk reuse tanpa re-ask