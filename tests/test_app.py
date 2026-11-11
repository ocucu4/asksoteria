"""Tes aplikasi Flask (skenario bagian 12.2 SPEC ditambahkan bertahap)."""

import re

import pytest


def kirim(client, pilihan):
    """POST /hasil. pilihan: {kode_kebutuhan: 'sangat' | 'butuh' | 'sedikit'}."""
    data = {"kebutuhan": list(pilihan)}
    for kode, tingkat in pilihan.items():
        data[f"tingkat_{kode}"] = tingkat
    return client.post("/hasil", data=data)


def urutan_produk(html):
    """Kode produk pada kartu hasil, sesuai urutan tampil."""
    return re.findall(r'class="kartu-hasil[^"]*" data-kode="(P\d+)"', html)


def jumlah(sql, tabel):
    return sql(f"SELECT COUNT(*) FROM {tabel}")[0][0]


# ---------------------------------------------------------------------------
# Beranda
# ---------------------------------------------------------------------------

def test_beranda_tampil(client):
    resp = client.get("/")
    assert resp.status_code == 200
    teks = resp.get_data(as_text=True)
    assert '<html lang="id">' in teks
    assert "Ask Soteria" in teks
    for tombol in ("Daftar", "Masuk", "Coba sebagai Tamu (5 kali)"):
        assert tombol in teks
    assert "Produk ini bukan obat." in teks


# ---------------------------------------------------------------------------
# Gerbang akses (9.5, skenario 19)
# ---------------------------------------------------------------------------

def test_tanpa_identitas_konsultasi_diarahkan_ke_beranda(client):
    resp = client.get("/konsultasi")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/")
    teks = client.get("/").get_data(as_text=True)
    assert "Silakan masuk, daftar, atau coba sebagai tamu." in teks


def test_tanpa_identitas_hasil_diarahkan_dan_tidak_disimpan(client, sql):
    resp = kirim(client, {"K01": "sangat"})
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/")
    assert jumlah(sql, "konsultasi") == 0


def test_sesi_tamu_yang_tidak_ada_di_database_ditolak(client):
    with client.session_transaction() as s:
        s["tamu_id"] = 999
    assert client.get("/konsultasi").status_code == 302


def test_form_konsultasi_memuat_kebutuhan_dari_database(client, jadi_tamu):
    jadi_tamu()
    teks = client.get("/konsultasi").get_data(as_text=True)
    for nama in ("Menurunkan berat badan", "Melancarkan pencernaan (sulit BAB)", "Menambah energi"):
        assert nama in teks
    for label in ("Sangat butuh", "Butuh", "Sedikit butuh"):
        assert label in teks
    # Tingkat bawaan: Butuh
    assert re.search(r'name="tingkat_K01" value="butuh"\s+checked', teks)


# ---------------------------------------------------------------------------
# Hasil konsultasi (skenario 1, 4, 9, 10)
# ---------------------------------------------------------------------------

def test_skenario_1_aloe_vera_pertama(client, jadi_tamu):
    jadi_tamu()
    resp = kirim(client, {"K01": "sangat", "K05": "butuh"})
    assert resp.status_code == 200
    teks = resp.get_data(as_text=True)
    assert urutan_produk(teks) == ["P03", "P01", "P02", "P05"]
    kartu_pertama = teks[teks.index('data-kode="P03"'):teks.index('data-kode="P01"')]
    assert "Herbal Aloe Concentrate (Aloe Vera)" in kartu_pertama
    assert "89,6%" in kartu_pertama
    assert "Sangat Sesuai" in kartu_pertama
    assert "Paling sesuai" in kartu_pertama
    assert "Cocok untuk: Menurunkan berat badan, Melancarkan pencernaan (sulit BAB)" in kartu_pertama


def test_hasil_memuat_ringkasan_peringatan_dan_tombol_ulang(client, jadi_tamu):
    jadi_tamu()
    teks = kirim(client, {"K01": "sangat", "K05": "butuh"}).get_data(as_text=True)
    assert "Menurunkan berat badan: Sangat butuh" in teks
    assert "Melancarkan pencernaan (sulit BAB): Butuh" in teks
    assert "bukan nasihat medis" in teks
    assert "Produk ini bukan obat." in teks
    assert "Konsultasi lagi" in teks


