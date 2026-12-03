# SPEC — Ask Soteria (versi 8)
Sistem Pakar Rekomendasi Produk Nutrisi (Certainty Factor) · Python + Flask + SQLite

> **Cara pakai:** taruh file ini di root folder proyek, lalu kerjakan bertahap sesuai bagian 14 (urutan kerja). Setelah tiap tahap, jalankan tes dan tunjukkan hasilnya sebelum lanjut. Jangan menambah klaim produk di luar yang tertulis di spec ini.

**Perubahan dari versi 1:** framework diputuskan Flask biasa (Jinja2, tanpa React); halaman admin dengan login dan riwayat konsultasi menjadi wajib (mengikuti slide Pertemuan 14); rencana pengujian ditambahkan.
**Perubahan di versi 3:** ditambah akun member dan riwayat pribadi.
**Perubahan di versi 4:** (1) pendaftaran member mewajibkan **email dan nomor telepon**; (2) pengunjung harus memilih jalur masuk, daftar, atau **Coba sebagai Tamu** (maksimal 5 konsultasi, setelah itu wajib menjadi member); (3) fitur **lupa kata sandi** lewat email; (4) basis data menjadi sembilan tabel (tambahan `pengguna` dan `tamu`).
**Perubahan di versi 5:** ditambah bagian 16 (luaran akhir dan pengumpulan, mengikuti Pertemuan 14–15: pengujian lima lapis, dokumentasi, manual book, demo, HKI); bagian 13, 14, dan 15 disesuaikan. Tenggat pengumpulan: **5 Desember 2026 di Edlink**.
**Perubahan di versi 6:** bagian 11 (Desain tampilan) ditulis ulang menjadi sistem desain berkesan **premium** (token warna dan tipografi, komponen, gerak, aksesibilitas, larangan, dan cara memeriksa); struktur folder, urutan kerja (langkah 9), dan kriteria selesai disesuaikan.
**Perubahan di versi 7:** (1) angka desimal ditampilkan dengan koma (mis. 89,6%, 0,896); (2) `POST /hasil` menyimpan konsultasi lalu mengarahkan ke `GET /hasil/<id>` (memuat ulang halaman tidak menggandakan data), dengan pemeriksaan kepemilikan untuk member dan tamu; (3) tabel `hasil_konsultasi` mendapat kolom `rincian` (JSON langkah perhitungan) sehingga hasil dan "Lihat perhitungan" di riwayat ditampilkan dari data tersimpan apa adanya, tanpa menghitung ulang; (4) skenario uji 33–35 ditambahkan di 12.2.
**Perubahan di versi 8:** (1) perlindungan CSRF untuk semua form POST (token acak di sesi, hidden field, perbandingan aman waktu, tanpa dependensi baru); (2) variabel opsional `ASK_SOTERIA_URL` untuk alamat tautan reset kata sandi; (3) akibat `ASK_SOTERIA_SECRET` yang tidak diatur dicatat di bagian 10; (4) skenario uji 36–37 ditambahkan di 12.2 dan langkah 10 bagian 14 mencakup skenario 1–37.

---

## 1. Ringkasan

**Ask Soteria** adalah aplikasi web sistem pakar yang merekomendasikan produk nutrisi Herbalife di **Rumah Sehat Soteria (Jayapura)** berdasarkan tujuan hidup sehat pelanggan (misalnya menurunkan berat badan, melancarkan pencernaan, merawat kulit). Pengguna memilih satu atau lebih tujuan dan seberapa besar kebutuhannya, lalu sistem menghitung tingkat kecocokan setiap produk memakai metode **Certainty Factor (CF)**. Pemilik toko (pakar) dapat mengelola produk, kebutuhan, dan nilai CF lewat halaman admin tanpa mengubah kode.

- Mata kuliah: Sistem Pakar (Sistem Informasi, semester 5). Tugas besar kelompok. Tenggat: 5 Desember 2026.
- Sumber pengetahuan pakar: wawancara dan form dengan pemilik Rumah Sehat Soteria (9 November 2026). Pemilik sudah mengizinkan nama tempat dan jawabannya dipakai untuk tugas kuliah.
- Tiga jenis pengguna:
  - **Tamu**: pengunjung yang memilih "Coba sebagai Tamu" tanpa mendaftar. Mendapat **maksimal 5 kali konsultasi**. Setelah itu wajib mendaftar atau login sebagai member. Tamu tidak punya riwayat pribadi.
  - **Member**: pelanggan yang mendaftar (username, email, nomor telepon, kata sandi) dan login. Konsultasinya tidak dibatasi dan tersimpan di akunnya (menu "Riwayat Saya").
  - **Admin**: pemilik toko atau pegawai, dengan login terpisah. Mengelola data, melihat seluruh riwayat dan daftar member.
- Pengunjung yang belum memilih salah satu jalur (login, daftar, atau tamu) tidak dapat membuka halaman konsultasi dan diminta memilih terlebih dahulu. Beranda dan halaman tentang tetap terbuka untuk umum.

### Batasan yang WAJIB dipatuhi di seluruh aplikasi
1. Aplikasi ini **merekomendasikan produk**, **bukan mendiagnosis penyakit**. Jangan pernah memakai kata "diagnosa", "penyakit", "gejala", "menyembuhkan", "mengobati", atau "obat" sebagai klaim.
2. Produk adalah suplemen/makanan nutrisi, **bukan obat**.
3. Jangan menulis klaim kesehatan baru. Deskripsi produk hanya yang ada di bagian 5.
4. Setiap halaman hasil menampilkan peringatan di bagian 8.
5. Hasil adalah "tingkat kecocokan", bukan jaminan hasil.
6. Data pribadi hanya yang diperlukan. Akun member menyimpan **username, email, nomor telepon, kata sandi (hash), dan nama tampilan opsional**. Karena riwayat konsultasi berisi kebutuhan yang terkait kesehatan (misalnya persendian atau sulit BAB) dan kini melekat pada identitas member, sistem wajib: (a) meminta **persetujuan eksplisit** saat pendaftaran, (b) hanya menampilkan data ke pemiliknya dan admin, (c) tidak pernah menampilkan email atau nomor telepon di halaman publik atau kepada member lain, dan (d) tidak menyimpan data kesehatan selain kebutuhan yang dipilih dan hasilnya. Tujuan penggunaan email dan nomor telepon (sudah diputuskan): (1) pemulihan akun, dan (2) agar Rumah Sehat Soteria dapat menghubungi member. Kedua tujuan ini wajib tertulis jelas di teks persetujuan. Kontak dari toko hanya boleh terkait layanan atau produk Rumah Sehat Soteria, bukan dibagikan ke pihak lain.

---

## 2. Teknologi

| Bagian | Pilihan |
|---|---|
| Bahasa | Python 3.10+ |
| Framework | Flask dengan template Jinja2 (render di server). **Tanpa React atau framework JS.** |
| Database | SQLite via modul bawaan `sqlite3` (tanpa ORM). Aktifkan `PRAGMA foreign_keys = ON` pada setiap koneksi. |
| Frontend | HTML + CSS biasa, responsif untuk HP. Boleh sedikit JavaScript biasa (misalnya menampilkan pilihan tingkat saat kartu dicentang). |
| Keamanan | `werkzeug.security` untuk hash kata sandi, `flask.session` untuk login, `itsdangerous` (ikut terpasang bersama Flask) untuk token reset kata sandi |
| Email | `smtplib` bawaan Python (SMTP). Tanpa konfigurasi SMTP, tautan dicetak ke terminal (mode pengembangan). |
| Tes | `pytest` |

Dependensi minimal: `Flask`, `pytest`. (Werkzeug ikut terpasang bersama Flask.) Jangan menambah dependensi lain tanpa alasan.

---

## 3. Struktur folder

```
ask_soteria/
├── app.py                  # Flask app dan semua route
├── cf.py                   # logika Certainty Factor (murni, tanpa Flask)
├── db.py                   # koneksi SQLite, init_db(), seed, buat admin
├── mailer.py               # kirim email (SMTP), fallback cetak ke terminal
├── seed_data.py            # data basis pengetahuan (bagian 5 dan 6)
├── schema.sql              # skema tabel (bagian 7)
├── templates/
│   ├── base.html           # kerangka bersama + menu
│   ├── _ikon.html          # makro ikon SVG inline (tanpa pustaka ikon)
│   ├── index.html          # beranda
│   ├── konsultasi.html     # form pilih tujuan
│   ├── hasil.html          # hasil rekomendasi + "Lihat perhitungan"
│   ├── daftar.html         # pendaftaran member
│   ├── masuk.html          # login member
│   ├── lupa_sandi.html     # form email untuk reset kata sandi
│   ├── reset_sandi.html    # form kata sandi baru dari tautan email
│   ├── batas_tamu.html     # halaman "batas percobaan tamu habis"
│   ├── riwayat.html        # riwayat konsultasi milik member (daftar + detail)
│   ├── produk.html         # daftar produk
│   ├── tentang.html        # tentang aplikasi dan kelompok
│   └── admin/
│       ├── login.html
│       ├── dashboard.html
│       ├── produk.html     # daftar + tambah/ubah produk
│       ├── kebutuhan.html  # daftar + tambah/ubah kebutuhan
│       ├── aturan.html     # daftar + tambah/ubah/hapus aturan CF
│       ├── riwayat.html    # daftar + detail konsultasi
│       └── member.html     # daftar member (hanya baca)
├── static/
│   ├── style.css           # token desain di awal berkas (bagian 11.2)
│   └── img/                # foto produk (opsional)
├── tests/
│   ├── test_cf.py
│   └── test_app.py
├── requirements.txt
└── README.md
```

---

## 4. Konsep Certainty Factor di aplikasi ini

### 4.1 Istilah
- **Kebutuhan** (pengganti "gejala"): tujuan hidup sehat yang dipilih pengguna.
- **Produk** (pengganti "penyakit"/hipotesis): hasil rekomendasi.
- **Aturan**: pasangan kebutuhan → produk beserta **CF pakar**.

### 4.2 CF pakar (dari pemilik toko)
Pemilik menilai kecocokan tiap tujuan dengan tiga tingkat. Kita petakan ke angka:

