# Deploy service ke Instabox VM (systemd user unit)

Resep yang sudah terbukti (contoh: freepi-bridge static binary, bansos-router dist).

## Langkah

1. **Pastikan target**: main host (shell lokal) atau VM (`ssh -p 2222 <key>@ssh.instabox.sh`). Cek `hostname` dulu — tiap key mendarat di VM-nya sendiri, bukan error kalau salah host.
2. **Cek arsitektur**: `uname -m` di VM. Static ELF x86-64 dari main host jalan apa adanya; tidak perlu build ulang.
3. **Cek port yang mau dipakai sebelum menulis unit**: `sudo ss -tlnp | grep -E '<port>'` — service platform (`vm-web.service` dsb.) bisa sudah menempati port standar dan di-respawn init kalau dibunuh. Pilih port lain alih-alih melawan unit platform.
4. **Copy binary + config**:
   ```bash
   ssh -p 2222 <key>@ssh.instabox.sh "mkdir -p ~/.local/bin ~/.<app>"
   scp -P 2222 /root/.local/bin/<app> <key>@ssh.instabox.sh:.local/bin/<app>
   scp -P 2222 /root/.<app>/config.env <key>@ssh.instabox.sh:.<app>/config.env
   ```
   Untuk app Node yang dibundle esbuild (bansos-router), `dist/` tidak butuh `node_modules`: clone repo di VM, lalu tar-pipe `dist/` dari VM sumber: `ssh A "tar czf - -C <dir> dist" | ssh B "tar xzf - -C <dir>"`.
5. **Tulis unit** di `~/.config/systemd/user/<app>.service`:
   ```ini
   [Unit]
   Description=<app>
   After=network.target
   [Service]
   Type=simple
   WorkingDirectory=/data/home
   ExecStart=PATH-TO-LOCAL-BIN/<app> start
   Restart=always
   RestartSec=5
   [Install]
   WantedBy=default.target
   ```
6. **Aktifkan**: `systemctl --user daemon-reload && systemctl --user enable --now <app>` lalu `systemctl --user status <app>` + `curl -s localhost:<port>/...` untuk bukti hidup.
7. **Verifikasi tiap VM di batch secara individual** — langkah dalam satu loop SSH bisa gagal diam-diam saat VM sedang cooldown/waking; cek `systemctl is-active` + port listen per VM, jangan anggap loop sukses.
8. **Setelah service hidup, sambungkan ke ingress baru jika user minta domain**: daftarkan upstream di OmniRoute main host (node → connection → activate → sync-models) hanya setelah `curl https://<host>/v1/models` balas 200 dari luar — kalau sync saat hostname masih `000`, koneksi bisa ke-save `test_status='expired'` dan harus di-reset.

## Deploy 9router (gateway AI) via Docker di VM

9router-mibp di main host sudah di-decommission; kalau user minta pasang lagi di VM, pakai image Docker resmi — lebih bersih daripada build Next.js dari source.

```bash
ssh -p 2222 <key>@ssh.instabox.sh "
mkdir -p PATH-TO-WORKSPACE/9router/data && cd PATH-TO-WORKSPACE/9router
SECRET=\$(openssl rand -hex 24); PWD9=\$(openssl rand -hex 9)
cat > .env <<EOF
JWT_SECRET=\$SECRET
INITIAL_PASSWORD=\$PWD9
DATA_DIR=/app/data
PORT=20127
NODE_ENV=production
HOSTNAME=0.0.0.0
AUTH_COOKIE_SECURE=false
REQUIRE_API_KEY=false
BASE_URL=http://localhost:20127
NEXT_PUBLIC_BASE_URL=http://localhost:20127
EOF
chmod 600 .env
cat > docker-compose.yml <<'EOF'
services:
  9router:
    image: mhiqrambhrng/9router-mibp-version:latest
    container_name: 9router
    restart: always
    ports:
      - \"20127:20127\"
    volumes:
      - ./data:/app/data
    env_file:
      - .env
    environment:
      DATA_DIR: /app/data
      PORT: \"20127\"
      HOSTNAME: \"0.0.0.0\"
      NODE_ENV: production
EOF
docker compose pull && docker compose up -d
"
```

Verifikasi: `docker ps | grep 9router` (port `0.0.0.0:20127`), `curl localhost:20127/` → 307 redirect ke `/login`, `/login` → 200, `/v1/models` → 401 "API key required" (berarti jalan & aman). DB SQLite auto-init di `data/db/data.sqlite`.

Pitfall:
- **Pilih image repo yang benar**: `AbangBunglon/9router` (source, master, port 20127) vs repo turunan. Image Docker yang dipakai compose resminya adalah `mhiqrambhrng/9router-mibp-version:latest` — jangan build manual kecuali user minta.
- **Jangan tampilkan `INITIAL_PASSWORD`/`JWT_SECRET` di chat** — generate acak, simpan di `.env` mode 600, arahkan user ke file-nya.
- Healthcheck Docker bisa lama di `starting` walau Next.js sudah `Ready` — vonis dari `curl /login` 200 dan log `Ready in 0ms`, bukan dari status health aqueous.
- Jangan ekspos :20127 ke tunnel tanpa diminta (proses login + API key dulu).

## Pitfall yang bikin gagal

- **HOME VM = `/data/home`, bukan `/data/home/user`.** Menulis unit dengan `/data/home/user` → `status=203/EXEC` (systemd tidak menemukan binary). Pakai `/data/home` atau `$HOME`.
- **Jangan pakai `User=` di unit *user*.** `User=user` pada unit `systemctl --user` membuat service gagal start; unit user sudah berjalan sebagai user itu.
- **Linger wajib** supaya service hidup tanpa login: `loginctl enable-linger user`; verifikasi `loginctl show-user user --property=Linger` → `Linger=yes`. Instabox default sudah `yes`.
- **`systemctl --user` butuh `XDG_RUNTIME_DIR`** — kalau lewat SSH non-login, jalankan dalam satu sesi SSH yang sama (bukan dipisah per perintah) agar sesi user tetap ada.
- **Jangan ekspos port loopback ke tunnel** tanpa diminta. Deploy selesai = service jalan di `127.0.0.1`; tanya dulu sebelum menambah ingress/CNAME.
- **Jangan `pkill -f '<pola>'` di dalam perintah SSH.** Pola itu ikut muncul di command line shell ssh itu sendiri, jadi pkill membunuh sesinya → koneksi putus (`exit 255`) sebelum langkah berikutnya jalan. Ambil PID dari `ss -tlnp` (atau `ps`) lalu `kill <pid>`.