def test_skenario_4_tamu_tersimpan_lengkap(client, jadi_tamu, sql):
    id_tamu = jadi_tamu()
    kirim(client, {"K01": "sangat", "K05": "butuh"})
    konsultasi = sql("SELECT id_konsultasi, id_pengguna, id_tamu FROM konsultasi")
    assert len(konsultasi) == 1
    assert konsultasi[0]["id_tamu"] == id_tamu
    assert konsultasi[0]["id_pengguna"] is None
    detail = sql("SELECT k.kode, d.cf_user FROM detail_konsultasi d "
                 "JOIN kebutuhan k USING (id_kebutuhan) ORDER BY k.kode")
    assert [tuple(r) for r in detail] == [("K01", 1.0), ("K05", 0.6)]
    hasil = sql("SELECT p.kode, h.nilai_cf, h.kategori FROM hasil_konsultasi h "
                "JOIN produk p USING (id_produk) ORDER BY h.nilai_cf DESC, p.kode")
    assert [tuple(r) for r in hasil] == [
        ("P03", 0.896, "Sangat Sesuai"),
        ("P01", 0.8, "Sesuai"),
        ("P02", 0.8, "Sesuai"),
        ("P05", 0.48, "Kurang Sesuai"),
    ]
    assert sql("SELECT jumlah_coba FROM tamu WHERE id_tamu = ?", (id_tamu,))[0][0] == 1


def test_member_tersimpan_dengan_id_pengguna(client, jadi_member, sql):
    id_pengguna = jadi_member()
    resp = kirim(client, {"K08": "butuh"})
    assert resp.status_code == 200
    baris = sql("SELECT id_pengguna, id_tamu FROM konsultasi")
    assert [tuple(r) for r in baris] == [(id_pengguna, None)]
    assert "Daftar atau masuk agar hasil konsultasi tersimpan" not in resp.get_data(as_text=True)


def test_tamu_melihat_ajakan_daftar(client, jadi_tamu):
    jadi_tamu()
    teks = kirim(client, {"K08": "butuh"}).get_data(as_text=True)
    assert ("Daftar atau masuk agar hasil konsultasi tersimpan di Riwayat Saya "
            "dan tanpa batas percobaan.") in teks


def test_skenario_9_produk_tambahan_dan_info_tidak_dihitung(client, jadi_tamu, sql):
    # Sisipkan aturan yang (keliru) menunjuk PPP dan Herbalifeline langsung ke basis data.
    sql("INSERT INTO aturan (id_kebutuhan, id_produk, cf_pakar) "
        "SELECT k.id_kebutuhan, p.id_produk, 0.8 FROM kebutuhan k, produk p "
        "WHERE k.kode = 'K08' AND p.kode IN ('P07', 'P08')")
    jadi_tamu()
    semua = {f"K0{i}": "sangat" for i in range(1, 9)}
    teks = kirim(client, semua).get_data(as_text=True)
    assert "P07" not in urutan_produk(teks)
    assert "P08" not in urutan_produk(teks)
    jenis = sql("SELECT DISTINCT p.jenis FROM hasil_konsultasi h JOIN produk p USING (id_produk)")
    assert [r[0] for r in jenis] == ["rekomendasi"]


def test_skenario_10_aturan_baru_mengubah_hasil(client, jadi_tamu, sql):
    jadi_tamu()
    sebelum = urutan_produk(kirim(client, {"K02": "sangat"}).get_data(as_text=True))
    assert sebelum == ["P01"]
    sql("INSERT INTO aturan (id_kebutuhan, id_produk, cf_pakar) "
        "SELECT k.id_kebutuhan, p.id_produk, 0.6 FROM kebutuhan k, produk p "
        "WHERE k.kode = 'K02' AND p.kode = 'P03'")
    sesudah = urutan_produk(kirim(client, {"K02": "sangat"}).get_data(as_text=True))
    assert sesudah == ["P03", "P01"]


# ---------------------------------------------------------------------------
# Kotak "Tambahan opsional" PPP (bagian 5)
# ---------------------------------------------------------------------------

TEKS_PPP = "Tambahan opsional: Personalized Protein Powder (PPP)"


