"""Tes aplikasi Flask (skenario bagian 12.2 SPEC ditambahkan bertahap)."""

import json
import re

import pytest


def kirim(client, pilihan, ikuti=True):
    """POST /hasil. pilihan: {kode_kebutuhan: 'sangat' | 'butuh' | 'sedikit'}.

    Secara bawaan mengikuti pengalihan ke GET /hasil/<id>.
    """
    data = {"kebutuhan": list(pilihan)}
    for kode, tingkat in pilihan.items():
        data[f"tingkat_{kode}"] = tingkat
    return client.post("/hasil", data=data, follow_redirects=ikuti)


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
    resp = kirim(client, {"K01": "sangat"}, ikuti=False)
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
# Pengalihan ke /hasil/<id> dan kepemilikan hasil
# ---------------------------------------------------------------------------

def id_dari_lokasi(resp):
    m = re.search(r"/hasil/(\d+)$", resp.headers["Location"])
    assert m, resp.headers.get("Location")
    return int(m.group(1))


def test_post_hasil_dialihkan_ke_halaman_hasil(client, jadi_tamu, sql):
    jadi_tamu()
    resp = kirim(client, {"K01": "sangat"}, ikuti=False)
    assert resp.status_code == 303
    id_k = id_dari_lokasi(resp)
    assert sql("SELECT id_konsultasi FROM konsultasi")[0][0] == id_k


def test_muat_ulang_hasil_tidak_menggandakan_data(client, jadi_tamu, sql):
    id_tamu = jadi_tamu()
    resp = kirim(client, {"K01": "sangat", "K05": "butuh"}, ikuti=False)
    alamat = resp.headers["Location"]
    for _ in range(3):  # pengguna menekan muat ulang tiga kali
        ulang = client.get(alamat)
        assert ulang.status_code == 200
        assert urutan_produk(ulang.get_data(as_text=True)) == ["P03", "P01", "P02", "P05"]
    assert jumlah(sql, "konsultasi") == 1
    assert jumlah(sql, "detail_konsultasi") == 2
    assert jumlah(sql, "hasil_konsultasi") == 4
    assert sql("SELECT jumlah_coba FROM tamu WHERE id_tamu = ?", (id_tamu,))[0][0] == 1


def test_member_tidak_bisa_membuka_hasil_member_lain(client, jadi_member):
    jadi_member("ani")
    id_ani = id_dari_lokasi(kirim(client, {"K08": "butuh"}, ikuti=False))
    assert client.get(f"/hasil/{id_ani}").status_code == 200
    jadi_member("budi")
    assert client.get(f"/hasil/{id_ani}").status_code == 404
    assert client.get(f"/hasil/{id_ani + 1}").status_code == 404  # nomor tebakan


def test_tamu_tidak_bisa_membuka_hasil_tamu_lain(client, jadi_tamu):
    jadi_tamu(token="tamu-a")
    id_a = id_dari_lokasi(kirim(client, {"K08": "butuh"}, ikuti=False))
    jadi_tamu(token="tamu-b")
    assert client.get(f"/hasil/{id_a}").status_code == 404


def test_member_dan_tamu_tidak_saling_membuka_hasil(client, jadi_tamu, jadi_member):
    jadi_tamu()
    id_tamu_k = id_dari_lokasi(kirim(client, {"K08": "butuh"}, ikuti=False))
    jadi_member()
    id_member_k = id_dari_lokasi(kirim(client, {"K07": "butuh"}, ikuti=False))
    assert client.get(f"/hasil/{id_tamu_k}").status_code == 404
    with client.session_transaction() as s:
        s.clear()
        s["tamu_id"] = 1
    assert client.get(f"/hasil/{id_member_k}").status_code == 404
    assert client.get(f"/hasil/{id_tamu_k}").status_code == 200


def test_hasil_tanpa_identitas_diarahkan_ke_beranda(client, jadi_tamu):
    jadi_tamu()
    id_k = id_dari_lokasi(kirim(client, {"K08": "butuh"}, ikuti=False))
    with client.session_transaction() as s:
        s.clear()
    resp = client.get(f"/hasil/{id_k}")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/")


# ---------------------------------------------------------------------------
# Rincian perhitungan tersimpan (kolom hasil_konsultasi.rincian)
# ---------------------------------------------------------------------------

def test_rincian_tersimpan_sebagai_json(client, jadi_tamu, sql):
    jadi_tamu()
    kirim(client, {"K01": "sangat", "K05": "butuh"})
    baris = sql("SELECT h.rincian FROM hasil_konsultasi h JOIN produk p USING (id_produk) "
                "WHERE p.kode = 'P03'")
    assert json.loads(baris[0][0]) == [
        {"kebutuhan": "K01", "nama_kebutuhan": "Menurunkan berat badan",
         "cf_pakar": 0.8, "cf_user": 1.0, "nilai": 0.8, "gabungan": 0.8},
        {"kebutuhan": "K05", "nama_kebutuhan": "Melancarkan pencernaan (sulit BAB)",
         "cf_pakar": 0.8, "cf_user": 0.6, "nilai": 0.48, "gabungan": 0.896},
    ]


def test_hasil_lama_tampil_apa_adanya_setelah_aturan_diubah(client, jadi_tamu, sql):
    jadi_tamu()
    alamat = kirim(client, {"K01": "sangat", "K05": "butuh"}, ikuti=False).headers["Location"]
    # Admin kemudian mengubah CF aturan dan nama kebutuhan.
    sql("UPDATE aturan SET cf_pakar = 0.4")
    sql("UPDATE kebutuhan SET nama_kebutuhan = 'Nama baru' WHERE kode = 'K05'")
    teks = client.get(alamat).get_data(as_text=True)
    p03 = bagian_perhitungan(teks, "P03")
    assert "0,8 + 0,48 × (1 − 0,8) = 0,896" in p03
    assert "Melancarkan pencernaan (sulit BAB) (Butuh) →" in p03
    assert "89,6%" in teks


