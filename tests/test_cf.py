"""Tes logika Certainty Factor: seluruh kasus hitungan tangan bagian 12.1 SPEC.

Aturan ditulis ulang langsung dari tabel 6.2 SPEC (bukan diambil dari seed_data)
agar tes ini menjadi pembanding yang independen.
"""

import pytest

from cf import hitung_cf, interpretasi

ATURAN = {
    "K01": {"P01": 0.8, "P02": 0.8, "P03": 0.8},
    "K02": {"P01": 0.4},
    "K03": {"P01": 0.8, "P02": 0.8},
    "K04": {"P01": 0.6, "P02": 0.6, "P03": 0.6},
    "K05": {"P03": 0.8, "P05": 0.8},
    "K06": {"P06": 0.4},
    "K07": {"P06": 0.4},
    "K08": {"P04": 0.6},
}

NAMA = {
    "P01": "Formula 1 (Shake)",
    "P02": "Teh Thermo (Herbal Tea Concentrate)",
    "P03": "Herbal Aloe Concentrate (Aloe Vera)",
    "P04": "Teh Energi (N.R.G. Tea)",
    "P05": "Mixed Fiber",
    "P06": "Collagen Plus Powder (Kolagen)",
}


def hitung(pilihan):
    hasil, _ = hitung_cf(pilihan, ATURAN, NAMA)
    return hasil


def ringkas(hasil):
    """[(kode, cf, label), ...] sesuai urutan hasil."""
    return [(h["kode"], h["cf"], h["label"]) for h in hasil]


def test_kasus_1_aloe_vera_0_896():
    hasil = hitung({"K01": 1.0, "K05": 0.6})
    assert ringkas(hasil) == [
        ("P03", 0.896, "Sangat Sesuai"),
        ("P01", 0.8, "Sesuai"),
        ("P02", 0.8, "Sesuai"),
        ("P05", 0.48, "Kurang Sesuai"),
    ]
    assert hasil[0]["persen"] == 89.6
    assert hasil[0]["jumlah_kebutuhan"] == 2


def test_kasus_1_langkah_perhitungan():
    _, langkah = hitung_cf({"K01": 1.0, "K05": 0.6}, ATURAN, NAMA)
    p03 = [l for l in langkah if l["produk"] == "P03"]
    assert p03 == [
        {"produk": "P03", "kebutuhan": "K01", "cf_pakar": 0.8, "cf_user": 1.0,
         "nilai": 0.8, "gabungan": 0.8},
        {"produk": "P03", "kebutuhan": "K05", "cf_pakar": 0.8, "cf_user": 0.6,
         "nilai": 0.48, "gabungan": 0.896},
    ]
    assert len(langkah) == 5  # 3 aturan dari K01 + 2 aturan dari K05


def test_kasus_2_hanya_kolagen_0_64():
    assert ringkas(hitung({"K06": 1.0, "K07": 1.0})) == [("P06", 0.64, "Sesuai")]


def test_kasus_3_sedikit_butuh():
    assert ringkas(hitung({"K03": 0.2})) == [
        ("P01", 0.16, "Kurang Sesuai"),
        ("P02", 0.16, "Kurang Sesuai"),
    ]


def test_kasus_4_tiga_kebutuhan_sangat_butuh():
    assert ringkas(hitung({"K01": 1.0, "K03": 1.0, "K04": 1.0})) == [
        ("P01", 0.984, "Sangat Sesuai"),
        ("P02", 0.984, "Sangat Sesuai"),
        ("P03", 0.92, "Sangat Sesuai"),
    ]


def test_kasus_5_energi_di_urutan_pertama():
    hasil = hitung({"K08": 0.6, "K01": 0.2})
    assert hasil[0]["kode"] == "P04"
    assert hasil[0]["cf"] == 0.36
    # Nilai sama (0.16) diurutkan menurut nama A-Z: Formula, Herbal Aloe, Teh Thermo.
    assert ringkas(hasil[1:]) == [
        ("P01", 0.16, "Kurang Sesuai"),
        ("P03", 0.16, "Kurang Sesuai"),
        ("P02", 0.16, "Kurang Sesuai"),
    ]


def test_kasus_6_pilihan_kosong():
    hasil, langkah = hitung_cf({}, ATURAN, NAMA)
    assert hasil == []
    assert langkah == []


def test_kasus_7_kebutuhan_tidak_dikenal():
    hasil, langkah = hitung_cf({"K99": 1.0}, ATURAN, NAMA)
    assert hasil == []
    assert langkah == []


@pytest.mark.parametrize("nilai, label", [
    (0.8, "Sesuai"),
    (0.5, "Sesuai"),
    (0.499999, "Kurang Sesuai"),
    (0.800001, "Sangat Sesuai"),
])
def test_kasus_8_batas_ambang(nilai, label):
    assert interpretasi(nilai) == label


def test_urutan_jumlah_kebutuhan_sebelum_nama():
    # P01 = 0.6 dari satu aturan; buat aturan uji agar P02 juga 0.6 dari dua aturan.
    aturan = {"KA": {"P01": 0.6, "P02": 0.5}, "KB": {"P02": 0.2}}
    hasil, _ = hitung_cf({"KA": 1.0, "KB": 1.0}, aturan, NAMA)
    assert [(h["kode"], h["cf"], h["jumlah_kebutuhan"]) for h in hasil] == [
        ("P02", 0.6, 2),
        ("P01", 0.6, 1),
    ]