| Penilaian pemilik | CF pakar |
|---|---|
| Cocok sekali (hampir selalu dikasih dan pelanggan puas) | **0.8** |
| Cocok (sering dikasih) | **0.6** |
| Kadang cocok (hanya untuk sebagian orang) | **0.4** |

> Angka 0.8/0.6/0.4 adalah kesepakatan kelompok untuk mengubah penilaian kualitatif menjadi angka. Pemilik hanya memilih tingkatnya.

### 4.3 CF pengguna

| Pilihan di form | CF pengguna |
|---|---|
| Sangat butuh | **1.0** |
| Butuh | **0.6** |
| Sedikit butuh | **0.2** |

### 4.4 Rumus
Untuk setiap aturan yang terpenuhi:

```
CF_aturan = CF_pakar × CF_pengguna
```

Jika satu produk muncul dari lebih dari satu kebutuhan, gabungkan berurutan:

```
CF_gabungan = CF_lama + CF_baru × (1 − CF_lama)
```

Semua nilai dibulatkan ke 6 desimal di setiap langkah (`round(x, 6)`) agar perbandingan ambang tidak kena galat floating point.

### 4.5 Interpretasi

| Nilai CF akhir | Label |
|---|---|
| > 0.8 | Sangat Sesuai |
| 0.5 sampai 0.8 | Sesuai |
| < 0.5 | Kurang Sesuai |

Nilai persis 0.8 masuk "Sesuai". Tampilkan juga persentase (`CF × 100`, satu desimal).

### 4.6 Urutan hasil
CF akhir turun → jumlah kebutuhan yang terpenuhi turun → nama produk A–Z. Hanya produk dengan CF > 0 yang ditampilkan.

### 4.7 Pseudocode

```
FUNGSI hitung_cf(pilihan, aturan):
    skor ← kosong ; jumlah ← kosong ; langkah ← kosong
    UNTUK setiap (kebutuhan, cf_user) DI pilihan:
        UNTUK setiap (produk, cf_pakar) DI aturan[kebutuhan]:
            nilai ← bulatkan(cf_pakar × cf_user, 6)
            JIKA produk BELUM ADA di skor:
                skor[produk] ← nilai
            LAINNYA:
                lama ← skor[produk]
                skor[produk] ← bulatkan(lama + nilai × (1 − lama), 6)
            jumlah[produk] ← jumlah[produk] + 1
            catat langkah (produk, kebutuhan, cf_pakar, cf_user, nilai, skor[produk])
    hasil ← produk dengan skor > 0, diberi label interpretasi
    URUTKAN hasil menurut (skor turun, jumlah turun, nama A–Z)
    KEMBALIKAN hasil dan langkah
```

`langkah` dipakai untuk fitur "Lihat perhitungan" (penjelasan).

### 4.8 Implementasi acuan (`cf.py`)

```python
def interpretasi(nilai):
    nilai = round(nilai, 6)
    if nilai > 0.8:
        return "Sangat Sesuai"
    elif nilai >= 0.5:
        return "Sesuai"
    return "Kurang Sesuai"


def hitung_cf(pilihan, aturan, nama_produk):
    """
    pilihan     : {kode_kebutuhan: cf_pengguna}  mis. {"K01": 1.0, "K05": 0.6}
    aturan      : {kode_kebutuhan: {kode_produk: cf_pakar}}
    nama_produk : {kode_produk: nama}  (untuk pengurutan A-Z)
    return      : (hasil terurut, langkah)
    """
    skor, jumlah, langkah = {}, {}, []
    for kode_k, cf_user in pilihan.items():
        for kode_p, cf_pakar in aturan.get(kode_k, {}).items():
            nilai = round(cf_pakar * cf_user, 6)
            if kode_p not in skor:
                skor[kode_p] = nilai
            else:
                lama = skor[kode_p]
                skor[kode_p] = round(lama + nilai * (1 - lama), 6)
            jumlah[kode_p] = jumlah.get(kode_p, 0) + 1
            langkah.append({"produk": kode_p, "kebutuhan": kode_k,
                            "cf_pakar": cf_pakar, "cf_user": cf_user,
                            "nilai": nilai, "gabungan": skor[kode_p]})
    hasil = [{"kode": p, "cf": v, "persen": round(v * 100, 1),
              "label": interpretasi(v), "jumlah_kebutuhan": jumlah[p]}
             for p, v in skor.items() if v > 0]
    hasil.sort(key=lambda x: (-x["cf"], -x["jumlah_kebutuhan"],
                              nama_produk.get(x["kode"], x["kode"])))
    return hasil, langkah
```

---

## 5. Data produk

Sumber: jawaban pemilik. Kolom `deskripsi` ditulis netral. **Jangan diubah atau ditambah klaimnya.**

| Kode | Nama | Bentuk | Deskripsi singkat (tampilkan) | Jenis |
|---|---|---|---|---|
| P01 | Formula 1 (Shake) | Bubuk | Nutrisi pengganti makan yang menjadi paket dasar. Bisa dipakai siapa saja yang ingin menurunkan, menaikkan, atau menjaga berat badan, atau sekadar ingin makan sehat. | rekomendasi |
| P02 | Teh Thermo (Herbal Tea Concentrate) | Bubuk | Teh dari biji-bijian yang membantu metabolisme tubuh bekerja lebih lancar. | rekomendasi |
| P03 | Herbal Aloe Concentrate (Aloe Vera) | Botol (cair) | Minuman sari lidah buaya, biasa dipakai untuk menjaga kebersihan dan kelancaran pencernaan. | rekomendasi |
| P04 | Teh Energi (N.R.G. Tea) | Bubuk | Teh yang dipakai untuk menambah energi. | rekomendasi |
| P05 | Mixed Fiber | Bubuk | Serat tambahan, disarankan jika pelanggan sulit buang air besar. | rekomendasi |
| P06 | Collagen Plus Powder (Kolagen) | Bubuk | Nutrisi kolagen untuk merawat kulit dan menjaga persendian. | rekomendasi |
| P07 | Personalized Protein Powder (PPP) | Bubuk | Tambahan protein yang dicampur ke dalam minuman untuk melengkapi kebutuhan pelanggan. | **tambahan** |
| P08 | Herbalifeline | Kapsul | Suplemen kapsul minyak ikan Omega-3. | **info** |

**Jenis produk:**
- `rekomendasi` — ikut dihitung CF dan boleh dihubungkan ke kebutuhan lewat aturan.
- `tambahan` (P07) — **tidak dihitung CF**. Tampilkan sebagai kotak "Tambahan opsional" di halaman hasil jika F1 (P01) muncul dengan label Sesuai atau lebih, khusus bila pengguna memilih K01, K02, atau K03. Teks: *"Tambahan opsional: Personalized Protein Powder (PPP) dapat dicampurkan ke dalam shake. Tanyakan ke penjual untuk takarannya."*
- `info` (P08) — **tidak dihitung CF**, hanya tampil di halaman Daftar Produk. Pemilik menyebut produk ini terkait kesehatan jantung, tetapi klaim itu urusan dokter. **Jangan** menuliskan klaim jantung di aplikasi. Tampilkan dengan peringatan: *"Konsultasikan dengan dokter sebelum mengonsumsi produk ini, terutama jika Anda memiliki kondisi jantung atau sedang dalam pengobatan."*

Info tambahan (halaman produk, opsional): rasa Formula 1 yang paling disukai pelanggan adalah **vanila**, karena bisa dicampur dengan berbagai buah segar (misalnya pisang, buah naga, atau buah musiman) sesuai stok.

---

## 6. Data kebutuhan dan aturan

### 6.1 Kebutuhan

| Kode | Nama tampilan |
|---|---|
| K01 | Menurunkan berat badan |
| K02 | Menaikkan berat badan |
| K03 | Menjaga berat badan |
| K04 | Hidup sehat saja |
| K05 | Melancarkan pencernaan (sulit BAB) |
| K06 | Menjaga persendian |
| K07 | Merawat kulit |
| K08 | Menambah energi |

> Jumlah kebutuhan bisa bertambah lewat halaman admin. Kode kebutuhan baru dibuat otomatis (K09, K10, dst.).

### 6.2 Aturan (kebutuhan → produk, CF pakar)

| Kebutuhan | Produk | Penilaian pemilik | CF pakar |
|---|---|---|---|
| K01 Menurunkan BB | P01, P02, P03 | Cocok sekali | 0.8 |
| K02 Menaikkan BB | P01 | Kadang cocok | 0.4 |
| K03 Menjaga BB | P01, P02 | Cocok sekali | 0.8 |
| K04 Hidup sehat saja | P01, P02, P03 | Cocok | 0.6 |
| K05 Pencernaan | P03, P05 | Cocok sekali | 0.8 |
| K06 Persendian | P06 | Kadang cocok | 0.4 |
| K07 Kulit | P06 | Kadang cocok | 0.4 |
| K08 Energi | P04 | Cocok | 0.6 |

Catatan desain: penilaian pemilik berlaku **per kebutuhan**, bukan per produk, sehingga produk dalam satu kebutuhan bisa bernilai sama. Peringkat antarproduk baru terbedakan saat pengguna memilih beberapa kebutuhan.

`seed_data.py` berisi data bagian 5 dan 6, dimuat oleh `init_db()` (idempoten, tidak menggandakan data jika dijalankan ulang).

---

## 7. Basis data

### 7.1 Skema (`schema.sql`)

