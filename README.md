# Ask Soteria

**Ask Soteria: Sistem Pakar Rekomendasi Produk Nutrisi dengan Metode Certainty Factor** · versi 1.0.0

Aplikasi web sistem pakar yang merekomendasikan produk nutrisi di Rumah Sehat Soteria (Jayapura)
berdasarkan tujuan hidup sehat pelanggan, misalnya menurunkan berat badan, melancarkan pencernaan,
atau merawat kulit. Pengguna memilih tujuan dan seberapa besar kebutuhannya, lalu sistem menghitung
tingkat kecocokan setiap produk dengan metode Certainty Factor. Pemilik toko (pakar) dapat mengelola
produk, tujuan, dan nilai kecocokan lewat halaman admin tanpa mengubah kode.

Tugas besar mata kuliah Sistem Pakar, Program Studi Sistem Informasi.

> Aplikasi ini hanya merekomendasikan produk. Hasilnya adalah tingkat kecocokan, bukan jaminan,
> dan bukan nasihat medis.

## Fitur utama

- **Konsultasi:** pilih satu atau lebih tujuan dengan tingkat kebutuhan (Sangat butuh, Butuh, Sedikit butuh).
- **Hasil rekomendasi:** produk diurutkan menurut tingkat kecocokan (persentase dan label Sangat Sesuai,
  Sesuai, atau Kurang Sesuai), beserta alasan dan peringatan.
- **Lihat perhitungan:** langkah perhitungan Certainty Factor setiap produk, disimpan apa adanya.
- **Member:** daftar dengan email, nomor telepon, dan persetujuan; riwayat konsultasi pribadi; lupa kata sandi lewat email.
- **Tamu:** coba tanpa mendaftar, maksimal 5 konsultasi (diperiksa di server).
- **Admin:** kelola produk, tujuan, dan aturan beserta penilaian pakar; lihat riwayat semua konsultasi dan daftar member.
- **Keamanan:** kata sandi hanya disimpan sebagai hash, perlindungan CSRF, kueri SQL berparameter,
  pemeriksaan kepemilikan data, dan tanpa akun admin bawaan.
- Berjalan tanpa internet: tanpa CDN, font, atau pustaka dari luar.
## Kebutuhan sistem

- Python 3.10 atau lebih baru
- Flask 3.x dan pytest (dipasang dari `requirements.txt`)
- Tidak perlu koneksi internet saat aplikasi berjalan

## Instalasi

Jalankan dari folder proyek.

**Windows (CMD atau PowerShell)**

```bat
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

**macOS / Linux (bash)**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

## Mengaktifkan lingkungan virtual

| Terminal | Perintah |
|---|---|
| CMD | `.venv\Scripts\activate.bat` |
| PowerShell | `.venv\Scripts\Activate.ps1` |
| bash (macOS/Linux) | `source .venv/bin/activate` |
| Git Bash (Windows) | `source .venv/Scripts/activate` |

Jika PowerShell menolak menjalankan `Activate.ps1`, jalankan dulu
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` (hanya berlaku untuk jendela itu).
Setelah aktif, perintah `python` di bawah ini memakai Python dari `.venv`.

## Menjalankan aplikasi

### 1. Atur kunci rahasia (wajib untuk demo)

`ASK_SOTERIA_SECRET` dipakai untuk menandatangani sesi login dan tautan reset kata sandi.
Buat sekali, simpan, dan pakai nilai yang sama setiap kali menjalankan aplikasi:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Lalu atur di terminal yang akan menjalankan aplikasi (ganti `ISI_KUNCI` dengan hasil di atas):

| Terminal | Perintah |
|---|---|
| CMD | `set ASK_SOTERIA_SECRET=ISI_KUNCI` |
| PowerShell | `$env:ASK_SOTERIA_SECRET = "ISI_KUNCI"` |
| bash | `export ASK_SOTERIA_SECRET="ISI_KUNCI"` |

Variabel ini hanya berlaku di jendela terminal tempat ia diatur. Jangan menuliskan kunci ke dalam
kode atau ke repositori.

**Jika tidak diatur**, aplikasi membuat kunci acak setiap kali dijalankan. Akibatnya, setiap kali
aplikasi dimulai ulang, semua orang otomatis keluar dari akunnya (member, tamu, dan admin), sesi
tamu dianggap baru, dan tautan reset kata sandi yang sudah terkirim tidak berlaku lagi.

### 2. Buat akun admin (sekali saja)

Tidak ada akun admin bawaan. Buat lewat terminal (kata sandi tidak tampil saat diketik):

```bash
python db.py buat-admin
```

Isi username (4-30 karakter: huruf, angka, titik, atau garis bawah) dan kata sandi minimal 8 karakter
dua kali. Hanya hash kata sandi yang disimpan. Menjalankan perintah ini lagi dengan username yang sama
menawarkan penggantian kata sandi.

### 3. Jalankan

```bash
python app.py
```

Buka <http://127.0.0.1:5000> di browser. Halaman admin ada di <http://127.0.0.1:5000/admin>.
Hentikan dengan `Ctrl+C`.
Basis data `ask_soteria.db` dibuat otomatis beserta data awal (8 produk, 8 tujuan, 14 aturan) pada saat pertama dijalankan.

## Variabel lingkungan lain (opsional)

