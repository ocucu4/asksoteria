# Ask Soteria

Sistem pakar rekomendasi produk nutrisi dengan metode Certainty Factor untuk Rumah Sehat Soteria (Jayapura).
Tugas besar mata kuliah Sistem Pakar.

Aplikasi ini merekomendasikan produk berdasarkan tujuan hidup sehat pengguna dan menampilkan tingkat
kecocokannya. Rekomendasi bukan nasihat medis.

> Panduan lengkap (membuat akun admin, data demo, tim pengembang, dan hak cipta) dilengkapi pada tahap dokumentasi.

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
Basis data `ask_soteria.db` dibuat otomatis beserta data awal pada saat pertama dijalankan.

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