```sql
CREATE TABLE IF NOT EXISTS kebutuhan (
    id_kebutuhan   INTEGER PRIMARY KEY AUTOINCREMENT,
    kode           TEXT NOT NULL UNIQUE,
    nama_kebutuhan TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS produk (
    id_produk   INTEGER PRIMARY KEY AUTOINCREMENT,
    kode        TEXT NOT NULL UNIQUE,
    nama_produk TEXT NOT NULL,
    bentuk      TEXT NOT NULL,
    deskripsi   TEXT NOT NULL,
    jenis       TEXT NOT NULL CHECK (jenis IN ('rekomendasi','tambahan','info')),
    foto        TEXT
);

CREATE TABLE IF NOT EXISTS aturan (
    id_aturan    INTEGER PRIMARY KEY AUTOINCREMENT,
    id_kebutuhan INTEGER NOT NULL REFERENCES kebutuhan(id_kebutuhan) ON DELETE CASCADE,
    id_produk    INTEGER NOT NULL REFERENCES produk(id_produk) ON DELETE CASCADE,
    cf_pakar     REAL NOT NULL CHECK (cf_pakar > 0 AND cf_pakar <= 1),
    UNIQUE (id_kebutuhan, id_produk)
);

CREATE TABLE IF NOT EXISTS pengguna (
    id_pengguna   INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    email         TEXT NOT NULL UNIQUE,          -- disimpan huruf kecil
    no_telp       TEXT NOT NULL,                 -- dinormalisasi, mis. 628123456789
    password_hash TEXT NOT NULL,
    nama_tampilan TEXT,
    setuju_pada   TEXT NOT NULL,                 -- waktu persetujuan data pribadi
    dibuat        TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS tamu (
    id_tamu     INTEGER PRIMARY KEY AUTOINCREMENT,
    token       TEXT NOT NULL UNIQUE,            -- acak, disimpan di sesi peramban
    jumlah_coba INTEGER NOT NULL DEFAULT 0 CHECK (jumlah_coba >= 0),
    dibuat      TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS konsultasi (
    id_konsultasi INTEGER PRIMARY KEY AUTOINCREMENT,
    id_pengguna   INTEGER REFERENCES pengguna(id_pengguna) ON DELETE CASCADE,
    id_tamu       INTEGER REFERENCES tamu(id_tamu) ON DELETE CASCADE,
    tanggal       TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    CHECK ((id_pengguna IS NULL) + (id_tamu IS NULL) = 1)   -- tepat satu pemilik
);

CREATE TABLE IF NOT EXISTS detail_konsultasi (
    id_detail     INTEGER PRIMARY KEY AUTOINCREMENT,
    id_konsultasi INTEGER NOT NULL REFERENCES konsultasi(id_konsultasi) ON DELETE CASCADE,
    id_kebutuhan  INTEGER NOT NULL REFERENCES kebutuhan(id_kebutuhan),
    cf_user       REAL NOT NULL CHECK (cf_user > 0 AND cf_user <= 1)
);

CREATE TABLE IF NOT EXISTS hasil_konsultasi (
    id_hasil      INTEGER PRIMARY KEY AUTOINCREMENT,
    id_konsultasi INTEGER NOT NULL REFERENCES konsultasi(id_konsultasi) ON DELETE CASCADE,
    id_produk     INTEGER NOT NULL REFERENCES produk(id_produk),
    nilai_cf      REAL NOT NULL,
    kategori      TEXT NOT NULL,
    rincian       TEXT NOT NULL DEFAULT '[]'    -- JSON langkah perhitungan CF produk ini
);

CREATE TABLE IF NOT EXISTS admin (
    id_admin      INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
```

### 7.2 Relasi (ERD)
- `kebutuhan` 1 — N `aturan` · `produk` 1 — N `aturan`
- `konsultasi` 1 — N `detail_konsultasi` · `kebutuhan` 1 — N `detail_konsultasi`
- `konsultasi` 1 — N `hasil_konsultasi` · `produk` 1 — N `hasil_konsultasi`
- `pengguna` 1 — N `konsultasi` · `tamu` 1 — N `konsultasi` (setiap konsultasi dimiliki tepat satu: member atau tamu).
- `admin` berdiri sendiri (untuk login admin).

Catatan: struktur mengikuti slide Pertemuan 13 (penyakit/gejala/aturan/konsultasi/detail_konsultasi/admin), dengan penyesuaian: istilah diganti ke produk/kebutuhan, ditambah `hasil_konsultasi` karena satu konsultasi menghasilkan beberapa produk, dan ditambah `pengguna` (akun member, pengganti kolom `nama_pengguna` pada slide) serta `tamu` (pelacak batas 5 percobaan).

### 7.3 Kamus data (ringkas)

| Tabel | Kolom | Tipe | Keterangan |
|---|---|---|---|
| kebutuhan | id_kebutuhan | INTEGER PK | Kunci primer |
| | kode | TEXT UNIQUE | K01, K02, … |
| | nama_kebutuhan | TEXT | Nama yang tampil di form |
| produk | id_produk | INTEGER PK | Kunci primer |
| | kode, nama_produk, bentuk, deskripsi | TEXT | Data produk |
| | jenis | TEXT | rekomendasi / tambahan / info |
| | foto | TEXT NULL | Nama file di static/img |
| aturan | id_aturan | INTEGER PK | Kunci primer |
| | id_kebutuhan, id_produk | INTEGER FK | Pasangan kebutuhan dan produk (unik) |
| | cf_pakar | REAL | 0 < nilai ≤ 1 |
| pengguna | id_pengguna | INTEGER PK | Akun member |
| | username | TEXT UNIQUE | Nama pengguna untuk login |
| | email | TEXT UNIQUE | Untuk pemulihan kata sandi; huruf kecil |
| | no_telp | TEXT | Nomor telepon, dinormalisasi ke awalan 62 |
| | password_hash | TEXT | Hash, bukan kata sandi asli |
| | nama_tampilan | TEXT NULL | Nama yang ditampilkan (opsional) |
| | setuju_pada | TEXT | Waktu persetujuan penggunaan data pribadi |
| | dibuat | TEXT | Waktu pendaftaran |
| tamu | id_tamu | INTEGER PK | Satu pengunjung tamu |
| | token | TEXT UNIQUE | Penanda acak di sesi peramban |
| | jumlah_coba | INTEGER | Jumlah konsultasi yang sudah dipakai (maks. 5) |
| | dibuat | TEXT | Waktu sesi tamu dibuat |
| konsultasi | id_konsultasi | INTEGER PK | Satu kali konsultasi |
| | id_pengguna | INTEGER FK NULL | Pemilik jika member |
| | id_tamu | INTEGER FK NULL | Pemilik jika tamu (tepat satu dari dua kolom ini terisi) |
| | tanggal | TEXT | Waktu konsultasi |
| detail_konsultasi | id_detail | INTEGER PK | |
| | id_konsultasi, id_kebutuhan | INTEGER FK | Kebutuhan yang dipilih |
| | cf_user | REAL | 0.2 / 0.6 / 1.0 |
| hasil_konsultasi | id_hasil | INTEGER PK | |
| | id_konsultasi, id_produk | INTEGER FK | Produk yang keluar |
| | nilai_cf, kategori | REAL, TEXT | Nilai akhir dan labelnya |
| | rincian | TEXT (JSON) | Langkah perhitungan produk ini saat konsultasi disimpan (kebutuhan, nama kebutuhan, CF pakar, CF pengguna, CF aturan, CF gabungan); dipakai untuk "Lihat perhitungan" tanpa menghitung ulang |
| admin | id_admin | INTEGER PK | |
| | username, password_hash | TEXT | Hash, bukan kata sandi asli |

---

## 8. Teks peringatan (tampilkan di hasil.html dan produk.html)

> **Penting:** Rekomendasi ini hanya berdasarkan pengalaman pemilik toko dan bukan nasihat medis. Produk ini bukan obat. Ibu hamil, anak kecil, orang yang punya alergi, atau yang sedang minum obat dari dokter sebaiknya berkonsultasi dengan dokter terlebih dahulu.

Pemilik sudah menyetujui kalimat peringatan versi singkat ("Produk ini bukan obat. Ibu hamil, anak kecil, orang yang punya alergi, atau yang sedang minum obat dari dokter sebaiknya berkonsultasi dengan dokter terlebih dahulu."). Kalimat pembuka tambahan boleh dipertahankan atau dibuang.

---

## 9. Halaman dan alur

### 9.1 Halaman pengguna

**Akses.** Ada tiga jalur identitas: *member* (login), *tamu* (maksimal 5 konsultasi), atau belum memilih. Pengunjung yang belum memilih hanya dapat membuka halaman publik; halaman konsultasi mengarahkannya ke beranda dengan pesan "Silakan masuk, daftar, atau coba sebagai tamu."

Halaman publik (tanpa identitas):

| Route | Metode | Fungsi |
|---|---|---|
| `/` | GET | Beranda: nama aplikasi, penjelasan singkat, peringatan singkat, dan tiga tombol: **Masuk**, **Daftar**, **Coba sebagai Tamu (5 kali)** |
| `/tentang` | GET | Tentang aplikasi: tujuan, sumber pengetahuan, metode CF, anggota kelompok (placeholder) |
| `/daftar` | GET, POST | Pendaftaran member (aturan di 9.1.2). Berhasil → otomatis login. |
| `/masuk` | GET, POST | Login member dengan username atau email. Gagal → pesan "Nama pengguna atau kata sandi salah." (tanpa membedakan mana yang salah). |
| `/lupa-sandi` | GET, POST | Form email untuk reset kata sandi (alur di 9.1.3) |
| `/reset/<token>` | GET, POST | Form kata sandi baru dari tautan email |
| `/tamu` | POST | Mulai sesi tamu (aturan di 9.1.1), lalu arahkan ke `/konsultasi` |

Halaman yang memerlukan identitas (member **atau** tamu aktif):

| Route | Metode | Fungsi |
|---|---|---|
| `/konsultasi` | GET | Form: kebutuhan (dari database) dalam bentuk kartu/checkbox. Tiap kebutuhan yang dicentang menampilkan pilihan "Sangat butuh / Butuh / Sedikit butuh" (default: Butuh). Minimal 1 kebutuhan. Untuk tamu tampil "Sisa percobaan: X dari 5". |
| `/hasil` | POST | Hitung CF dan simpan konsultasi (`id_pengguna` untuk member, `id_tamu` untuk tamu) beserta `rincian` perhitungan. Untuk tamu, `jumlah_coba` bertambah 1. Lalu arahkan ke `GET /hasil/<id>`. |
| `/hasil/<id>` | GET | Tampilkan hasil konsultasi dari data tersimpan. **Hanya pemiliknya:** member dicocokkan dengan `id_pengguna`, tamu dengan `id_tamu` dari sesinya; selain itu 404. Memuat ulang halaman tidak menyimpan konsultasi baru. |
| `/produk` | GET | Daftar semua produk (termasuk P07 dan P08). Untuk member, tiap kartu tertaut ke halaman detailnya. |
| `/produk/<kode>` | GET | **Khusus member** (`member_required`): detail satu produk (foto, deskripsi, dan tujuan hidup sehat yang cocok dari basis aturan, tanpa skor persen). Publik dan tamu diarahkan ke `/masuk`. |