# ---------------------------------------------------------------------------
# Lihat perhitungan (9.3 no. 5, langkah 5)
# ---------------------------------------------------------------------------

def bagian_perhitungan(html, kode):
    """Potongan HTML 'Lihat perhitungan' untuk satu produk."""
    awal = html.index(f'class="perhitungan__produk" data-kode="{kode}"')
    akhir = html.find("</section>", awal)
    return html[awal:akhir]


def test_lihat_perhitungan_aloe_vera(client, jadi_tamu):
    jadi_tamu()
    teks = kirim(client, {"K01": "sangat", "K05": "butuh"}).get_data(as_text=True)
    assert '<details class="perhitungan">' in teks
    assert "Lihat perhitungan</summary>" in teks
    p03 = bagian_perhitungan(teks, "P03")
    # Baris 1: K01 Sangat butuh -> 0,8 x 1,0 = 0,8 (nilai awal)
    assert "Menurunkan berat badan (Sangat butuh) → Herbal Aloe Concentrate (Aloe Vera)" in p03
    assert "0,8 × 1,0 = 0,8" in p03
    assert "0,8 (nilai awal)" in p03
    # Baris 2: K05 Butuh -> 0,8 x 0,6 = 0,48; digabung menjadi 0,896
    assert "Melancarkan pencernaan (sulit BAB) (Butuh) → Herbal Aloe Concentrate (Aloe Vera)" in p03
    assert "0,8 × 0,6 = 0,48" in p03
    assert "0,8 + 0,48 × (1 − 0,8) = 0,896" in p03
    assert "0,896 = 89,6% (Sangat Sesuai)" in p03
    # Baris pertama tampil sebelum baris kedua (urutan penggabungan).
    assert p03.index("Menurunkan berat badan") < p03.index("Melancarkan pencernaan")


def test_perhitungan_urut_sama_dengan_hasil_dan_lengkap(client, jadi_tamu):
    jadi_tamu()
    teks = kirim(client, {"K01": "sangat", "K05": "butuh"}).get_data(as_text=True)
    urutan = re.findall(r'class="perhitungan__produk" data-kode="(P\d+)"', teks)
    assert urutan == urutan_produk(teks) == ["P03", "P01", "P02", "P05"]
    p05 = bagian_perhitungan(teks, "P05")
    assert "0,48 (nilai awal)" in p05
    assert "0,48 = 48,0% (Kurang Sesuai)" in p05


def test_perhitungan_tiga_kebutuhan(client, jadi_tamu):
    # Kasus 12.1 no. 4: P01 = 0,984 dari tiga aturan.
    jadi_tamu()
    teks = kirim(client, {"K01": "sangat", "K03": "sangat", "K04": "sangat"}).get_data(as_text=True)
    p01 = bagian_perhitungan(teks, "P01")
    assert p01.count("<tr>") == 3 + 1 + 1  # 3 baris aturan + kepala + kaki tabel
    assert "0,8 + 0,8 × (1 − 0,8) = 0,96" in p01
    assert "0,96 + 0,6 × (1 − 0,96) = 0,984" in p01
    assert "0,984 = 98,4% (Sangat Sesuai)" in p01


def test_perhitungan_tidak_tampil_bila_tanpa_hasil(client, jadi_tamu, sql):
    sql("INSERT INTO kebutuhan (kode, nama_kebutuhan) VALUES ('K09', 'Tujuan tanpa aturan')")
    jadi_tamu()
    teks = kirim(client, {"K09": "butuh"}).get_data(as_text=True)
    assert "Lihat perhitungan" not in teks


# ---------------------------------------------------------------------------
# Halaman publik lain: /produk dan /tentang (langkah 6)
# ---------------------------------------------------------------------------

def test_produk_tanpa_identitas_diarahkan_ke_beranda(client):
    resp = client.get("/produk")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/")


def test_produk_menampilkan_semua_produk_dan_peringatan(client, jadi_tamu):
    jadi_tamu()
    teks = client.get("/produk").get_data(as_text=True)
    kode = re.findall(r'class="kartu-produk[^"]*" data-kode="(P\d+)"', teks)
    assert kode == ["P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08"]
    assert "Personalized Protein Powder (PPP)" in teks
    assert "Herbalifeline" in teks
    assert "bukan nasihat medis" in teks
    assert "Produk ini bukan obat." in teks
    assert "rasa Formula 1 yang paling disukai pelanggan adalah vanila".lower() in teks.lower()


def test_produk_info_diberi_peringatan_dokter(client, jadi_member):
    jadi_member()
    teks = client.get("/produk").get_data(as_text=True)
    p08 = teks[teks.index('data-kode="P08"'):]
    assert ("Konsultasikan dengan dokter sebelum mengonsumsi produk ini, terutama jika Anda "
            "memiliki kondisi jantung atau sedang dalam pengobatan.") in p08
    p01 = teks[teks.index('data-kode="P01"'):teks.index('data-kode="P02"')]
    assert "Konsultasikan dengan dokter" not in p01


def test_tentang_terbuka_untuk_umum(client):
    resp = client.get("/tentang")
    assert resp.status_code == 200
    teks = resp.get_data(as_text=True)
    assert "Certainty Factor" in teks
    assert "Rumah Sehat Soteria" in teks
    assert "[Nama Anggota]" in teks
    assert teks.count("<h1") == 1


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
