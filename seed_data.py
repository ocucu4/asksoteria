"""Data basis pengetahuan awal (bagian 5 dan 6 SPEC).

Sumber: wawancara dan form dengan pemilik Rumah Sehat Soteria (9 November 2026).
Deskripsi produk ditulis apa adanya dari SPEC; jangan menambah klaim.
"""

# (kode, nama_kebutuhan) — bagian 6.1
KEBUTUHAN = [
    ("K01", "Menurunkan berat badan"),
    ("K02", "Menaikkan berat badan"),
    ("K03", "Menjaga berat badan"),
    ("K04", "Hidup sehat saja"),
    ("K05", "Melancarkan pencernaan (sulit BAB)"),
    ("K06", "Menjaga persendian"),
    ("K07", "Merawat kulit"),
    ("K08", "Menambah energi"),
]

# Bagian 5. jenis: rekomendasi (dihitung CF), tambahan (PPP), info (hanya di daftar produk).
PRODUK = [
    {
        "kode": "P01",
        "nama_produk": "Formula 1 (Shake)",
        "bentuk": "Bubuk",
        "deskripsi": "Nutrisi pengganti makan yang menjadi paket dasar. Bisa dipakai siapa saja "
                     "yang ingin menurunkan, menaikkan, atau menjaga berat badan, atau sekadar "
                     "ingin makan sehat.",
        "jenis": "rekomendasi",
    },
    {
        "kode": "P02",
        "nama_produk": "Teh Thermo (Herbal Tea Concentrate)",
        "bentuk": "Bubuk",
        "deskripsi": "Teh dari biji-bijian yang membantu metabolisme tubuh bekerja lebih lancar.",
        "jenis": "rekomendasi",
    },
    {
        "kode": "P03",
        "nama_produk": "Herbal Aloe Concentrate (Aloe Vera)",
        "bentuk": "Botol (cair)",
        "deskripsi": "Minuman sari lidah buaya, biasa dipakai untuk menjaga kebersihan dan "
                     "kelancaran pencernaan.",
        "jenis": "rekomendasi",
    },
    {
        "kode": "P04",
        "nama_produk": "Teh Energi (N.R.G. Tea)",
        "bentuk": "Bubuk",
        "deskripsi": "Teh yang dipakai untuk menambah energi.",
        "jenis": "rekomendasi",
    },
    {
        "kode": "P05",
        "nama_produk": "Mixed Fiber",
        "bentuk": "Bubuk",
        "deskripsi": "Serat tambahan, disarankan jika pelanggan sulit buang air besar.",
        "jenis": "rekomendasi",
    },
    {
        "kode": "P06",
        "nama_produk": "Collagen Plus Powder (Kolagen)",
        "bentuk": "Bubuk",
        "deskripsi": "Nutrisi kolagen untuk merawat kulit dan menjaga persendian.",
        "jenis": "rekomendasi",
    },
    {
        "kode": "P07",
        "nama_produk": "Personalized Protein Powder (PPP)",
        "bentuk": "Bubuk",
        "deskripsi": "Tambahan protein yang dicampur ke dalam minuman untuk melengkapi "
                     "kebutuhan pelanggan.",
        "jenis": "tambahan",
    },
    {
        "kode": "P08",
        "nama_produk": "Herbalifeline",
        "bentuk": "Kapsul",
        "deskripsi": "Suplemen kapsul minyak ikan Omega-3.",
        "jenis": "info",
    },
]

# Pemetaan penilaian pemilik ke CF pakar (bagian 4.2).
CF_COCOK_SEKALI = 0.8
CF_COCOK = 0.6
CF_KADANG_COCOK = 0.4

# (kode_kebutuhan, kode_produk, cf_pakar) — bagian 6.2
ATURAN = [
    ("K01", "P01", CF_COCOK_SEKALI),
    ("K01", "P02", CF_COCOK_SEKALI),
    ("K01", "P03", CF_COCOK_SEKALI),
    ("K02", "P01", CF_KADANG_COCOK),
    ("K03", "P01", CF_COCOK_SEKALI),
    ("K03", "P02", CF_COCOK_SEKALI),
    ("K04", "P01", CF_COCOK),
    ("K04", "P02", CF_COCOK),
    ("K04", "P03", CF_COCOK),
    ("K05", "P03", CF_COCOK_SEKALI),
    ("K05", "P05", CF_COCOK_SEKALI),
    ("K06", "P06", CF_KADANG_COCOK),
    ("K07", "P06", CF_KADANG_COCOK),
    ("K08", "P04", CF_COCOK),
]