Khusus member (wajib login member; tanpa login diarahkan ke `/masuk`):

| Route | Metode | Fungsi |
|---|---|---|
| `/keluar` | POST | Keluar dari akun member |
| `/riwayat` | GET | Daftar konsultasi **milik akun itu sendiri** (terbaru di atas): tanggal, kebutuhan yang dipilih, produk teratas |
| `/riwayat/<id>` | GET | Detail satu konsultasi: pilihan, hasil, dan perhitungan, ditampilkan dari data tersimpan (`rincian`) apa adanya tanpa menghitung ulang. **Hanya boleh dibuka oleh pemiliknya.** Konsultasi milik akun lain atau milik tamu → halaman "Tidak ditemukan" (404). |
| `/profil` | GET | Halaman Profil & Pengaturan: data akun (username, email, telepon, nama tampilan, tanggal bergabung), form ubah kata sandi, dan hapus akun. |
| `/profil` | POST | Simpan perubahan email, nomor telepon, dan nama tampilan (validasi sama seperti pendaftaran; username tidak bisa diubah). |
| `/profil/sandi` | POST | Ubah kata sandi: wajib memasukkan kata sandi saat ini yang benar, lalu kata sandi baru + konfirmasi (minimal 8 karakter). Sesi tetap masuk. |
| `/profil/hapus` | POST | Hapus akun permanen: wajib konfirmasi kata sandi; menghapus pengguna beserta seluruh konsultasinya (ON DELETE CASCADE), lalu keluar. |

Navigasi: tamu melihat "Daftar" dan "Masuk" serta sisa percobaan; member melihat nama tampilan (atau username, tertaut ke halaman Profil), "Riwayat Saya", "Produk", dan "Keluar". Di halaman hasil, tamu melihat ajakan: "Daftar atau masuk agar hasil konsultasi tersimpan di Riwayat Saya dan tanpa batas percobaan."

#### 9.1.1 Aturan tamu (batas 5 percobaan)
- Batas ditulis sebagai konstanta `BATAS_TAMU = 5`.
- `/tamu` membuat baris `tamu` baru dengan `token` acak (`secrets.token_urlsafe`) lalu menyimpan `id_tamu` di sesi. Jika sesi sudah memuat tamu yang sah, lanjutkan tamu yang sama dan jangan membuat yang baru.
- Percobaan dihitung saat konsultasi **berhasil disimpan** di `/hasil`. Pengiriman yang gagal validasi tidak mengurangi percobaan.
- Penghitung (`jumlah_coba`) disimpan di server, **bukan** di cookie, supaya tidak bisa diubah pengguna.
- Jika `jumlah_coba ≥ BATAS_TAMU`, `/konsultasi` dan `/hasil` menampilkan halaman "Batas percobaan tamu sudah habis" dengan tombol **Daftar** dan **Masuk**. Tidak ada konsultasi baru yang disimpan.
- Saat tamu mendaftar atau login, sesi tamu dihapus. Konsultasi tamu sebelumnya tidak dipindahkan ke akun.
- **Keterbatasan (catat di laporan):** pelacakan memakai cookie sehingga dapat dilewati dengan menghapus cookie atau memakai peramban lain. Pembatasan berdasarkan alamat IP sengaja tidak dipakai karena banyak pengguna berbagi IP yang sama (jaringan kampus atau toko) dan akan memblokir demo. Ini cukup untuk lingkup tugas.

#### 9.1.2 Aturan pendaftaran member
- **Username:** 4–30 karakter, huruf/angka/titik/garis bawah, unik tanpa membedakan huruf besar-kecil. Duplikat ditolak: "Username sudah dipakai."
- **Email:** format valid, disimpan huruf kecil, unik. Duplikat ditolak: "Email sudah terdaftar."
- **Nomor telepon:** boleh ditulis `08…`, `+62…`, atau `62…`; hanya angka setelah normalisasi; panjang 10–14 digit. Disimpan dalam bentuk `62…`. Format tidak valid ditolak.
- **Kata sandi:** minimal 8 karakter dan harus sama dengan isian konfirmasi.
- **Nama tampilan:** opsional.
- **Persetujuan:** kotak centang wajib: "Saya setuju email dan nomor telepon saya digunakan untuk pemulihan akun dan untuk dihubungi oleh Rumah Sehat Soteria, tidak dibagikan ke pihak lain, dan saya memahami bahwa rekomendasi ini bukan nasihat medis." Tanpa centang, pendaftaran ditolak. Waktu persetujuan disimpan di `setuju_pada`.
- Verifikasi email saat pendaftaran tidak dibuat (di luar lingkup). Akibatnya, email yang salah ketik membuat akun itu tidak bisa direset.

#### 9.1.4 Profil & Pengaturan member
- `/profil` hanya untuk member yang sudah masuk. Menampilkan nama tampilan, username (tidak bisa diubah, menjadi identitas masuk), email, nomor telepon, dan tanggal bergabung.
- **Ubah data:** email, nomor telepon, dan nama tampilan divalidasi dengan aturan yang sama seperti pendaftaran (9.1.2); email baru harus tetap unik (tidak bentrok dengan akun lain).
- **Ubah kata sandi:** memerlukan kata sandi saat ini yang benar; kata sandi baru mengikuti aturan 9.1.2 (minimal 8 karakter, sama dengan konfirmasi). Sesi tetap masuk setelah berhasil.
- **Hapus akun:** memerlukan konfirmasi kata sandi. Menghapus akun dan seluruh riwayat konsultasinya secara permanen (memenuhi bagian 1 butir 6d: data kesehatan tidak tertinggal), lalu sesi dibersihkan dan pengguna diarahkan ke beranda.

#### 9.1.3 Alur lupa kata sandi
1. Pengguna membuka `/lupa-sandi` dan mengisi email.
2. Sistem **selalu** menampilkan pesan yang sama, baik email terdaftar maupun tidak: "Jika email terdaftar, tautan untuk mengatur ulang kata sandi telah dikirim. Periksa kotak masuk dan folder spam." (mencegah orang menebak email yang terdaftar).
3. Jika email cocok, buat token dengan `URLSafeTimedSerializer(SECRET_KEY, salt="reset-sandi")` berisi `{"id": id_pengguna, "h": 12 karakter terakhir password_hash}`, lalu kirim email berisi tautan `/reset/<token>`. Token berlaku **30 menit**.
4. `/reset/<token>`: muat token dengan `max_age=1800` dan pastikan `h` masih sama dengan `password_hash` saat ini. Karena hash berubah setelah kata sandi diganti, token otomatis **hanya bisa dipakai sekali**. Token rusak, kedaluwarsa, atau sudah terpakai → "Tautan tidak valid atau sudah kedaluwarsa." beserta tautan ke `/lupa-sandi`.
5. Form menerima kata sandi baru dan konfirmasi (aturan sama seperti pendaftaran). Berhasil → simpan hash baru, `session.clear()`, arahkan ke `/masuk` dengan pesan "Kata sandi berhasil diubah."
6. **Pengiriman email** (`mailer.py`): memakai `smtplib` dengan STARTTLS. Konfigurasi lewat variabel lingkungan `ASK_SOTERIA_SMTP_HOST`, `ASK_SOTERIA_SMTP_PORT`, `ASK_SOTERIA_SMTP_USER`, `ASK_SOTERIA_SMTP_PASS`, `ASK_SOTERIA_SMTP_FROM`. Tanpa konfigurasi (pengembangan lokal), tautan **dicetak ke terminal** saja, tidak ditampilkan di halaman web. Jangan menuliskan kredensial SMTP di kode.
7. Isi email singkat: salam, tautan reset, masa berlaku 30 menit, dan kalimat "Abaikan email ini jika Anda tidak meminta reset."

### 9.2 Halaman admin (wajib login)

| Route | Metode | Fungsi |
|---|---|---|
| `/admin/login` | GET, POST | Form login. Gagal → pesan "Nama pengguna atau kata sandi salah." (tanpa membedakan mana yang salah). |
| `/admin/logout` | POST | Keluar dan hapus sesi |
| `/admin` | GET | Dashboard: jumlah produk, kebutuhan, aturan, konsultasi, dan member |
| `/admin/produk` | GET, POST | Daftar, tambah, ubah produk |
| `/admin/kebutuhan` | GET, POST | Daftar, tambah, ubah kebutuhan |
| `/admin/aturan` | GET, POST | Daftar, tambah, ubah, hapus aturan beserta CF pakar |
| `/admin/riwayat` | GET | Daftar 50 konsultasi terakhir dari **semua** pengguna (kolom pemilik: username member atau "Tamu"); klik untuk melihat detail pilihan dan hasil |
| `/admin/member` | GET | Daftar member (hanya baca): username, nama tampilan, email, nomor telepon, tanggal daftar, jumlah konsultasi. Kata sandi tidak pernah ditampilkan. Username tertaut ke halaman detail. |
| `/admin/member/<id>` | GET | Detail satu member (hanya baca): data kontak lengkap dan riwayat konsultasinya (tiap baris tertaut ke detail di `/admin/riwayat`). |

Semua route `/admin/*` (kecuali login) dilindungi: tanpa sesi login → arahkan ke `/admin/login`.

### 9.3 Halaman hasil menampilkan
1. Ringkasan pilihan pengguna (kebutuhan + tingkat).
2. Kartu produk terurut: nama, bentuk, deskripsi singkat, persentase kecocokan, label, dan alasan (mis. "Cocok untuk: Menurunkan berat badan, Melancarkan pencernaan").
3. Kotak "Tambahan opsional" PPP bila syarat di bagian 5 terpenuhi.
4. Peringatan bagian 8.
5. Bagian "Lihat perhitungan" (collapsible): langkah CF per produk dari `langkah` (bagian 4.7). Ini menjawab "mengapa produk ini muncul?" dan penting untuk presentasi.
6. Tombol "Konsultasi lagi".

