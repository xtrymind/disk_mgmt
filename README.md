# DiskWatch

Dashboard Docker untuk memantau disk lokal dan USB pada Debian 13. Tampilkan kapasitas, penggunaan filesystem yang terpasang, status SMART, suhu, peringatan, dan grafik riwayat suhu.

## Arsitektur

Pengumpul Python berjalan di host melalui timer systemd setiap menit. Pengumpul membaca `lsblk`, `smartctl`, dan statistik filesystem, lalu menulis snapshot JSON secara atomik. Container membaca snapshot melalui mount read-only dan menyimpan riwayat SQLite di `data/history`. Container tidak memerlukan akses langsung ke disk. Pengumpul berjalan sebagai root agar dapat membaca SMART.

## Instalasi Debian 13

Siapkan Docker Engine dan plugin Docker Compose pada server. Pasang dependensi pengumpul:

```sh
sudo apt update
sudo apt install python3 util-linux smartmontools git
```

Clone repositori ini ke folder lokal pilihan Anda, misalnya `~/disk_mgmt`:

```sh
git clone https://github.com/xtrymind/disk_mgmt.git
cd disk_mgmt
bash deploy/install.sh
sudo docker compose up -d --build
```

Folder proyek boleh berada di lokasi lokal mana pun. Skrip instalasi memakai lokasi absolut folder tersebut untuk layanan systemd dan membuat `data/collector` serta `data/history` di dalamnya. Skrip memasang definisi layanan dan timer di `/etc/systemd/system`. Jika folder proyek dipindahkan, jalankan ulang skrip instalasi dari lokasi baru.

Buka `http://127.0.0.1:8092` di server. Dari PC pada jaringan yang sama, buka `http://IP_SERVER:8092`, misalnya `http://192.168.1.50:8092` jika itu alamat server Anda. Port 8092 dipublikasikan pada semua antarmuka host. Dashboard tidak memiliki autentikasi bawaan, sehingga gunakan hanya pada jaringan tepercaya dan hindari akses dari internet.

Jika tidak dapat dibuka dari PC, pastikan alamat IP server benar, PC dapat menjangkau server, dan container berjalan dengan `sudo docker compose ps`. Periksa juga apakah port 8092 dapat dijangkau dari jaringan PC.

Setelah memperbarui kode, bangun ulang container dengan `sudo docker compose up -d --build`.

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
sudo cat data/collector/snapshot.json
sudo docker compose logs --tail=50
sudo smartctl --scan
```

Sebagian adaptor USB tidak meneruskan SMART. Dashboard menampilkan data yang tersedia dan menandai SMART yang tidak tersedia. Dukungan bergantung pada bridge USB dan tipe disk. Pengumpul menggunakan `--nocheck=standby` untuk menghindari membangunkan disk yang melaporkan mode standby. Kapasitas filesystem hanya tersedia untuk mount aktif yang dapat dibaca host. Disk tanpa mount tetap tercantum.

Dashboard menampilkan alasan peringatan dari status keluar SMART dan atribut yang melaporkan kegagalan. Log kesalahan atau self-test dapat berisi catatan lama meskipun status kesehatan saat ini lulus. Untuk melihat rincian asli pada disk tertentu, jalankan `sudo smartctl -a /dev/sdb` di host dengan nama perangkat yang sesuai.

Setelah menarik pembaruan, jalankan `sudo systemctl start diskwatch-collect.service` dan `sudo docker compose up -d --build` dari folder proyek untuk memperbarui snapshot dan dashboard.

Untuk menghentikan dashboard gunakan `sudo docker compose down`. Untuk menghentikan pengumpulan gunakan `sudo systemctl disable --now diskwatch-collect.timer`. Riwayat tetap tersimpan di `data/history` saat Compose dihentikan.

## Pengembangan

```sh
python3 -m unittest discover -s tests -v
```

Pengujian unit tidak memerlukan disk Linux atau Docker. Pengujian SMART nyata memerlukan server dan adaptor yang mendukungnya.
