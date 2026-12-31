# DiskWatch

Dashboard Docker untuk memantau disk lokal dan USB pada Debian 13. Tampilkan kapasitas, penggunaan filesystem yang terpasang, status SMART, suhu, peringatan, dan grafik riwayat suhu.

## Arsitektur

Pengumpul Python berjalan di host melalui timer systemd setiap menit. Pengumpul membaca `lsblk`, `smartctl`, dan statistik filesystem, lalu menulis snapshot JSON secara atomik. Container membaca snapshot melalui mount read-only dan menyimpan riwayat di volume SQLite. Container tidak memerlukan akses langsung ke disk. Pengumpul berjalan sebagai root agar dapat membaca SMART.

## Instalasi Debian 13

Siapkan Docker Engine dan plugin Docker Compose pada server. Pasang dependensi pengumpul:

```sh
sudo apt update
sudo apt install python3 util-linux smartmontools git
```

Clone repositori ini ke `/opt/diskwatch`:

```sh
sudo git clone https://github.com/xtrymind/disk_mgmt.git /opt/diskwatch
cd /opt/diskwatch
sudo install -d -m 0755 /var/lib/diskwatch/collector
sudo install -m 0644 deploy/diskwatch-collect.service deploy/diskwatch-collect.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now diskwatch-collect.timer
sudo systemctl start diskwatch-collect.service
sudo docker compose up -d --build
```

Buka `http://127.0.0.1:8080` di server. Untuk melihat dari komputer lain, gunakan SSH port forwarding yang sudah tersedia, misalnya `ssh -L 8080:127.0.0.1:8080 user@server`, lalu buka alamat tersebut di komputer Anda. Dashboard tidak memiliki autentikasi bawaan. Port bawaan hanya terikat ke loopback host.

## Pengaturan

Ubah variabel di `compose.yaml` lalu jalankan `sudo docker compose up -d`.

| Variabel | Bawaan | Keterangan |
| --- | --- | --- |
| TEMP_LIMIT | 55 | Ambang suhu dalam °C |
| USAGE_LIMIT | 90 | Ambang penggunaan filesystem dalam persen |
| STALE_SECONDS | 180 | Batas usia snapshot sebelum peringatan |
| RETENTION_DAYS | 30 | Lama penyimpanan snapshot |

Grafik mengambil maksimal 1.440 snapshot terakhir. Identitas grafik menggunakan nama perangkat seperti `/dev/sdb`, yang dapat berubah saat USB dicabut atau server dinyalakan ulang. Peringatan ditampilkan di dashboard, tanpa pengiriman notifikasi eksternal.

## Pemeriksaan dan pemecahan masalah

```sh
sudo systemctl status diskwatch-collect.timer
sudo journalctl -u diskwatch-collect.service -n 50
sudo cat /var/lib/diskwatch/collector/snapshot.json
sudo docker compose logs --tail=50
sudo smartctl --scan
```

Sebagian adaptor USB tidak meneruskan SMART. Dashboard menampilkan data yang tersedia dan menandai SMART yang tidak tersedia. Dukungan bergantung pada bridge USB dan tipe disk. Pengumpul menggunakan `--nocheck=standby` untuk menghindari membangunkan disk yang melaporkan mode standby. Kapasitas filesystem hanya tersedia untuk mount aktif yang dapat dibaca host. Disk tanpa mount tetap tercantum.

Untuk menghentikan dashboard gunakan `sudo docker compose down`. Untuk menghentikan pengumpulan gunakan `sudo systemctl disable --now diskwatch-collect.timer`. Volume riwayat tetap tersimpan saat Compose dihentikan.

## Pengembangan

```sh
python3 -m unittest discover -s tests -v
```

Pengujian unit tidak memerlukan disk Linux atau Docker. Pengujian SMART nyata memerlukan server dan adaptor yang mendukungnya.