### 9.4 Halaman admin Aturan (dirancang untuk orang awam)
- Tabel: kebutuhan, produk, penilaian ("Cocok sekali", "Cocok", "Kadang cocok") beserta angkanya.
- Form tambah/ubah: pilih kebutuhan (dropdown), pilih produk (dropdown, **hanya produk berjenis `rekomendasi`**), pilih penilaian (dropdown tiga tingkat: 0.8 / 0.6 / 0.4). Tersedia opsi "Angka lain" yang membuka kolom angka.
- Validasi di server: `0 < cf_pakar ≤ 1`, pasangan kebutuhan-produk tidak boleh ganda. Nilai di luar rentang (misalnya 1.5) ditolak dengan pesan: "Nilai harus lebih dari 0 dan paling besar 1."
- Bahasa antarmuka sederhana, tanpa istilah teknis. Tombol besar. Setelah simpan, tampilkan pesan "Berhasil disimpan."

### 9.5 Kasus tepi (pengguna)
- Tidak ada kebutuhan dipilih → kembali ke form dengan pesan "Pilih minimal satu tujuan."
- Kode kebutuhan atau nilai CF yang tidak valid di POST → abaikan dan tampilkan pesan galat sopan (validasi di server, jangan percaya form).
- Tidak ada produk dengan CF > 0 → "Belum ada produk yang cocok. Silakan tanyakan langsung ke penjual."
- Tamu yang sudah memakai 5 percobaan membuka `/konsultasi` atau mengirim `/hasil` → halaman "Batas percobaan tamu sudah habis" (bagian 9.1.1).
- Pengunjung tanpa identitas membuka `/konsultasi` atau `/hasil` → diarahkan ke beranda dengan pesan memilih jalur. Halaman `/produk` terbuka untuk umum (lihat langkah 6).

---

## 10. Keamanan dan konfigurasi
- `SECRET_KEY` dibaca dari variabel lingkungan (`ASK_SOTERIA_SECRET`). Jika tidak ada, buat acak saat start untuk pengembangan. Jangan menuliskan kunci di kode. Untuk demo, `ASK_SOTERIA_SECRET` **wajib diatur tetap**; tanpa itu kunci berganti setiap aplikasi dimulai ulang sehingga semua sesi (member, tamu, admin) dan tautan reset kata sandi yang sudah terkirim tidak berlaku lagi. Cara mengaturnya untuk CMD, PowerShell, dan bash ditulis di README.
- `ASK_SOTERIA_URL` (opsional): alamat publik aplikasi (http/https). Bila diatur, tautan reset kata sandi di email dibuat dari alamat ini sehingga tidak bisa dibelokkan lewat header Host palsu. Bila tidak diatur, dipakai alamat permintaan (aman untuk demo di localhost).
- **CSRF:** setiap form POST (publik, member, dan admin, termasuk `/tamu` dan `/keluar`) memuat hidden field `csrf_token` berisi token acak yang disimpan di sesi. Server memeriksa setiap POST dengan `hmac.compare_digest`; token yang tidak ada atau tidak cocok ditolak dengan 403. Tanpa pustaka tambahan.
- **Tidak ada akun admin bawaan dengan kata sandi tetap di kode.** Akun dibuat lewat perintah `python db.py buat-admin` yang meminta username dan kata sandi di terminal, lalu menyimpan hash (`generate_password_hash`).
- Login memakai `check_password_hash`. Sesi admin: `session["admin_id"]`; sesi member: `session["pengguna_id"]`. Dua kunci ini **terpisah**: login sebagai member tidak memberi akses admin. Tambahkan dekorator `admin_required` untuk semua route admin dan `member_required` untuk `/riwayat`.
- **Kepemilikan data:** setiap query riwayat member harus memfilter `id_pengguna` dari sesi (`WHERE id_konsultasi = ? AND id_pengguna = ?`). Jangan hanya mengandalkan id di URL, supaya member tidak bisa membuka riwayat orang lain dengan menebak nomor.
- Kata sandi member: minimal 8 karakter, disimpan sebagai hash (`generate_password_hash`), tidak pernah ditampilkan atau dicatat di log. Pemulihan kata sandi mengikuti alur 9.1.3.
- Email dan nomor telepon member tidak boleh muncul di halaman member lain, di log, atau di URL. Hanya admin (`/admin/member`) dan pemilik akun yang dapat melihatnya.
- Respons `/lupa-sandi` harus identik untuk email terdaftar dan tidak terdaftar. Token reset kedaluwarsa dalam 30 menit dan sekali pakai.
- Batas tamu diperiksa di **server** pada setiap `/konsultasi` dan `/hasil`, bukan hanya disembunyikan di tampilan.
- Konfigurasi SMTP dan `SECRET_KEY` hanya dari variabel lingkungan, tidak ada di repositori.
- Setelah login atau daftar, panggil `session.clear()` lalu isi sesi baru (mencegah sesi lama terbawa).
- Semua perubahan data admin memakai method POST (bukan GET). Kueri SQL memakai parameter (`?`), jangan menyusun string SQL dari input.
- `debug=False` untuk penggunaan umum (demo ke pengguna). `debug=True` hanya saat pengembangan di komputer sendiri.
- Escape otomatis Jinja2 dibiarkan aktif. Jangan memakai filter `|safe` pada input pengguna.

---

## 11. Desain tampilan (kesan premium)

Tujuan: aplikasi terasa seperti layanan konsultasi nutrisi kelas atas, yaitu tenang, rapi, lega, dan tepercaya. Kesan premium datang dari ketelitian (ruang kosong, tipografi, konsistensi), bukan dari hiasan. Seluruh aturan di bagian ini tetap tunduk pada **Batasan** di bagian 1.

### 11.1 Prinsip
1. **Lega.** Spasi besar, satu aksi utama per layar, tidak ada halaman yang terasa padat.
2. **Tenang.** Warna sedikit dan satu aksen. Tanpa gradien mencolok, tanpa bayangan tebal, tanpa emoji.
3. **Konsisten.** Semua warna, ukuran huruf, jarak, dan radius berasal dari token di bagian atas `static/style.css`. Jangan menulis warna atau ukuran literal di luar token.
4. **Jujur.** Tidak ada citra yang menyiratkan klaim obat (lihat 11.6).
5. **Mandiri dan cepat.** Tanpa CDN, tanpa font atau library eksternal, tanpa framework CSS/JS, karena demo dari laptop mungkin tanpa internet. Ikon berupa SVG inline lewat makro di `templates/_ikon.html`.

### 11.2 Token desain (di awal `static/style.css`, dalam `:root`)

**Warna**

| Token | Nilai | Dipakai untuk |
|---|---|---|
| `--latar` | `#F6F8F5` | Latar halaman |
| `--permukaan` | `#FFFFFF` | Kartu, form |
| `--teks` | `#1B2621` | Teks utama |
| `--teks-redup` | `#56635B` | Teks sekunder (kontras tetap ≥ 4,5:1 di atas `--latar`) |
| `--garis` | `#DCE3DD` | Garis tipis dan batas kartu |
| `--hijau-900` | `#12372A` | Judul, hover tombol utama |
| `--hijau-700` | `#1F5A43` | Tombol utama, tautan, fokus, kartu terpilih |
| `--hijau-100` | `#E3EEE7` | Latar lembut, chip, kartu terpilih |
| `--aksen` | `#A87A2B` | Hiasan tipis saja (garis peringkat 1). **Bukan untuk teks kecil**, kontrasnya kurang. |
| `--sangat-sesuai` | teks `#1F5A43` di latar `#E3EEE7` | Label "Sangat Sesuai" |
| `--sesuai` | teks `#6B4E0E` di latar `#F6ECD0` | Label "Sesuai" |
| `--kurang-sesuai` | teks `#4A5650` di latar `#ECEFEC` | Label "Kurang Sesuai" |
| `--galat` | teks `#8F2D22` di latar `#FBE9E6` | Pesan galat |
| `--peringatan` | teks `#5C4710` di latar `#FBF4E4`, garis `#E5D3A5` | Kotak peringatan bagian 8 |

Label hasil selalu berupa **warna sekaligus teks** (jangan hanya warna).

**Tipografi** (tanpa unduhan)
- Judul: `"Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif`, berat 600, `letter-spacing: -0.01em`, `text-wrap: balance`.
- Isi dan antarmuka: `system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif`.
- Angka persentase dan tabel: `font-variant-numeric: tabular-nums`.
- Skala: 14 · 16 · 18 · 22 · 28 · `clamp(32px, 6vw, 48px)`. Isi 16px dengan `line-height: 1.6`. Lebar baris teks paling besar `68ch`. Label huruf kapital kecil diberi `letter-spacing: 0.06em`.
- Opsional: bila kelompok menaruh berkas font `.woff2` di `static/fonts/`, boleh dipasang lewat `@font-face` dengan `font-display: swap` dan tetap memakai tumpukan di atas sebagai cadangan. Jangan memuat dari internet.

**Jarak, bentuk, bayangan**
- Skala jarak: 4 · 8 · 12 · 16 · 24 · 32 · 48 · 72 px. Gunakan `gap` pada flex/grid, bukan margin berlapis.
- Radius: kartu 12px, tombol 10px, chip 999px.
- Bayangan hanya untuk kartu hasil dan hover: `0 1px 2px rgba(18,55,42,.06), 0 8px 24px rgba(18,55,42,.06)`.
- Kontainer paling lebar 1080px, ditengahkan; sisi kiri-kanan minimal 16px.

