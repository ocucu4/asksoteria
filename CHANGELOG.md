# Catatan Perubahan

Semua perubahan penting pada Ask Soteria dicatat di berkas ini.
Format mengikuti [Keep a Changelog](https://keepachangelog.com/id-ID/1.1.0/) dan penomoran versi mengikuti
[Semantic Versioning](https://semver.org/lang/id/).

## [1.0.0] - 2026-11-11

Rilis demo pertama: **Ask Soteria: Sistem Pakar Rekomendasi Produk Nutrisi dengan Metode Certainty Factor**.

### Ditambahkan

- **Konsultasi dengan Certainty Factor.** Pengguna memilih satu atau lebih tujuan hidup sehat beserta
  tingkat kebutuhannya (Sangat butuh 1,0; Butuh 0,6; Sedikit butuh 0,2). Sistem menghitung
  CF aturan = CF pakar × CF pengguna dan menggabungkan beberapa aturan dengan
  CF lama + CF baru × (1 − CF lama). Hasil diurutkan menurut tingkat kecocokan, jumlah tujuan
  yang terpenuhi, lalu nama produk, dengan label Sangat Sesuai, Sesuai, atau Kurang Sesuai.
- **Basis pengetahuan dari pakar.** 8 produk, 8 tujuan, dan 14 aturan dari wawancara dengan pemilik
  Rumah Sehat Soteria (9 November 2026). Produk tambahan (PPP) tampil sebagai saran opsional dan
  produk informasi (Herbalifeline) hanya tampil di daftar produk; keduanya tidak ikut dihitung.
- **Fasilitas penjelasan "Lihat perhitungan".** Langkah perhitungan setiap produk ditampilkan dan
  disimpan bersama hasil, sehingga riwayat tetap sama walaupun aturan diubah kemudian.
- **Halaman hasil** dengan kartu peringkat, meter persentase, alasan "Cocok untuk", kotak tambahan
  opsional, dan peringatan bahwa rekomendasi bukan nasihat medis. Memuat ulang halaman hasil tidak
  menyimpan konsultasi ganda.
- **Akun member.** Pendaftaran dengan username, email, nomor telepon (dinormalkan ke awalan 62),
  kata sandi minimal 8 karakter, dan persetujuan penggunaan data. Masuk dengan username atau email,
  riwayat konsultasi pribadi, dan lupa kata sandi lewat email (tautan berlaku 30 menit dan sekali pakai).
- **Mode tamu.** Coba tanpa mendaftar hingga 5 konsultasi; batas diperiksa di server.
- **Halaman admin.** Login admin terpisah, perintah `python db.py buat-admin`, ringkasan data,
  kelola produk dan tujuan, kelola aturan dengan penilaian pakar (Cocok sekali, Cocok, Kadang cocok,
  atau angka lain antara 0 dan 1), riwayat 50 konsultasi terakhir, dan daftar member.
- **Keamanan.** Kata sandi disimpan sebagai hash, perlindungan CSRF di semua formulir, kueri SQL
  berparameter, pemeriksaan kepemilikan riwayat dan hasil, sesi admin dan member terpisah, kunci
  rahasia dan SMTP hanya dari variabel lingkungan, serta alamat publik opsional untuk tautan reset.
- **Tampilan** yang tenang dan responsif (360 px sampai desktop): token desain di `static/style.css`,
  ikon SVG inline, tanpa CDN, font, atau pustaka dari internet.
- **Pengujian otomatis** dengan pytest: kasus hitungan tangan Certainty Factor dan skenario
  black-box 1-37 dari spesifikasi.
- **Dokumentasi:** README (instalasi, menjalankan, membuat admin, tes, data demo) dan spesifikasi
  lengkap beserta ERD dan kamus data.

[1.0.0]: https://github.com/ocucu4/asksoteria/tree/v1.0.0
