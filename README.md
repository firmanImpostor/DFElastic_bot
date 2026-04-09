# Bot Elastic - Analisa EJ

Bot Telegram untuk membaca file upload:
- `.zip`
- `.rar`
- `.txt`
- `.jrn`
- `.file`

Bot akan mencari keyword:
- `4387700`
- `Present ERROR, forced to OK`

Jika ditemukan, bot menampilkan:
- Judul: `Hasil Analisa EJ DF Elastic`
- Semua baris yang mengandung keyword (1 baris per temuan)

## Cara Jalankan

1. Install dependency:
```powershell
pip install -r requirements.txt
```

2. Set token bot Telegram (untuk sesi PowerShell saat ini):
```powershell
$env:TELEGRAM_BOT_TOKEN="ISI_TOKEN_BOT_KAMU"
```

3. Jalankan bot:
```powershell
python bot.py
```

## Keamanan Token

Jika token pernah dibagikan ke orang lain atau tertulis di chat publik, segera rotate token lewat **@BotFather**:
1. Jalankan `/revoke` pada bot terkait.
2. Ambil token baru dengan `/token`.
3. Ganti nilai `TELEGRAM_BOT_TOKEN` dengan token baru.

## Catatan RAR

Untuk membaca `.rar`, library `rarfile` memerlukan tool extractor di sistem, misalnya:
- `unrar`
- atau `bsdtar`

Jika belum ada, proses `.rar` akan gagal dengan pesan error.

## Jalan 24 Jam Tanpa Laptop (VPS + systemd)

Paling simpel: deploy ke VPS Linux (Ubuntu), lalu jalankan sebagai service.

1. Login ke VPS:
```bash
ssh ubuntu@IP_VPS
```

2. Install paket:
```bash
sudo apt update
sudo apt install -y python3 python3-pip unrar
```

3. Upload/copy project ke VPS ke folder `/opt/Bot_Elastic`, lalu install dependency:
```bash
cd /opt/Bot_Elastic
pip3 install -r requirements.txt
```

4. Buat file service:
```bash
sudo cp /opt/Bot_Elastic/bot-elastic.service.example /etc/systemd/system/bot-elastic.service
```

5. Edit service untuk isi token bot:
```bash
sudo nano /etc/systemd/system/bot-elastic.service
```

6. Aktifkan dan jalankan service:
```bash
sudo systemctl daemon-reload
sudo systemctl enable bot-elastic
sudo systemctl start bot-elastic
```

7. Cek status dan log:
```bash
sudo systemctl status bot-elastic
sudo journalctl -u bot-elastic -f
```

Dengan cara ini, bot tetap jalan walau laptop mati.

## Upload ke GitHub (untuk deploy Render)

1. Inisialisasi git (jika belum):
```powershell
cd E:\#work\Bot_Elastic
git init
git add .
git commit -m "Initial commit bot elastic"
```

2. Buat repo kosong di GitHub, lalu push:
```powershell
git branch -M main
git remote add origin https://github.com/USERNAME/NAMA_REPO.git
git push -u origin main
```

## Deploy ke Render (Free)

1. Login ke Render: `https://dashboard.render.com`
2. Pilih `New +` -> `Blueprint`
3. Connect repo GitHub `NAMA_REPO`
4. Render akan baca file `render.yaml`
5. Isi Environment Variable di Render:
   - `TELEGRAM_BOT_TOKEN` = token bot
   - `ALLOWED_GROUP_IDS` = id group (contoh: `-5199163877`)
6. Klik Deploy

Catatan: pada plan free Render, worker bisa mengalami sleep/restart sesuai kebijakan free plan.