### 11.3 Komponen
- **Navigasi.** Tinggi 64px, lengket di atas, garis bawah tipis. Kiri: wordmark "Ask Soteria" (huruf serif) dengan baris kecil "oleh Rumah Sehat Soteria". Kanan: menu sesuai peran (tamu, member, admin). Di HP menu dilipat ke tombol menu memakai `<details>` tanpa JavaScript.
- **Beranda.** Satu judul serif besar, satu paragraf pendek, tiga tombol: **Daftar** (utama), **Masuk** (sekunder), **Coba sebagai Tamu (5 kali)** (tautan teks). Di bawahnya tiga langkah berurutan (Pilih tujuan → Atur tingkat → Lihat rekomendasi) dan peringatan singkat. Boleh ada motif daun abstrak SVG inline berkontras rendah di latar hero.
- **Form konsultasi.** Kebutuhan berupa kartu besar (grid 2 kolom di desktop, 1 kolom di HP), seluruh area kartu bisa diklik, tinggi minimal 56px. Kartu terpilih: batas `--hijau-700`, latar `--hijau-100`, tanda centang SVG. Pilihan tingkat ("Sangat butuh / Butuh / Sedikit butuh") berupa kontrol tiga segmen (radio bergaya), bukan dropdown, yang muncul di dalam kartu terpilih. Tombol **Lihat Rekomendasi** menempel di bawah layar pada HP dan menampilkan jumlah pilihan ("3 tujuan dipilih"); tombol nonaktif bila belum ada pilihan. Untuk tamu, tampilkan sisa percobaan dengan tenang di atas form.
- **Halaman hasil.** Baris chip ringkasan pilihan di atas. Setiap produk adalah kartu peringkat: tile foto atau monogram 1:1, nama produk (serif), chip bentuk, **persentase besar** (format angka mengikuti bagian 4), meter horizontal tipis (6px) yang terisi sesuai persentase, label teks berwarna, dan chip "Cocok untuk: …". Peringkat 1 diberi garis tipis `--aksen` di sisi atas kartu dan penanda "Paling sesuai" hanya bila berlabel Sangat Sesuai atau Sesuai; bila berlabel Kurang Sesuai, kartunya tampil biasa tanpa penanda dan garis. Kotak "Tambahan opsional" (PPP) tampil terpisah dari daftar peringkat, dengan batas putus-putus dan latar `--hijau-100`. Kotak peringatan memakai ikon informasi (bukan tanda bahaya), teks minimal 14px, dan tidak boleh tersembunyi.
- **Lihat perhitungan.** Elemen `<details>` bergaya rapi. Isinya tabel per produk (aturan, CF pakar, CF pengguna, CF aturan, CF gabungan) dengan angka tabular. Tabel lebar discroll di dalam wadahnya sendiri pada HP.
- **Tombol.** Tinggi minimal 48px. Utama: latar `--hijau-700`, teks putih, hover `--hijau-900`. Sekunder: batas `--hijau-700`, latar transparan. Fokus keyboard: `outline: 3px solid var(--hijau-700); outline-offset: 2px`, **tidak pernah dihilangkan**.
- **Formulir akun (daftar, masuk, lupa/reset sandi).** Label di atas kolom, kolom tinggi 48px, pesan galat tepat di bawah kolom berupa teks (bukan hanya warna merah), tombol "Tampilkan kata sandi", kotak persetujuan besar dengan teks lengkap di sampingnya.
- **Pesan singkat (flash).** Pita tipis di atas konten dengan ikon dan teks, mengikuti warna `--hijau-100` (berhasil), `--galat` (galat), atau `--peringatan` (info).
- **Halaman admin.** Memakai token yang sama tetapi lebih padat: navigasi tab di atas, tabel bergaris tipis dengan baris selang-seling halus, tombol aksi besar, bahasa sederhana. Setelah simpan tampil "Berhasil disimpan."
- **Foto produk.** Bila `foto` kosong, tampilkan tile `--hijau-100` dengan huruf awal produk berhuruf serif besar. Jangan memakai gambar pihak lain.
- **Kaki halaman.** Nama aplikasi, nomor versi (v1.0.0), peringatan singkat, tautan Tentang.

### 11.4 Gerak
- Hanya transisi 120–200 ms pada warna, batas, dan perpindahan kecil; membuka `<details>` boleh halus.
- Meter persentase terisi sekali (sekitar 400 ms) saat halaman hasil muncul. Tidak ada animasi yang berulang.
- Terapkan `@media (prefers-reduced-motion: reduce)` yang mematikan semua gerak.

### 11.5 Responsif dan aksesibilitas
- Titik ubah: 480 · 768 · 1100 px. Rancang dari lebar HP dulu (mobile-first).
- Target sentuh minimal 44×44 px. Kontras teks minimal 4,5:1 (WCAG AA).
- `<html lang="id">`, urutan heading benar (satu `h1` per halaman), semua kolom punya `<label>`, gambar dan ikon bermakna punya teks alternatif, ikon hiasan `aria-hidden="true"`.
- Persentase dan label hasil dapat dibaca pembaca layar (mis. `aria-label="Tingkat kecocokan 89,6 persen, Sangat Sesuai"`).
- Tidak ada gulir horizontal pada lebar 360 px; hanya tabel lebar yang boleh digulir di wadahnya sendiri.
- Mode gelap tidak dibuat (di luar lingkup).

### 11.6 Yang dilarang
- Emoji, ikon pil, kapsul, palang medis, stetoskop, detak jantung, atau foto orang sakit dan gambar sebelum-sesudah.
- Kata atau tampilan yang menjanjikan hasil ("terbukti", "100%", "pasti"), penghitung waktu, pemicu urgensi, popup, dan karusel yang berputar sendiri.
- Logo atau merek pihak lain yang tidak ada izinnya (nama produk cukup berupa teks).
- Warna atau ukuran yang ditulis langsung di luar token.

### 11.7 Cara memeriksa
- Ambil tangkapan layar halaman beranda, konsultasi, hasil, dan admin pada lebar 360 px, 768 px, dan 1280 px. Gambar yang sama dipakai untuk manual book (bagian 16.4).
- Matikan koneksi internet, muat ulang semua halaman: tampilan harus identik.
- Periksa kontras dengan DevTools; targetkan skor Accessibility Lighthouse ≥ 90.
- Pindai hanya dengan keyboard (Tab/Enter): semua tombol dan kartu dapat dijangkau dan fokusnya terlihat.

---

## 12. Pengujian

### 12.1 Tes otomatis logika CF (`tests/test_cf.py`)
Gunakan aturan bagian 6.2. Nilai berikut sudah dihitung dan diverifikasi.

| # | Input pilihan | Hasil yang diharapkan |
|---|---|---|
| 1 | K01=1.0, K05=0.6 | P03 = **0.896** (Sangat Sesuai); P01 = 0.8 (Sesuai); P02 = 0.8 (Sesuai); P05 = **0.48** (Kurang Sesuai) |
| 2 | K06=1.0, K07=1.0 | Hanya P06 = **0.64** (Sesuai) |
| 3 | K03=0.2 | P01 = 0.16, P02 = 0.16, keduanya Kurang Sesuai |
| 4 | K01=1.0, K03=1.0, K04=1.0 | P01 = **0.984**, P02 = **0.984**, P03 = **0.92**, semuanya Sangat Sesuai |
| 5 | K08=0.6, K01=0.2 | P04 = 0.36 (urutan pertama), P01 = P02 = P03 = 0.16 |
| 6 | `{}` (kosong) | list kosong |
| 7 | `{"K99": 1.0}` | list kosong, tanpa error |
| 8 | Batas ambang | `interpretasi(0.8)` = "Sesuai", `interpretasi(0.5)` = "Sesuai", `interpretasi(0.499999)` = "Kurang Sesuai", `interpretasi(0.800001)` = "Sangat Sesuai" |

Contoh langkah tes 1: P03 dari K01 = 0.8 × 1.0 = 0.8; dari K05 = 0.8 × 0.6 = 0.48; gabungan = 0.8 + 0.48 × (1 − 0.8) = **0.896**.

### 12.2 Skenario black-box aplikasi (`tests/test_app.py` dan uji manual)

