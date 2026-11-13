"""Reproduksi kasus uji validasi pakar (Form #2) dari basis pengetahuan.

Skrip ini menghitung "tier CF tertinggi" tiap skenario langsung dari seed_data.py
dengan cf.hitung_cf, lalu dapat menuliskan dokumen form kasus uji. Bila nilai CF
atau aturan di seed_data.py berubah, jalankan ulang skrip ini agar form ikut diperbarui.

Pemakaian:
    python scripts/kasus_uji.py           tampilkan tabel ke layar
    python scripts/kasus_uji.py tulis     tulis/perbarui docs/form_kasus_uji.md
"""

import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import cf
import seed_data

FORM = ROOT / "docs" / "form_kasus_uji.md"

# Produk yang deskripsinya belum dikonfirmasi pemilik toko (ditandai di form).
BELUM_DIKONFIRMASI = {"P09", "P10", "P11"}

# 12 skenario pelanggan. Tiap entri: (judul, {kode_kebutuhan: tingkat}).
# Tingkat: "S" Sangat butuh (1.0), "B" Butuh (0.6), "s" Sedikit butuh (0.2).
KASUS = [
    ("Turun berat badan serius", {"K01": "S"}),
    ("Turun berat badan + sulit BAB", {"K01": "S", "K05": "B"}),
    ("Mau naik berat badan", {"K02": "S"}),
    ("Jaga berat badan + hidup sehat", {"K03": "B", "K04": "B"}),
    ("Sulit BAB (sembelit)", {"K05": "S"}),
    ("Menjaga persendian", {"K06": "S"}),
    ("Merawat kulit", {"K07": "S"}),
    ("Merawat kulit + menjaga persendian", {"K06": "B", "K07": "B"}),
    ("Mudah lelah / kurang energi", {"K08": "S"}),
    ("Turun berat badan + menambah energi", {"K01": "B", "K08": "B"}),
    ("Turun berat badan + kulit + pencernaan", {"K01": "B", "K05": "B", "K07": "B"}),
    ("Atlet: menambah energi + menaikkan berat badan", {"K08": "S", "K02": "B"}),
]

TINGKAT_LABEL = {"S": "Sangat butuh", "B": "Butuh", "s": "Sedikit butuh"}


def _basis():
    """Mengembalikan (aturan, nama_produk, nama_kebutuhan, cf_user).

    aturan hanya memuat produk berjenis 'rekomendasi', sama seperti aplikasi.
    """
    nama_produk = {p["kode"]: p["nama_produk"] for p in seed_data.PRODUK}
    jenis = {p["kode"]: p["jenis"] for p in seed_data.PRODUK}
    nama_kebutuhan = {k[0]: k[1] for k in seed_data.KEBUTUHAN}
    aturan = defaultdict(dict)
    for kode_k, kode_p, cf_pakar in seed_data.ATURAN:
        if jenis[kode_p] == "rekomendasi":
            aturan[kode_k][kode_p] = cf_pakar
    cf_user = {"S": cf.TINGKAT_KEBUTUHAN["Sangat butuh"],
               "B": cf.TINGKAT_KEBUTUHAN["Butuh"],
               "s": cf.TINGKAT_KEBUTUHAN["Sedikit butuh"]}
    return aturan, nama_produk, nama_kebutuhan, cf_user


