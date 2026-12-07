# Panduan Deploy Ask Soteria ke PythonAnywhere

Panduan ini untuk **demo online** (gratis, HTTPS, data SQLite tersimpan permanen).
Hasil akhir: aplikasi bisa diakses di `https://NAMAUSER.pythonanywhere.com`.

Ganti **`NAMAUSER`** di semua perintah dengan username PythonAnywhere kamu.

---

## 0. Persiapan (sekali saja)

1. Daftar akun gratis di <https://www.pythonanywhere.com> → pilih paket **Beginner (Free)**.
2. Pastikan perubahan terbaru sudah ada di GitHub (`wsgi.py` + pengaturan deploy).
   Repo sudah publik: `https://github.com/ocucu4/asksoteria`.

---

## 1. Ambil kode + pasang dependensi (lewat Bash console)

Buka tab **Consoles → Bash**, lalu jalankan:

```bash
git clone https://github.com/ocucu4/asksoteria.git
cd asksoteria
mkvirtualenv --python=/usr/bin/python3.13 asksoteria-venv
pip install -r requirements.txt
```

> Kalau Python 3.13 belum tersedia, pakai versi tertinggi yang ada
> (mis. `/usr/bin/python3.11`). Aplikasi tidak memakai fitur khusus 3.14.

---

## 2. Siapkan basis data + akun admin demo

Masih di Bash console (virtualenv `asksoteria-venv` sudah aktif setelah `mkvirtualenv`):

```bash
python db.py init          # buat tabel + isi 11 produk/kebutuhan/aturan
python db.py buat-admin    # buat akun admin untuk dosen (ikuti promptnya)
python db.py cek           # (opsional) cek isi basis data
```

Berkas basis data tersimpan di `/home/NAMAUSER/asksoteria/ask_soteria.db` (permanen).

Buat juga **kunci rahasia** yang akan dipakai di langkah 4 — salin hasilnya:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

---

## 3. Buat Web app

1. Tab **Web → Add a new web app → Next**.
2. Pilih **Manual configuration** (BUKAN "Flask").
3. Pilih **Python 3.13** (samakan dengan versi di langkah 1) → Next.

Lalu di halaman konfigurasi Web:

- **Source code:** `/home/NAMAUSER/asksoteria`
- **Working directory:** `/home/NAMAUSER/asksoteria`
- **Virtualenv:** `/home/NAMAUSER/.virtualenvs/asksoteria-venv`

---

## 4. Atur berkas WSGI

Di tab **Web**, klik tautan **WSGI configuration file**
(`/var/www/NAMAUSER_pythonanywhere_com_wsgi.py`). **Hapus seluruh isinya**,
ganti dengan ini (ganti `NAMAUSER` dan tempel kunci rahasia dari langkah 2):

```python
import os
import sys

# Variabel lingkungan aplikasi
os.environ["ASK_SOTERIA_SECRET"] = "TEMPEL_KUNCI_RAHASIA_DI_SINI"
os.environ["ASK_SOTERIA_SECURE"] = "1"
os.environ["ASK_SOTERIA_PROXY"]  = "1"
os.environ["ASK_SOTERIA_URL"]    = "https://NAMAUSER.pythonanywhere.com"

# Jalur proyek
path = "/home/NAMAUSER/asksoteria"
if path not in sys.path:
    sys.path.insert(0, path)

from wsgi import application  # noqa: E402
```

Simpan berkasnya.

---

## 5. (Opsional) Layani berkas statis lebih cepat

Di tab **Web → Static files**, tambahkan:

- **URL:** `/static/`
- **Directory:** `/home/NAMAUSER/asksoteria/static`

---

## 6. Jalankan

Klik tombol hijau **Reload** di tab Web. Buka
`https://NAMAUSER.pythonanywhere.com` — aplikasi sudah live. 🎉

Login admin pakai akun dari langkah 2 → `.../admin/login`.

---

## Memperbarui aplikasi nanti

Setiap ada perubahan kode baru di GitHub:

```bash
cd ~/asksoteria && git pull
```

Lalu klik **Reload** di tab Web.

---

## Catatan untuk demo

- **Email reset kata sandi (keterbatasan demo).** Fitur reset kata sandi sudah
  diimplementasikan sepenuhnya (token sekali-pakai, pesan anti-enumerasi) dan
  lulus pengujian otomatis. Namun pada demo di PythonAnywhere paket gratis,
  pengiriman email **tidak diaktifkan** karena paket gratis membatasi koneksi
  keluar (SMTP) dan `ASK_SOTERIA_SMTP_*` tidak diatur. Akibatnya, saat pengguna
  meminta reset, halaman tetap menampilkan pesan konfirmasi yang benar, tetapi
  email tidak benar-benar terkirim dan tautan reset hanya dicetak ke log server.
  Ini adalah batasan hosting, bukan bug. Untuk email sungguhan, atur
  `ASK_SOTERIA_SMTP_*` di berkas WSGI dan gunakan paket berbayar.
  Untuk demo ke dosen, cukup login dengan akun yang sudah disiapkan.
- **Jika halaman error**, lihat **Error log** di tab Web (tautannya ada di sana).
- **Data demo:** 11 produk + aturan terisi otomatis dari langkah 2. Kamu bisa
  mendaftarkan beberapa akun member contoh lewat halaman Daftar agar dosen
  langsung melihat alur konsultasi & riwayat.