| No | Skenario dan input | Hasil yang diharapkan |
|---|---|---|
| 1 | Konsultasi: K01 = Sangat butuh, K05 = Butuh | Aloe vera 89,6% (Sangat Sesuai) di urutan pertama |
| 2 | Konsultasi tanpa memilih kebutuhan | Pesan "Pilih minimal satu tujuan." |
| 3 | POST dengan kode kebutuhan tidak dikenal | Ditolak dengan pesan sopan, tidak error |
| 4 | Konsultasi valid | Satu baris baru di `konsultasi`, `detail_konsultasi`, dan `hasil_konsultasi` |
| 5 | Buka `/admin` atau `/admin/aturan` tanpa login | Diarahkan ke `/admin/login` |
| 6 | Login dengan kata sandi salah | Pesan "Nama pengguna atau kata sandi salah." |
| 7 | Admin mengisi CF pakar 1.5 | Ditolak dengan pesan "Nilai harus lebih dari 0 dan paling besar 1." |
| 8 | Admin menambah aturan ganda (kebutuhan + produk sama) | Ditolak dengan pesan |
| 9 | Hasil memuat produk jenis `tambahan` atau `info` dalam perhitungan | Tidak terjadi (hanya produk `rekomendasi` dihitung) |
| 10 | **Skenario demo:** admin menambah aturan baru (misalnya K02 → P03), lalu konsultasi K02 | Hasil konsultasi ikut berubah (P03 muncul) tanpa mengubah kode |
| 11 | Daftar member dengan username yang sudah dipakai | Ditolak dengan pesan "Username sudah dipakai." |
| 12 | Daftar dengan kata sandi kurang dari 8 karakter, atau dua isian kata sandi berbeda | Ditolak dengan pesan yang jelas |
| 13 | Member login lalu berkonsultasi | Baris `konsultasi` memiliki `id_pengguna` milik member; muncul di `/riwayat` |
| 14 | Tamu berkonsultasi | Hasil tampil; baris `konsultasi` memiliki `id_tamu` terisi dan `id_pengguna` kosong; `jumlah_coba` bertambah 1; tidak muncul di riwayat member mana pun |
| 15 | Buka `/riwayat` tanpa login member | Diarahkan ke `/masuk` |
| 16 | Member A membuka `/riwayat/<id>` milik member B (atau milik tamu) | 404, tidak menampilkan isi |
| 17 | Login sebagai member, lalu buka `/admin` | Diarahkan ke `/admin/login` (member bukan admin) |
| 18 | Admin membuka `/admin/riwayat` | Terlihat konsultasi semua pengguna, termasuk yang berstatus "Tamu" |
| 19 | Pengunjung tanpa identitas membuka `/konsultasi` | Diarahkan ke beranda dengan pesan memilih jalur |
| 20 | Klik "Coba sebagai Tamu" | `/konsultasi` terbuka dengan tulisan "Sisa percobaan: 5 dari 5" |
| 21 | Tamu menyelesaikan 5 konsultasi valid | Kelima berhasil; sisa percobaan menjadi 0 |
| 22 | Tamu mencoba konsultasi ke-6 (GET `/konsultasi` atau POST `/hasil`) | Ditolak, halaman batas tamu tampil; tidak ada baris `konsultasi` baru |
| 23 | Tamu mengirim konsultasi tanpa kebutuhan | Ditolak dan percobaan **tidak** berkurang |
| 24 | Daftar dengan email tidak valid, atau email yang sudah terdaftar | Ditolak dengan pesan |
| 25 | Daftar dengan nomor telepon tidak valid (huruf, terlalu pendek) | Ditolak. Nomor `0812…`, `+62812…`, dan `62812…` tersimpan sebagai `62812…` |
| 26 | Daftar tanpa mencentang persetujuan | Ditolak |
| 27 | `/lupa-sandi` dengan email terdaftar dan email tidak terdaftar | Pesan di layar sama; email terkirim (dites dengan tiruan/mock) hanya untuk email terdaftar |
| 28 | Buka tautan reset yang valid, ganti kata sandi, lalu buka tautan yang sama lagi | Kata sandi berubah; pemakaian kedua ditolak (sekali pakai) |
| 29 | Tautan reset kedaluwarsa (lebih dari 30 menit) atau token diubah | Ditolak dengan pesan "Tautan tidak valid atau sudah kedaluwarsa." |
| 30 | Setelah reset, login dengan kata sandi lama dan baru | Lama gagal, baru berhasil |
| 31 | Member berkonsultasi lebih dari 5 kali | Tidak dibatasi |
| 32 | Admin membuka `/admin/member`; lalu coba tanpa login admin | Daftar member tampil; tanpa login admin diarahkan ke `/admin/login` |
| 33 | Setelah konsultasi, halaman hasil dimuat ulang beberapa kali | Hasil tetap tampil; tidak ada baris `konsultasi` baru dan `jumlah_coba` tamu tidak bertambah lagi |
| 34 | Member atau tamu membuka `/hasil/<id>` milik pengguna lain (menebak nomor) | 404, tidak menampilkan isi |
| 35 | Admin mengubah CF aturan atau nama kebutuhan, lalu hasil lama dibuka lagi | Hasil dan "Lihat perhitungan" tetap seperti saat konsultasi disimpan |
| 36 | POST ke form mana pun (publik, member, admin) tanpa `csrf_token` atau dengan token salah | Ditolak 403, tidak ada data yang berubah; alur normal dari form tetap berjalan |
| 37 | `ASK_SOTERIA_URL` diatur, lalu permintaan reset dikirim dengan header Host lain | Tautan di email memakai alamat dari `ASK_SOTERIA_URL`, bukan host permintaan |

### 12.3 Validasi pakar (akurasi)
Dilakukan bersama pemilik toko, misalnya lewat Google Form atau WA, tidak harus tatap muka.
1. Susun 10–20 kasus pelanggan (kombinasi kebutuhan dan tingkatnya). Kasus dibuat dari kombinasi yang realistis, jangan hanya yang sama dengan penyusunan aturan.
2. Tanyakan ke pemilik: produk apa yang akan ia berikan untuk setiap kasus.
3. Jalankan kasus yang sama di aplikasi.
4. Sebuah kasus dianggap **sesuai** jika produk peringkat 1 dari sistem termasuk dalam produk yang disebut pemilik.
5. `Akurasi = (jumlah kasus sesuai ÷ jumlah kasus uji) × 100%`.

Tabel hasil: No | Kasus (kebutuhan dan tingkat) | Jawaban pakar | Peringkat 1 sistem | Sesuai?

### 12.4 Uji pengguna
Kuesioner **SUS** (10 pernyataan, skala 1–5) ke beberapa orang, termasuk Ibu atau pegawai, lalu hitung skornya.

---

## 13. Hal yang masih terbuka (jangan diisi sendiri)

- Foto produk: belum ada. Pakai placeholder.
- Nama dan NPM anggota kelompok di halaman `/tentang`: tulis sebagai placeholder `[Nama Anggota]`.
- Penilaian pemilik hanya dari satu narasumber. Materi kuliah tidak menetapkan jumlah pakar, jadi ini dicatat sebagai **keterbatasan** di laporan, bukan kekurangan syarat. Jika kelak ada penilaian pegawai, nilai CF pakar bisa diubah lewat halaman admin tanpa mengubah kode. Pegawai toko (yang biasanya berada di tempat yang sama dengan pemilik) dapat dilibatkan sebagai penilai kasus uji dan responden SUS; nilai CF aturan tetap bersumber dari pemilik.
- Syarat "minimal 5 kesimpulan dan 10 gejala/fakta" (slide 18 Pertemuan 12) adalah tugas biasa, **bukan** syarat tugas besar. Jumlah kebutuhan tetap 8 sesuai rancangan.
- Jumlah kebutuhan saat ini 8. Jika kelak bertambah (dari pemilik), cukup ditambah lewat halaman admin atau `seed_data.py`.
- Tabel aturan (bagian 6.2), ERD (7.2), dan kamus data (7.3) dipakai sebagai lampiran laporan, jadi harus selalu sinkron dengan basis data.
- Hosting: **diputuskan demo dari laptop (lokal)**. Jangan memakai Vercel karena penyimpanan serverless tidak permanen sehingga SQLite tidak bisa dipakai. Jika nanti pemilik toko ingin memakainya sungguhan, pilihan berikutnya adalah PythonAnywhere (perlu dicek apakah akun gratis dapat mengirim email) atau mengganti database ke layanan luar.
- Akun email pengirim untuk reset kata sandi (misalnya akun Gmail dengan sandi aplikasi) belum ditentukan. Selama belum ada, tautan reset dicetak ke terminal.
- Tujuan data kontak sudah diputuskan: pemulihan akun dan dihubungi toko, sehingga tidak perlu meminta persetujuan pemilik. Pemilik cukup diberi tahu singkat bahwa aplikasi menyimpan email dan nomor telepon member, dan bahwa kontak dari toko hanya untuk layanan atau produk Rumah Sehat Soteria.

---

## 14. Urutan kerja yang disarankan untuk pengembang

1. **Kerangka:** struktur folder, `requirements.txt`, `app.py` minimal, `base.html`, halaman `/`.
2. **Database:** `schema.sql`, `seed_data.py`, `db.py` (`init_db()` idempoten, `PRAGMA foreign_keys = ON`). Cek data lewat skrip kecil.
3. **Logika CF:** `cf.py` + `tests/test_cf.py`. Jalankan `pytest` sampai semua lulus **sebelum** lanjut ke antarmuka.
4. **Konsultasi dan hasil:** `/konsultasi`, `/hasil` (baca aturan dari database), simpan riwayat, validasi server, kasus tepi bagian 9.5.
5. **Penjelasan:** fitur "Lihat perhitungan" dari `langkah`.
6. **Halaman publik lain:** `/produk`, `/tentang`.
7. **Akun member:** tabel `pengguna`, `/daftar` (aturan 9.1.2), `/masuk`, `/keluar`, `member_required`, pengisian `id_pengguna` pada konsultasi, `/riwayat` dan `/riwayat/<id>` dengan pemeriksaan kepemilikan.
7a. **Tamu dan gerbang akses:** tabel `tamu`, `/tamu`, batas 5 percobaan di server (9.1.1), halaman batas tamu, pengalihan pengunjung tanpa identitas.
7b. **Lupa kata sandi:** `mailer.py` (SMTP dengan fallback cetak ke terminal), `/lupa-sandi`, `/reset/<token>`, token berumur 30 menit dan sekali pakai (9.1.3).
8. **Admin dan keamanan:** `buat-admin`, login/logout admin, `admin_required`, dashboard, CRUD produk, kebutuhan, aturan (dengan validasi bagian 9.4), `/admin/riwayat`, `/admin/member`.
9. **Tampilan:** terapkan bagian 11 sepenuhnya (token di `style.css`, `_ikon.html`, komponen 11.3, gerak 11.4, aksesibilitas 11.5), menu berbeda untuk tamu/member/admin, lalu lakukan pemeriksaan 11.7 (lebar 360/768/1280 px dan uji tanpa internet).
10. **Tes aplikasi:** `tests/test_app.py` untuk seluruh skenario 12.2 (nomor 1–37), termasuk skenario demo nomor 10.
11. **README:** cara instal, membuat admin, menjalankan, dan menjalankan tes.
12. **Pemeriksaan akhir:** cari kata terlarang (bagian 1) di semua template dan seed data. Jalankan seluruh tes. Pastikan `debug=False` pada konfigurasi demo.

13. **Dokumentasi teknis:** `CHANGELOG.md` (v1.0.0), komentar/docstring pada fungsi inti (`hitung_cf`, `interpretasi`, proses konsultasi), dan `README.md` sesuai bagian 16.3. Setelah semua lulus, buat git tag `v1.0.0`.

Kerjakan satu tahap per giliran dan laporkan hasil tesnya.

> Yang **bukan** tugas pengembang aplikasi: manual book PDF, laporan, slide dan video demo, serta berkas HKI (bagian 16.4–16.6). Itu dikerjakan terpisah setelah aplikasi berjalan.

---

## 15. Kriteria selesai