def hitung_kasus():
    """Menghasilkan daftar dict ringkasan tiap kasus (termasuk tier CF tertinggi)."""
    aturan, nama_produk, nama_kebutuhan, cf_user = _basis()
    keluaran = []
    for nomor, (judul, pilihan_tingkat) in enumerate(KASUS, 1):
        pilihan = {k: cf_user[v] for k, v in pilihan_tingkat.items()}
        hasil, _ = cf.hitung_cf(pilihan, aturan, nama_produk)
        kebutuhan = "; ".join(
            f"{k} {nama_kebutuhan[k]} ({TINGKAT_LABEL[v]})"
            for k, v in pilihan_tingkat.items())
        if hasil:
            cf_maks = hasil[0]["cf"]
            tier = [h for h in hasil if h["cf"] == cf_maks]  # sudah urut tampilan
            produk_tier = [{"kode": h["kode"], "nama": nama_produk[h["kode"]]} for h in tier]
            persen, label = tier[0]["persen"], tier[0]["label"]
        else:
            produk_tier, persen, label = [], 0.0, "-"
        keluaran.append({
            "nomor": nomor, "judul": judul, "kebutuhan": kebutuhan,
            "persen": persen, "label": label, "produk_tier": produk_tier,
        })
    return keluaran


def _persen_id(persen):
    return f"{persen:.1f}".replace(".", ",")


def _nama_tier(produk_tier):
    bagian = []
    for p in produk_tier:
        tanda = " *" if p["kode"] in BELUM_DIKONFIRMASI else ""
        bagian.append(f"{p['nama']}{tanda}")
    return ", ".join(bagian) if bagian else "(tidak ada produk cocok)"


def tulis_form():
    """Menuliskan docs/form_kasus_uji.md dari hasil perhitungan."""
    kasus = hitung_kasus()
    baris = []
    for k in kasus:
        tier = f"**{_persen_id(k['persen'])}% {k['label']}** — {_nama_tier(k['produk_tier'])}"
        baris.append(f"| {k['nomor']} | {k['judul']} | {k['kebutuhan']} |  | {tier} |  |")
    tabel = "\n".join(baris)
    ada_catatan = any(p["kode"] in BELUM_DIKONFIRMASI
                      for k in kasus for p in k["produk_tier"])
    teks = f"""# Form Kasus Uji — Validasi Pakar

**Ask Soteria: Sistem Pakar Rekomendasi Produk Nutrisi dengan Metode Certainty Factor** · versi 1.0.0

Dokumen ini dipakai untuk **validasi pakar** (lihat SPEC bagian 12.3 dan 16.2): membandingkan
rekomendasi sistem dengan jawaban pemilik toko (Vonny, Rumah Sehat Soteria, Jayapura).

> Dibuat ulang otomatis oleh `scripts/kasus_uji.py` pada {date.today().isoformat()}.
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
{tabel}
"""
    if ada_catatan:
        teks += ("\n\\* Produk bertanda bintang (Protein, Niteworks, RS Pro) adalah produk baru "
                 "yang **deskripsinya belum dikonfirmasi pemilik toko**; mohon diperiksa saat validasi.\n")
    teks += f"""
## Rekap akurasi

- Jumlah kasus uji: **{len(kasus)}**
- Jumlah kasus Sesuai: **____**
- Akurasi: **____ %**

## Catatan keterbatasan

- Untuk skenario dengan satu kebutuhan, banyak produk bernilai sama (CF pakar 0,8), sehingga
  urutan pertama di tampilan ditentukan abjad nama. Karena itu penilaian memakai **tier CF tertinggi**,
  bukan hanya urutan pertama. Nilai CF 0,8 yang seragam ini adalah penilaian asli pemilik toko,
  bukan kekeliruan sistem; perbedaan antarproduk muncul ketika pelanggan memilih beberapa kebutuhan
  sekaligus (lihat kasus nomor 2, 11, dan 12).
"""
    FORM.parent.mkdir(parents=True, exist_ok=True)
    FORM.write_text(teks, encoding="utf-8")
    return FORM


def cetak_tabel():
    for k in hitung_kasus():
        print(f"{k['nomor']:>2}. {k['judul']}")
        print(f"    Kebutuhan : {k['kebutuhan']}")
        print(f"    Tier {_persen_id(k['persen'])}% {k['label']}: {_nama_tier(k['produk_tier'])}")
        print()


def main(argv):
    if len(argv) > 1 and argv[1] == "tulis":
        path = tulis_form()
        print(f"Form ditulis: {path}")
    else:
        cetak_tabel()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