| Variabel | Fungsi |
|---|---|
| `ASK_SOTERIA_URL` | Alamat publik aplikasi, misalnya `https://soteria.contoh.id`. Bila diatur, tautan reset kata sandi di email dibuat dari alamat ini. Bila tidak diatur, tautan memakai alamat yang dipakai untuk membuka aplikasi; ini aman untuk demo di laptop (localhost). Atur variabel ini jika aplikasi dibuka dari luar laptop, agar tautan tidak bisa dibelokkan lewat alamat palsu. |
| `ASK_SOTERIA_SMTP_HOST`, `ASK_SOTERIA_SMTP_PORT` (bawaan 587), `ASK_SOTERIA_SMTP_USER`, `ASK_SOTERIA_SMTP_PASS`, `ASK_SOTERIA_SMTP_FROM` | Pengiriman email reset kata sandi lewat SMTP (STARTTLS). Tanpa `ASK_SOTERIA_SMTP_HOST`, isi email beserta tautannya hanya **dicetak di terminal** tempat aplikasi berjalan. |
| `ASK_SOTERIA_DB` | Lokasi berkas basis data lain (bawaan: `ask_soteria.db` di folder proyek). |
| `ASK_SOTERIA_DEBUG` | Isi `1` hanya saat pengembangan di komputer sendiri. Jangan dipakai saat demo. |

Cara mengaturnya sama seperti `ASK_SOTERIA_SECRET` di atas (`set` untuk CMD, `$env:` untuk
PowerShell, `export` untuk bash).

## Menjalankan tes

```bash
python -m pytest
```

Gunakan `python -m pytest` (bukan `pytest` saja) agar selalu memakai Python dari `.venv`.
Tes memakai basis data sementara dan tidak pernah mengirim email sungguhan.

Hasil yang diharapkan: semua tes lulus. Tes mencakup kasus hitungan tangan Certainty Factor (SPEC 12.1)
di `tests/test_cf.py` dan skenario black-box 1-37 (SPEC 12.2) di `tests/test_app.py` dan
`tests/test_admin.py`; nama setiap tes memuat nomor skenarionya (misalnya `test_skenario_10_...`).

## Data demo

**Mencadangkan basis data sebelum demo** (hentikan aplikasi dulu):

| Terminal | Perintah |
|---|---|
| CMD | `copy ask_soteria.db ask_soteria_cadangan.db` |
| PowerShell | `Copy-Item ask_soteria.db ask_soteria_cadangan.db` |
| bash | `cp ask_soteria.db ask_soteria_cadangan.db` |

Untuk memulihkan, salin balik berkas cadangan ke `ask_soteria.db`.

**Kembali ke data awal:** hentikan aplikasi, hapus `ask_soteria.db`, lalu jalankan `python app.py`
lagi. Basis data dibuat ulang dengan data awal; akun admin perlu dibuat ulang dengan
`python db.py buat-admin`, dan semua member serta riwayat konsultasi ikut terhapus.

Perintah `python db.py cek` menampilkan ringkasan isi basis data (jumlah data dan daftar aturan).

**Skenario demo singkat:** sebagai tamu, konsultasi dengan *Menaikkan berat badan* (Sangat butuh):
hanya Formula 1 yang muncul (40,0%). Lalu sebagai admin, buka **Aturan** dan tambahkan
*Menaikkan berat badan* dengan *Herbal Aloe Concentrate (Aloe Vera)*, penilaian **Cocok (0,6)**.
Ulangi konsultasi yang sama: Aloe Vera muncul di urutan pertama (60,0%), tanpa mengubah kode.

## Struktur folder

```
app.py            Aplikasi Flask dan semua route
cf.py             Logika Certainty Factor (tanpa Flask)
db.py             Koneksi SQLite, pembuatan tabel, data awal, perintah buat-admin
mailer.py         Pengiriman email reset kata sandi (SMTP), atau dicetak ke terminal
seed_data.py      Data awal produk, tujuan, dan aturan dari pakar
schema.sql        Skema basis data (9 tabel)
templates/        Halaman Jinja2 (pengguna dan admin/)
static/           style.css (token desain), app.js, img/ (foto produk, opsional)
tests/            Tes pytest
SPEC_Ask_Soteria.md  Spesifikasi lengkap, termasuk ERD dan kamus data (bagian 7)
```

## Keterbatasan

- Pengetahuan berasal dari satu narasumber (pemilik toko). Nilai penilaian dapat diubah lewat halaman admin.
- Batas tamu dilacak dengan cookie, sehingga dapat dilewati dengan menghapus cookie atau memakai peramban lain.
- Email tidak diverifikasi saat pendaftaran; email yang salah ketik membuat akun tidak bisa diatur ulang kata sandinya.
- Tanpa konfigurasi SMTP, tautan reset kata sandi hanya muncul di terminal tempat aplikasi berjalan.

## Tim pengembang dan pakar

- Pengembang: [Nama Anggota]
- Pakar (sumber pengetahuan): pemilik Rumah Sehat Soteria, Jayapura. Nama tempat dan jawaban
  wawancara dipakai dengan izin pemilik untuk keperluan tugas kuliah.

## Hak cipta

Hak cipta © 2026 [Nama Pencipta]. Program komputer ini dibuat untuk tugas besar mata kuliah Sistem Pakar.
Nama produk disebut sebagai teks untuk keperluan rekomendasi; aplikasi ini tidak berafiliasi dengan
pemilik merek produk tersebut.