- [ ] Semua tes `pytest` lulus (8 kasus CF di 12.1 dan skenario di 12.2).
- [ ] Alur konsultasi dari form sampai hasil dan riwayat berjalan, termasuk kasus tepi.
- [ ] Admin dapat login, menambah/mengubah aturan, dan hasil konsultasi ikut berubah (skenario demo).
- [ ] Halaman admin tidak bisa dibuka tanpa login admin, dan login member tidak memberi akses admin.
- [ ] Member dapat mendaftar, login, dan melihat riwayatnya sendiri; tidak bisa membuka riwayat milik orang lain.
- [ ] Tamu dapat berkonsultasi maksimal 5 kali, setelah itu diminta mendaftar atau login; batas diperiksa di server.
- [ ] Pendaftaran member mewajibkan email, nomor telepon, dan persetujuan; data kontak tidak tampil di halaman publik.
- [ ] Lupa kata sandi berfungsi: tautan 30 menit, sekali pakai, respons sama untuk email terdaftar dan tidak.
- [ ] Tidak ada kata terlarang (bagian 1) di template dan seed data.
- [ ] Peringatan tampil di halaman hasil dan produk.
- [ ] Halaman nyaman dibuka di layar HP, tanpa gulir horizontal pada lebar 360 px.
- [ ] Tampilan mengikuti bagian 11: semua warna dan ukuran dari token, tanpa permintaan ke internet (uji dengan koneksi mati), kontras AA, fokus keyboard terlihat, dan tidak ada hal yang dilarang di 11.6.
- [ ] `README.md` bisa diikuti orang lain dari nol sampai aplikasi jalan.
- [ ] `CHANGELOG.md` ada, fungsi inti berkomentar, dan git tag `v1.0.0` sudah dibuat.
- [ ] Judul dan nomor versi sama di semua luaran (aplikasi, laporan, manual book, demo, HKI).

---

## 16. Luaran akhir dan pengumpulan (mengikuti Pertemuan 14 dan 15)

### 16.1 Paket yang dikumpulkan
**Tenggat: 5 Desember 2026, lewat Edlink.** Jadwal demo belum diketahui (di slide masih placeholder).

| Luaran | Isi | Dikerjakan oleh |
|---|---|---|
| Aplikasi v1.0.0 | Kode sumber (zip atau tautan Git) dan file SQL | Pengembang |
| Laporan pengujian | Unit test, black-box, akurasi terhadap pakar, skor SUS, kompatibilitas, log bug | Pengembang (tes otomatis), sisanya manual |
| Dokumentasi teknis | README, ERD, kamus data, CHANGELOG, komentar kode | Pengembang dan bagian 7 |
| Manual book | PDF panduan pengguna dan admin (10–20 halaman) | Terpisah (16.4) |
| Demo | Slide dan video demo cadangan | Terpisah (16.5) |
| Berkas HKI (wajib) | Surat pernyataan, PDF contoh ciptaan, isian permohonan | Terpisah (16.6) |

Semua luaran memakai **judul dan nomor versi yang sama**.

### 16.2 Pengujian lima lapis
Urutan: lapisan bawah dibereskan dulu sebelum melibatkan pakar dan pengguna.

| Lapis | Pertanyaan | Penguji | Bukti |
|---|---|---|---|
| Unit test | Apakah `hitung_cf` menghitung dengan benar? | Pengembang | `tests/test_cf.py` (bagian 12.1) |
| Black-box | Apakah setiap fitur berjalan sesuai kebutuhan? | Pengembang | Tabel test case (bagian 12.2) dengan kolom Status Lulus/Gagal |
| Validasi pakar | Apakah rekomendasi sistem sama dengan pakar? | Pemilik toko (dan pegawai bila bersedia) | Rekap akurasi (bagian 12.3) |
| Usability (SUS) | Apakah mudah dipakai? | Calon pengguna, termasuk pegawai toko | Kuesioner dan skor SUS (bagian 12.4) |
| Kompatibilitas | Apakah berjalan di ponsel dan browser umum? | Pengembang | Daftar perangkat dan browser yang diuji |

- **Validasi pakar:** kasus (20–30) disiapkan pakar dan **tidak dipakai saat menyusun aturan**. Akurasi = jumlah sesuai ÷ jumlah kasus × 100%, dihitung total dan per kebutuhan/produk. Kasus yang tidak sesuai dibahas bersama pakar lalu aturan atau CF diperbaiki.
- **SUS:** 10 pernyataan standar, skala 1–5. Ganjil: skor − 1; genap: 5 − skor; jumlah × 2,5; rata-rata semua responden. Acuan umum rata-rata: sekitar 68.
- **Kompatibilitas:** minimal dua browser dan satu ponsel; catat nama, versi, dan hasil.
- **Log bug:** kolom ID, temuan, cara memunculkan, prioritas (Tinggi: keamanan atau hasil salah, wajib beres sebelum demo; Sedang; Rendah), perbaikan, status. Setelah perbaikan, **ulangi semua test case**, bukan hanya yang gagal (uji regresi).

### 16.3 Dokumentasi teknis
- **README.md** minimal memuat: nama dan deskripsi singkat; kebutuhan sistem (Python, versi Flask); langkah instalasi; **cara membuat akun admin awal** (`python db.py buat-admin`, tanpa kata sandi tertulis di repositori); cara menjalankan dan menjalankan tes; tim pengembang dan pakar; informasi hak cipta.
- **ERD dan kamus data:** dari bagian 7.2 dan 7.3, selalu sinkron dengan `schema.sql`.
- **CHANGELOG.md:** entri `v1.0.0` berisi fitur utama (konsultasi CF, fasilitas penjelasan, akun member dan tamu, admin kelola aturan). Tag: `git tag -a v1.0.0 -m "Rilis demo"`.
- **Komentar kode:** docstring pada `hitung_cf` (parameter, nilai kembali, urutan hasil) dan fungsi inti lain.
- Riwayat commit bertanggal berguna sebagai catatan kronologi untuk HKI, jadi commit secara rutin.

### 16.4 Manual book (PDF, 10–20 halaman)
Sampul dan identitas · 1. Pendahuluan (tujuan, pengguna, batasan, peringatan bukan nasihat medis) · 2. Kebutuhan dan akses (perangkat, browser, cara menjalankan) · 3. Panduan pengguna (daftar atau masuk atau tamu, konsultasi, membaca hasil dan "Lihat perhitungan", riwayat, lupa kata sandi) · 4. Panduan admin (login, kelola produk, kebutuhan, aturan, riwayat, member) · 5. Pemecahan masalah dan FAQ · Lampiran (daftar kebutuhan dan produk, kontak).
Kaidah: satu langkah satu tindakan, awali dengan kata kerja (Klik, Pilih, Ketik), nama tombol persis seperti di layar dan dicetak tebal, tangkapan layar bernomor, sebutkan hasil setiap langkah, pakai bahasa pengguna ("tingkat kebutuhan", bukan "nilai CF user"). Screenshot memakai **akun dan data contoh**, bukan data pelanggan.

### 16.5 Demo 10 menit
Rundown: 0–1 pembukaan (masalah dan tujuan) · 1–2 arsitektur singkat dan metode CF · 2–6 demo langsung · 6–7 hasil pengujian (akurasi dan SUS) · 7–8 luaran (manual book dan HKI) · 8–10 tanya jawab. Sekitar 40% waktu untuk aplikasi yang berjalan.

Skenario empat babak (bahan demo ditetapkan dari data nyata; jangan mengarang angka):
1. **Konsultasi:** pilih dua atau tiga kebutuhan dengan tingkat berbeda, tampilkan hasil dan peringatan.
2. **Penjelasan:** buka "Lihat perhitungan" dan tunjukkan perhitungan CF langkah demi langkah.
3. **Admin:** login admin, ubah satu CF aturan atau tambah satu aturan baru lewat halaman Aturan.
4. **Bukti integrasi:** ulangi konsultasi yang sama, hasil ikut berubah. Siapkan nilai sebelum dan sesudah di kartu contekan (hitung dengan `hitung_cf`).

Persiapan: data demo siap dan database dicadangkan; akun member dan admin sudah dicoba; aplikasi berjalan di laptop (localhost); video demo cadangan sudah direkam; kartu contekan berisi jawaban tiap babak; latihan minimal dua kali dengan pengatur waktu. **Rencana B:** bila internet atau demo daring bermasalah, jalankan dari localhost; bila laptop bermasalah, putar video cadangan. Setelah demo: kembalikan data demo ke kondisi awal.

### 16.6 Berkas HKI (wajib)
- **Dasar:** program komputer termasuk ciptaan yang dilindungi; hak cipta lahir otomatis saat diwujudkan, pencatatan berfungsi sebagai bukti awal (UU 28/2014).
- **Judul usulan:** "Ask Soteria: Sistem Pakar Rekomendasi Produk Nutrisi dengan Metode Certainty Factor". **Jangan** memakai merek Herbalife di judul.
- **Pencipta dan pemegang hak:** diputuskan oleh J (ketua kelompok): pencipta dan pemegang hak cipta hanya J. Pemilik toko tidak dicantumkan (narasumber, bukan pencipta); ia cukup disebut di bagian ucapan terima kasih laporan dan manual book dengan seizinnya. Dengan satu orang, surat pengalihan hak tidak diperlukan.
- **Berkas:** akun e-Hak Cipta (email aktif dan KTP pemohon), KTP pencipta, surat pernyataan (format diunduh dari sistem, lalu ditandatangani), PDF contoh ciptaan, surat pengalihan hak bila pemegang berbeda dari pencipta, dan data permohonan (judul, uraian singkat, tanggal dan tempat pertama kali diumumkan).
- **Alur:** buat akun di e-hakcipta.dgip.go.id, pilih Hak Cipta → Permohonan Baru (program komputer), isi data, unggah PDF, **periksa ulang** (data tidak bisa diubah setelah disimpan), bayar PNBP lewat kode billing SIMPONI, lalu unduh sertifikat. Biaya menurut materi: Rp200.000 per permohonan (PP 30/2026); tarif dan syarat dapat berubah, jadi cek laman resmi DJKI dan unit HKI kampus sebelum mengajukan.
- **PDF contoh ciptaan:** halaman judul (judul, versi, pencipta) · deskripsi (tujuan, pengguna, fitur utama) · tangkapan layar (beranda, konsultasi, hasil, admin) · cuplikan kode inti (`hitung_cf` dan proses konsultasi) · alur penggunaan ringkas dari manual book. Hapus kata sandi, kredensial, dan data pribadi (email atau nomor telepon asli); versi harus sama dengan yang didemokan; kode harus karya sendiri, bukan pustaka pihak lain.