@pytest.mark.parametrize("pilihan, tampil", [
    ({"K01": "sangat"}, True),                 # F1 0,8 Sesuai + K01
    ({"K03": "butuh"}, False),                 # F1 0,48 Kurang Sesuai
    ({"K04": "sangat"}, False),                # F1 0,6 Sesuai tetapi bukan K01-K03
    ({"K02": "sangat", "K04": "sangat"}, True),  # F1 0,76 Sesuai + K02
    ({"K05": "sangat"}, False),                # F1 tidak muncul
])
def test_kotak_ppp(client, jadi_tamu, pilihan, tampil):
    jadi_tamu()
    teks = kirim(client, pilihan).get_data(as_text=True)
    assert (TEKS_PPP in teks) is tampil


# ---------------------------------------------------------------------------
# Kasus tepi 9.5 (skenario 2, 3, 23)
# ---------------------------------------------------------------------------

def test_skenario_2_tanpa_kebutuhan(client, jadi_tamu, sql):
    id_tamu = jadi_tamu()
    resp = client.post("/hasil", data={})
    assert resp.status_code == 400
    assert "Pilih minimal satu tujuan." in resp.get_data(as_text=True)
    assert jumlah(sql, "konsultasi") == 0
    # Skenario 23: kiriman gagal tidak mengurangi percobaan tamu.
    assert sql("SELECT jumlah_coba FROM tamu WHERE id_tamu = ?", (id_tamu,))[0][0] == 0


@pytest.mark.parametrize("data", [
    {"kebutuhan": ["K99"], "tingkat_K99": "sangat"},                    # kode tidak dikenal
    {"kebutuhan": ["K01", "K99"], "tingkat_K01": "sangat"},             # campuran
    {"kebutuhan": ["K01"], "tingkat_K01": "1.5"},                       # tingkat tidak sah
    {"kebutuhan": ["K01"], "tingkat_K01": "1.0"},                       # nilai CF mentah
    {"kebutuhan": ["K01"]},                                             # tingkat hilang
    {"kebutuhan": ["'; DROP TABLE aturan; --"], "tingkat_K01": "sangat"},
])
def test_skenario_3_kiriman_tidak_valid_ditolak_sopan(client, jadi_tamu, sql, data):
    id_tamu = jadi_tamu()
    resp = client.post("/hasil", data=data)
    assert resp.status_code == 400
    assert "Maaf, ada pilihan yang tidak dapat kami proses." in resp.get_data(as_text=True)
    assert jumlah(sql, "konsultasi") == 0
    assert jumlah(sql, "aturan") == 14
    assert sql("SELECT jumlah_coba FROM tamu WHERE id_tamu = ?", (id_tamu,))[0][0] == 0


def test_kiriman_tidak_valid_mempertahankan_pilihan_yang_sah(client, jadi_tamu):
    jadi_tamu()
    teks = client.post("/hasil", data={"kebutuhan": ["K05", "K99"], "tingkat_K05": "sedikit"}
                       ).get_data(as_text=True)
    assert re.search(r'name="kebutuhan" value="K05"\s+class="[^"]*" checked', teks)
    assert re.search(r'name="tingkat_K05" value="sedikit"\s+checked', teks)


def test_kebutuhan_ganda_dihitung_sekali(client, jadi_tamu, sql):
    jadi_tamu()
    client.post("/hasil", data={"kebutuhan": ["K06", "K06"], "tingkat_K06": "sangat"})
    assert jumlah(sql, "detail_konsultasi") == 1
    assert sql("SELECT nilai_cf FROM hasil_konsultasi")[0][0] == 0.4


def test_tidak_ada_produk_cocok(client, jadi_tamu, sql):
    sql("INSERT INTO kebutuhan (kode, nama_kebutuhan) VALUES ('K09', 'Tidur lebih nyenyak')")
    jadi_tamu()
    resp = kirim(client, {"K09": "sangat"})
    assert resp.status_code == 200
    teks = resp.get_data(as_text=True)
    assert "Belum ada produk yang cocok. Silakan tanyakan langsung ke penjual." in teks
    assert urutan_produk(teks) == []
    assert "bukan nasihat medis" in teks


def test_nama_kebutuhan_di_escape(client, jadi_tamu, sql):
    sql("UPDATE kebutuhan SET nama_kebutuhan = '<script>alert(1)</script>' WHERE kode = 'K08'")
    jadi_tamu()
    teks = kirim(client, {"K08": "butuh"}).get_data(as_text=True)
    assert "<script>alert(1)</script>" not in teks
    assert "&lt;script&gt;" in teks
