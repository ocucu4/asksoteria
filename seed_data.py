"""Data basis pengetahuan awal (bagian 5 dan 6 SPEC).

Sumber: wawancara (9 November 2026) dan form verifikasi pemilik (13 November 2026).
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
        "deskripsi": "Tambahan protein tanpa rasa yang dicampur ke dalam minuman untuk "
                     "melengkapi kebutuhan protein harian dan membantu mengendalikan rasa lapar.",
        "jenis": "tambahan",
    },
    {
        "kode": "P08",
        "nama_produk": "Herbalifeline",
        "bentuk": "Kapsul",
        "deskripsi": "Suplemen kapsul minyak ikan Omega-3.",
        "jenis": "rekomendasi",
    },
    {
        "kode": "P09",
        "nama_produk": "Protein (Protein Drink Mix)",
        "bentuk": "Bubuk",
        "deskripsi": "Minuman protein untuk membantu memenuhi kebutuhan protein harian.",
        "jenis": "rekomendasi",
    },
    {
        "kode": "P10",
        "nama_produk": "Niteworks",
        "bentuk": "Bubuk",
        "deskripsi": "Suplemen untuk mendukung kesehatan pembuluh darah dan sirkulasi.",
        "jenis": "rekomendasi",
    },
    {
        "kode": "P11",
        "nama_produk": "RS Pro (Rebuild Strength)",
        "bentuk": "Bubuk",
        "deskripsi": "Suplemen protein dan karbohidrat untuk mendukung pemulihan energi.",
        "jenis": "rekomendasi",
    },
]

# Foto produk (berkas di static/img). Produk tanpa entri memakai monogram.
FOTO = {
    "P01": "f1.png",               # Formula 1 (Shake)
    "P02": "teh.png",              # Teh Thermo (Herbal Tea Concentrate)
    "P03": "aloe.png",             # Herbal Aloe Concentrate
    "P04": "nrg.png",              # Teh Energi (N.R.G. Tea)
    "P05": "fiber.png",            # Mixed Fiber
    "P06": "collagen.png",         # Collagen Plus Powder
    "P07": "pp.png",               # Personalized Protein Powder
    "P08": "herbalifeline.png",    # Herbalifeline
    "P09": "pdm.png",              # Protein (Protein Drink Mix)
    "P10": "niteworks.png",        # Niteworks
    "P11": "rspro.png",            # RS Pro (Rebuild Strength)
}

# Pemetaan penilaian pemilik ke CF pakar (bagian 4.2).
CF_COCOK_SEKALI = 0.8
CF_COCOK = 0.6
CF_KADANG_COCOK = 0.4

# (kode_kebutuhan, kode_produk, cf_pakar) — bagian 6.2
# Diperbarui berdasarkan form verifikasi pemilik (Vonny) pada 13 November 2026.
# Semua dinilai "Cocok sekali" oleh pemilik kecuali PPP (P07) yang CF-nya 0.6
# karena bersifat tambahan (keputusan bersama pemilik dan pengembang).
ATURAN = [
    # K01 — Menurunkan berat badan
    ("K01", "P01", CF_COCOK_SEKALI),
    ("K01", "P02", CF_COCOK_SEKALI),
    ("K01", "P03", CF_COCOK_SEKALI),
    ("K01", "P04", CF_COCOK_SEKALI),
    ("K01", "P05", CF_COCOK_SEKALI),
    ("K01", "P06", CF_COCOK_SEKALI),
    ("K01", "P07", CF_COCOK),         # PPP — tambahan
    ("K01", "P09", CF_COCOK_SEKALI),
    ("K01", "P10", CF_COCOK_SEKALI),
    # K02 — Menaikkan berat badan
    ("K02", "P01", CF_COCOK_SEKALI),
    ("K02", "P03", CF_COCOK_SEKALI),
    ("K02", "P04", CF_COCOK_SEKALI),
    ("K02", "P05", CF_COCOK_SEKALI),
    ("K02", "P07", CF_COCOK),         # PPP — tambahan
    ("K02", "P09", CF_COCOK_SEKALI),
    # K03 — Menjaga berat badan
    ("K03", "P01", CF_COCOK_SEKALI),
    ("K03", "P02", CF_COCOK_SEKALI),
    ("K03", "P03", CF_COCOK_SEKALI),
    ("K03", "P04", CF_COCOK_SEKALI),
    ("K03", "P05", CF_COCOK_SEKALI),
    ("K03", "P06", CF_COCOK_SEKALI),
    ("K03", "P07", CF_COCOK),         # PPP — tambahan
    ("K03", "P08", CF_COCOK_SEKALI),
    ("K03", "P09", CF_COCOK_SEKALI),
    ("K03", "P10", CF_COCOK_SEKALI),
    # K04 — Hidup sehat saja
    ("K04", "P01", CF_COCOK_SEKALI),
    ("K04", "P02", CF_COCOK_SEKALI),
    ("K04", "P03", CF_COCOK_SEKALI),
    ("K04", "P04", CF_COCOK_SEKALI),
    ("K04", "P05", CF_COCOK_SEKALI),
    ("K04", "P06", CF_COCOK_SEKALI),
    ("K04", "P07", CF_COCOK),         # PPP — tambahan
    ("K04", "P08", CF_COCOK_SEKALI),
    ("K04", "P09", CF_COCOK_SEKALI),
    # K05 — Melancarkan pencernaan (sulit BAB)
    ("K05", "P01", CF_COCOK_SEKALI),
    ("K05", "P03", CF_COCOK_SEKALI),
    ("K05", "P05", CF_COCOK_SEKALI),
    # K06 — Menjaga persendian
    ("K06", "P01", CF_COCOK_SEKALI),
    ("K06", "P06", CF_COCOK_SEKALI),
    ("K06", "P08", CF_COCOK_SEKALI),
    ("K06", "P09", CF_COCOK_SEKALI),
    # K07 — Merawat kulit
    ("K07", "P01", CF_COCOK_SEKALI),
    ("K07", "P03", CF_COCOK_SEKALI),
    ("K07", "P05", CF_COCOK_SEKALI),
    ("K07", "P06", CF_COCOK_SEKALI),
    ("K07", "P09", CF_COCOK_SEKALI),
    # K08 — Menambah energi
    ("K08", "P01", CF_COCOK_SEKALI),
    ("K08", "P04", CF_COCOK_SEKALI),
    ("K08", "P09", CF_COCOK_SEKALI),
    ("K08", "P11", CF_COCOK_SEKALI),
]
