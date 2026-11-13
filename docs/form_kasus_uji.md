# Form Kasus Uji — Validasi Pakar

**Ask Soteria: Sistem Pakar Rekomendasi Produk Nutrisi dengan Metode Certainty Factor** · versi 1.0.0

Dokumen ini dipakai untuk **validasi pakar** (lihat SPEC bagian 12.3 dan 16.2): membandingkan
rekomendasi sistem dengan jawaban pemilik toko (Vonny, Rumah Sehat Soteria, Jayapura).

> Dibuat ulang otomatis oleh `scripts/kasus_uji.py` pada 2026-11-13.
> Jangan menyunting tabel ini dengan tangan; bila nilai CF di `seed_data.py` berubah,
> jalankan `python scripts/kasus_uji.py tulis` agar kolom sistem ikut diperbarui.

## Cara mengisi

1. **Pemilik toko** mengisi kolom **"Produk yang diharapkan"** untuk setiap skenario:
   produk apa yang biasanya ia berikan untuk pelanggan seperti itu. Kolom sistem jangan dilihat
   dulu agar jawaban tidak terpengaruh.
2. Setelah itu, bandingkan dengan kolom **"Tier CF tertinggi sistem"** dan isi kolom **"Sesuai?"**.

## Kriteria penilaian

- **Sesuai** — produk yang disebut pemilik **ada di dalam tier CF tertinggi** sistem (daftar produk
  dengan nilai persentase tertinggi yang sama pada baris itu). Tidak harus persis produk urutan
  pertama di tampilan.
- **Tidak Sesuai** — produk yang disebut pemilik **tidak ada** di tier CF tertinggi.
- **Akurasi** = jumlah kasus Sesuai ÷ jumlah kasus uji × 100%.

## Tabel kasus uji

| No | Skenario pelanggan | Kebutuhan + tingkat | Produk yang diharapkan (diisi pemilik) | Tier CF tertinggi sistem | Sesuai? |
|--|--|--|--|--|--|
| 1 | Turun berat badan serius | K01 Menurunkan berat badan (Sangat butuh) |  | **80,0% Sesuai** — Collagen Plus Powder (Kolagen), Formula 1 (Shake), Herbal Aloe Concentrate (Aloe Vera), Mixed Fiber, Niteworks *, Protein (Protein Drink Mix) *, Teh Energi (N.R.G. Tea), Teh Thermo (Herbal Tea Concentrate) |  |
| 2 | Turun berat badan + sulit BAB | K01 Menurunkan berat badan (Sangat butuh); K05 Melancarkan pencernaan (sulit BAB) (Butuh) |  | **89,6% Sangat Sesuai** — Formula 1 (Shake), Herbal Aloe Concentrate (Aloe Vera), Mixed Fiber |  |
| 3 | Mau naik berat badan | K02 Menaikkan berat badan (Sangat butuh) |  | **80,0% Sesuai** — Formula 1 (Shake), Herbal Aloe Concentrate (Aloe Vera), Mixed Fiber, Protein (Protein Drink Mix) *, Teh Energi (N.R.G. Tea) |  |
| 4 | Jaga berat badan + hidup sehat | K03 Menjaga berat badan (Butuh); K04 Hidup sehat saja (Butuh) |  | **73,0% Sesuai** — Collagen Plus Powder (Kolagen), Formula 1 (Shake), Herbal Aloe Concentrate (Aloe Vera), Herbalifeline, Mixed Fiber, Protein (Protein Drink Mix) *, Teh Energi (N.R.G. Tea), Teh Thermo (Herbal Tea Concentrate) |  |
| 5 | Sulit BAB (sembelit) | K05 Melancarkan pencernaan (sulit BAB) (Sangat butuh) |  | **80,0% Sesuai** — Formula 1 (Shake), Herbal Aloe Concentrate (Aloe Vera), Mixed Fiber |  |
| 6 | Menjaga persendian | K06 Menjaga persendian (Sangat butuh) |  | **80,0% Sesuai** — Collagen Plus Powder (Kolagen), Formula 1 (Shake), Herbalifeline, Protein (Protein Drink Mix) * |  |
| 7 | Merawat kulit | K07 Merawat kulit (Sangat butuh) |  | **80,0% Sesuai** — Collagen Plus Powder (Kolagen), Formula 1 (Shake), Herbal Aloe Concentrate (Aloe Vera), Mixed Fiber, Protein (Protein Drink Mix) * |  |
| 8 | Merawat kulit + menjaga persendian | K06 Menjaga persendian (Butuh); K07 Merawat kulit (Butuh) |  | **73,0% Sesuai** — Collagen Plus Powder (Kolagen), Formula 1 (Shake), Protein (Protein Drink Mix) * |  |
| 9 | Mudah lelah / kurang energi | K08 Menambah energi (Sangat butuh) |  | **80,0% Sesuai** — Formula 1 (Shake), Protein (Protein Drink Mix) *, RS Pro (Rebuild Strength) *, Teh Energi (N.R.G. Tea) |  |
| 10 | Turun berat badan + menambah energi | K01 Menurunkan berat badan (Butuh); K08 Menambah energi (Butuh) |  | **73,0% Sesuai** — Formula 1 (Shake), Protein (Protein Drink Mix) *, Teh Energi (N.R.G. Tea) |  |
| 11 | Turun berat badan + kulit + pencernaan | K01 Menurunkan berat badan (Butuh); K05 Melancarkan pencernaan (sulit BAB) (Butuh); K07 Merawat kulit (Butuh) |  | **85,9% Sangat Sesuai** — Formula 1 (Shake), Herbal Aloe Concentrate (Aloe Vera), Mixed Fiber |  |
| 12 | Atlet: menambah energi + menaikkan berat badan | K08 Menambah energi (Sangat butuh); K02 Menaikkan berat badan (Butuh) |  | **89,6% Sangat Sesuai** — Formula 1 (Shake), Protein (Protein Drink Mix) *, Teh Energi (N.R.G. Tea) |  |

\* Produk bertanda bintang (Protein, Niteworks, RS Pro) adalah produk baru yang **deskripsinya belum dikonfirmasi pemilik toko**; mohon diperiksa saat validasi.

## Rekap akurasi

- Jumlah kasus uji: **12**
- Jumlah kasus Sesuai: **____**
- Akurasi: **____ %**

## Catatan keterbatasan

- Untuk skenario dengan satu kebutuhan, banyak produk bernilai sama (CF pakar 0,8), sehingga
  urutan pertama di tampilan ditentukan abjad nama. Karena itu penilaian memakai **tier CF tertinggi**,
  bukan hanya urutan pertama. Nilai CF 0,8 yang seragam ini adalah penilaian asli pemilik toko,
  bukan kekeliruan sistem; perbedaan antarproduk muncul ketika pelanggan memilih beberapa kebutuhan
  sekaligus (lihat kasus nomor 2, 11, dan 12).
