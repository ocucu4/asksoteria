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
    for tombol in ("Daftar", "Masuk", "Mau coba?"):
        assert tombol in teks


# ---------------------------------------------------------------------------
# Gerbang akses (9.5, skenario 19)
# ---------------------------------------------------------------------------

def test_skenario_19_tanpa_identitas_konsultasi_diarahkan_ke_beranda(client):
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

def test_skenario_1_formula_satu_pertama(client, jadi_tamu):
    jadi_tamu()
    resp = kirim(client, {"K01": "sangat", "K05": "butuh"})
    assert resp.status_code == 200
    teks = resp.get_data(as_text=True)
    # Urutan hanya berdasarkan CF gabungan (turun), dibatasi 5 teratas. Formula 1 unggul
    # karena CF pakarnya untuk menurunkan berat badan paling tinggi (0,9).
    assert urutan_produk(teks) == ["P01", "P02", "P09", "P05", "P03"]
    # Kartu teratas = Formula 1, mendapat penanda "Paling sesuai".
    f1 = re.search(r'<li class="(kartu-hasil[^"]*)" data-kode="P01">(.*?)</li>', teks, re.S)
    assert "kartu-hasil--teratas" in f1.group(1)
    assert "Paling sesuai" in f1.group(2)
    assert "Formula 1 (Shake)" in f1.group(2)
    assert "92,4%" in f1.group(2)
    assert "Sangat Sesuai" in f1.group(2)
    assert "Cocok untuk: Menurunkan berat badan, Melancarkan pencernaan (sulit BAB)" in f1.group(2)


# Peringkat 1 ditentukan CF gabungan (turun) saja.
@pytest.mark.parametrize("pilihan, kode_teratas, label, ada_penanda", [
    ({"K01": "sangat", "K05": "butuh"}, "P01", "Sangat Sesuai", True),   # P01 0,924
    ({"K04": "sangat"}, "P01", "Sesuai", True),                         # P01 0,8
    ({"K08": "butuh"}, "P11", "Sesuai", True),                          # P11 0,54
])
def test_penanda_paling_sesuai_hanya_untuk_sesuai_ke_atas(client, jadi_tamu, pilihan,
                                                          kode_teratas, label, ada_penanda):
    jadi_tamu()
    teks = kirim(client, pilihan).get_data(as_text=True)
    assert urutan_produk(teks)[0] == kode_teratas
    kartu = re.search(r'<li class="(kartu-hasil[^"]*)" data-kode="' + kode_teratas + r'">(.*?)</li>',
                      teks, re.S)
    assert label in kartu.group(2)
    assert ("Paling sesuai" in teks) is ada_penanda
    assert ("kartu-hasil--teratas" in kartu.group(1)) is ada_penanda
    assert teks.count("kartu-hasil--teratas") == (1 if ada_penanda else 0)


def test_produk_di_bawah_ambang_tidak_tampil_ke_member(client, jadi_member):
    # K03 "sedikit" hanya menghasilkan CF gabungan < 0,5 (semua "Kurang Sesuai"),
    # sehingga tidak ada produk yang ditampilkan ke member di halaman riwayat.
    jadi_member()
    kirim(client, {"K03": "sedikit"})
    teks = client.get("/riwayat/1").get_data(as_text=True)
    assert urutan_produk(teks) == []
    assert "Belum ada produk yang cocok. Silakan tanyakan langsung ke penjual." in teks
    assert "Paling sesuai" not in teks and "kartu-hasil--teratas" not in teks


def test_threshold_cf_menyembunyikan_produk_di_bawah_0_5(client, jadi_tamu, jadi_admin):
    # K06+K07 "Butuh": hanya Collagen Plus (0,788) dan Herbalifeline (0,54) yang >= 0,5.
    # Produk lain (Protein 0,377; Formula 1 0,328; dll.) di bawah ambang tidak tampil ke
    # pengguna, tetapi tetap tersimpan lengkap dan terlihat oleh admin tanpa filter.
    jadi_tamu()
    alamat = kirim(client, {"K06": "butuh", "K07": "butuh"}, ikuti=False).headers["Location"]
    id_k = re.search(r"/hasil/(\d+)", alamat).group(1)
    teks = client.get(alamat).get_data(as_text=True)
    assert urutan_produk(teks) == ["P06", "P08"]
    assert "Kurang Sesuai" not in teks
    # Admin melihat semua produk apa adanya, termasuk yang "Kurang Sesuai".
    jadi_admin()
    teks_admin = client.get(f"/admin/riwayat?id={id_k}").get_data(as_text=True)
    assert urutan_produk(teks_admin) == ["P06", "P08", "P09", "P01", "P05"]
    assert "Kurang Sesuai" in teks_admin


def test_k02_butuh_memunculkan_produk_inti_naik_bb(client, jadi_tamu):
    # K02 "Butuh": Formula 1 (P01) dan Protein (P09) dengan cf_pakar 0,9 mencapai
    # 0,9 × 0,6 = 0,54 >= 0,5, jadi tetap tampil meski hanya satu tujuan dipilih.
    jadi_tamu()
    teks = kirim(client, {"K02": "butuh"}).get_data(as_text=True)
    assert urutan_produk(teks) == ["P01", "P09"]
    kartu_p01 = re.search(r'data-kode="P01">(.*?)</li>', teks, re.S).group(1)
    assert "54,0%" in kartu_p01 and "Sesuai" in kartu_p01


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
        ("P01", 0.924, "Sangat Sesuai"),
        ("P02", 0.9, "Sangat Sesuai"),
        ("P09", 0.8, "Sesuai"),
        ("P05", 0.678, "Sesuai"),
        ("P03", 0.632, "Sesuai"),
        ("P04", 0.6, "Sesuai"),
        ("P06", 0.2, "Kurang Sesuai"),
        ("P10", 0.2, "Kurang Sesuai"),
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
    kirim(client, semua)
    # Diperiksa dari data tersimpan, bukan tampilan (tampilan dibatasi 5 produk teratas).
    produk_hasil = [r[0] for r in sql(
        "SELECT p.kode FROM hasil_konsultasi h JOIN produk p USING (id_produk)")]
    assert "P07" not in produk_hasil          # PPP (tambahan) tidak ikut dihitung
    assert "P08" in produk_hasil              # P08 kini rekomendasi, ikut dihitung
    jenis = sql("SELECT DISTINCT p.jenis FROM hasil_konsultasi h JOIN produk p USING (id_produk)")
    assert [r[0] for r in jenis] == ["rekomendasi"]


def test_skenario_10_aturan_baru_mengubah_hasil(client, jadi_tamu, sql):
    jadi_tamu()
    sebelum = urutan_produk(kirim(client, {"K05": "sangat"}).get_data(as_text=True))
    assert "P02" not in sebelum
    sql("INSERT INTO aturan (id_kebutuhan, id_produk, cf_pakar) "
        "SELECT k.id_kebutuhan, p.id_produk, 0.6 FROM kebutuhan k, produk p "
        "WHERE k.kode = 'K05' AND p.kode = 'P02'")
    sesudah = urutan_produk(kirim(client, {"K05": "sangat"}).get_data(as_text=True))
    assert "P02" in sesudah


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


def test_skenario_33_muat_ulang_hasil_tidak_menggandakan_data(client, jadi_tamu, sql):
    id_tamu = jadi_tamu()
    resp = kirim(client, {"K01": "sangat", "K05": "butuh"}, ikuti=False)
    alamat = resp.headers["Location"]
    for _ in range(3):  # pengguna menekan muat ulang tiga kali
        ulang = client.get(alamat)
        assert ulang.status_code == 200
        assert urutan_produk(ulang.get_data(as_text=True)) == ["P01", "P02", "P09", "P05", "P03"]
    assert jumlah(sql, "konsultasi") == 1
    assert jumlah(sql, "detail_konsultasi") == 2
    assert jumlah(sql, "hasil_konsultasi") == 8
    assert sql("SELECT jumlah_coba FROM tamu WHERE id_tamu = ?", (id_tamu,))[0][0] == 1


def test_skenario_34_member_tidak_bisa_membuka_hasil_member_lain(client, jadi_member):
    jadi_member("ani")
    id_ani = id_dari_lokasi(kirim(client, {"K08": "butuh"}, ikuti=False))
    assert client.get(f"/hasil/{id_ani}").status_code == 200
    jadi_member("budi")
    assert client.get(f"/hasil/{id_ani}").status_code == 404
    assert client.get(f"/hasil/{id_ani + 1}").status_code == 404  # nomor tebakan


def test_skenario_34_tamu_tidak_bisa_membuka_hasil_tamu_lain(client, jadi_tamu):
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
         "cf_pakar": 0.2, "cf_user": 1.0, "nilai": 0.2, "gabungan": 0.2},
        {"kebutuhan": "K05", "nama_kebutuhan": "Melancarkan pencernaan (sulit BAB)",
         "cf_pakar": 0.9, "cf_user": 0.6, "nilai": 0.54, "gabungan": 0.632},
    ]


def test_skenario_35_hasil_lama_tampil_apa_adanya_setelah_aturan_diubah(client, jadi_tamu, jadi_admin, sql):
    jadi_tamu()
    alamat = kirim(client, {"K01": "sangat", "K05": "butuh"}, ikuti=False).headers["Location"]
    id_k = re.search(r"/hasil/(\d+)", alamat).group(1)
    # Admin kemudian mengubah CF aturan dan nama kebutuhan.
    sql("UPDATE aturan SET cf_pakar = 0.4")
    sql("UPDATE kebutuhan SET nama_kebutuhan = 'Nama baru' WHERE kode = 'K05'")
    # Perhitungan rinci kini hanya di detail admin (pakar), bukan di halaman pengguna.
    jadi_admin()
    teks = client.get(f"/admin/riwayat?id={id_k}").get_data(as_text=True)
    p03 = bagian_perhitungan(teks, "P03")
    assert "0,2 + 0,54 × (1 − 0,2) = 0,632" in p03
    assert "Melancarkan pencernaan (sulit BAB) (Butuh) →" in p03
    assert "63,2%" in teks


# ---------------------------------------------------------------------------
# Lihat perhitungan (9.3 no. 5, langkah 5)
# ---------------------------------------------------------------------------

def bagian_perhitungan(html, kode):
    """Potongan HTML 'Lihat perhitungan' untuk satu produk."""
    awal = html.index(f'class="perhitungan__produk" data-kode="{kode}"')
    akhir = html.find("</section>", awal)
    return html[awal:akhir]


def perhitungan_admin(client, jadi_admin, pilihan):
    """Kirim konsultasi (sebagai tamu), lalu ambil detail admin yang memuat perhitungan.

    Perhitungan CF kini hanya tampil untuk admin (pakar), tidak untuk pengguna/member.
    """
    alamat = kirim(client, pilihan, ikuti=False).headers["Location"]
    id_k = re.search(r"/hasil/(\d+)", alamat).group(1)
    jadi_admin()
    return client.get(f"/admin/riwayat?id={id_k}").get_data(as_text=True)


def test_perhitungan_disembunyikan_dari_pengguna(client, jadi_tamu, jadi_admin):
    """'Lihat perhitungan' tak muncul di halaman hasil pengguna, tapi tetap ada untuk admin."""
    jadi_tamu()
    alamat = kirim(client, {"K01": "sangat"}, ikuti=False).headers["Location"]
    id_k = re.search(r"/hasil/(\d+)", alamat).group(1)
    assert "Lihat perhitungan" not in client.get(alamat).get_data(as_text=True)
    jadi_admin()
    assert "Lihat perhitungan" in client.get(f"/admin/riwayat?id={id_k}").get_data(as_text=True)


def test_lihat_perhitungan_aloe_vera(client, jadi_tamu, jadi_admin):
    jadi_tamu()
    teks = perhitungan_admin(client, jadi_admin, {"K01": "sangat", "K05": "butuh"})
    assert '<details class="perhitungan">' in teks
    assert "Lihat perhitungan</summary>" in teks
    p03 = bagian_perhitungan(teks, "P03")
    # Baris 1: K01 Sangat butuh -> 0,2 x 1,0 = 0,2 (nilai awal)
    assert "Menurunkan berat badan (Sangat butuh) → Herbal Aloe Concentrate (Aloe Vera)" in p03
    assert "0,2 × 1,0 = 0,2" in p03
    assert "0,2 (nilai awal)" in p03
    # Baris 2: K05 Butuh -> 0,9 x 0,6 = 0,54; digabung menjadi 0,632
    assert "Melancarkan pencernaan (sulit BAB) (Butuh) → Herbal Aloe Concentrate (Aloe Vera)" in p03
    assert "0,9 × 0,6 = 0,54" in p03
    assert "0,2 + 0,54 × (1 − 0,2) = 0,632" in p03
    assert "0,632 = 63,2% (Sesuai)" in p03
    # Baris pertama tampil sebelum baris kedua (urutan penggabungan).
    assert p03.index("Menurunkan berat badan") < p03.index("Melancarkan pencernaan")


def test_perhitungan_urut_sama_dengan_hasil_dan_lengkap(client, jadi_tamu, jadi_admin):
    jadi_tamu()
    teks = perhitungan_admin(client, jadi_admin, {"K01": "sangat", "K05": "butuh"})
    urutan = re.findall(r'class="perhitungan__produk" data-kode="(P\d+)"', teks)
    assert urutan == urutan_produk(teks) == ["P01", "P02", "P09", "P05", "P03", "P04", "P06", "P10"]
    p06 = bagian_perhitungan(teks, "P06")
    assert "0,2 (nilai awal)" in p06
    assert "0,2 = 20,0% (Kurang Sesuai)" in p06


def test_perhitungan_tiga_kebutuhan(client, jadi_tamu, jadi_admin):
    # P01 = 0,998 dari tiga aturan (K01 0,9; K03 0,9; K04 0,8).
    jadi_tamu()
    teks = perhitungan_admin(client, jadi_admin, {"K01": "sangat", "K03": "sangat", "K04": "sangat"})
    p01 = bagian_perhitungan(teks, "P01")
    assert p01.count("<tr>") == 3 + 1 + 1  # 3 baris aturan + kepala + kaki tabel
    assert "0,9 + 0,9 × (1 − 0,9) = 0,99" in p01
    assert "0,99 + 0,8 × (1 − 0,99) = 0,998" in p01
    assert "0,998 = 99,8% (Sangat Sesuai)" in p01


def test_perhitungan_tidak_tampil_bila_tanpa_hasil(client, jadi_tamu, jadi_admin, sql):
    sql("INSERT INTO kebutuhan (kode, nama_kebutuhan) VALUES ('K09', 'Tujuan tanpa aturan')")
    jadi_tamu()
    teks = perhitungan_admin(client, jadi_admin, {"K09": "butuh"})
    assert "Lihat perhitungan" not in teks


# ---------------------------------------------------------------------------
# Halaman publik lain: /produk dan /tentang (langkah 6)
# ---------------------------------------------------------------------------

def test_produk_terbuka_untuk_umum(client):
    """Halaman publik: pengunjung tanpa identitas boleh melihat katalog produk."""
    resp = client.get("/produk")
    assert resp.status_code == 200
    teks = resp.get_data(as_text=True)
    assert "Produk Rumah Sehat Soteria" in teks
    assert "Formula 1" in teks


def test_produk_menampilkan_semua_produk_dan_peringatan(client, jadi_tamu):
    jadi_tamu()
    teks = client.get("/produk").get_data(as_text=True)
    kode = re.findall(r'class="kartu-produk[^"]*" data-kode="(P\d+)"', teks)
    assert kode == ["P01", "P02", "P03", "P04", "P05", "P06", "P08", "P09", "P10", "P11", "P07"]
    assert "Personalized Protein Powder (PPP)" in teks
    assert "Herbalifeline" in teks
    assert "bukan nasihat medis" in teks
    assert "Produk ini bukan obat." in teks
    assert "rasa Formula 1 yang paling disukai pelanggan adalah vanila".lower() in teks.lower()


def test_produk_info_diberi_peringatan_dokter(client, jadi_member):
    """P08 sekarang rekomendasi, bukan info; peringatan dokter tidak tampil."""
    jadi_member()
    teks = client.get("/produk").get_data(as_text=True)
    # Tidak ada produk berjenis 'info', jadi peringatan dokter tidak muncul.
    assert "Konsultasikan dengan dokter" not in teks


def test_katalog_member_punya_tautan_detail(client, jadi_member):
    """Member melihat katalog dengan kartu yang bisa diklik ke halaman detail."""
    jadi_member()
    teks = client.get("/produk").get_data(as_text=True)
    assert 'href="/produk/P01"' in teks
    assert "kartu-produk--taut" in teks


def test_katalog_tamu_dan_publik_tanpa_tautan_detail(client, jadi_tamu):
    """Tamu maupun pengunjung publik tidak mendapat tautan ke detail produk."""
    teks_publik = client.get("/produk").get_data(as_text=True)
    assert 'href="/produk/P01"' not in teks_publik
    assert "kartu-produk--taut" not in teks_publik
    jadi_tamu()
    teks_tamu = client.get("/produk").get_data(as_text=True)
    assert 'href="/produk/P01"' not in teks_tamu


def test_detail_produk_khusus_member(client, jadi_tamu):
    """Publik dan tamu diarahkan ke /masuk; hanya member yang boleh membuka detail."""
    assert client.get("/produk/P01").headers["Location"].endswith("/masuk")
    jadi_tamu()
    assert client.get("/produk/P01").headers["Location"].endswith("/masuk")


def test_detail_produk_member_menampilkan_tujuan_cocok(client, jadi_member):
    jadi_member()
    resp = client.get("/produk/P01")
    assert resp.status_code == 200
    teks = resp.get_data(as_text=True)
    assert "Formula 1 (Shake)" in teks
    assert "Cocok untuk tujuan" in teks
    assert "Menurunkan berat badan" in teks
    assert 'href="/konsultasi"' in teks          # tombol "Mulai konsultasi"
    assert teks.count("<h1") == 1


def test_detail_produk_kode_tidak_ada_404(client, jadi_member):
    jadi_member()
    assert client.get("/produk/TIDAKADA").status_code == 404


def test_detail_produk_menampilkan_badge_tingkat(client, jadi_member):
    """Tiap tujuan diberi badge tingkat kecocokan versi pemilik toko (tanpa persen)."""
    jadi_member()
    teks = client.get("/produk/P07").get_data(as_text=True)   # P07 punya aturan cf 0.6
    assert "badge-tingkat" in teks
    assert "Sesuai" in teks
    assert "Berdasarkan pengalaman pemilik toko" in teks
    assert "%" not in teks.split("Cocok untuk tujuan")[1].split("Mulai konsultasi")[0]


def test_halaman_500(app):
    """Kesalahan server menampilkan halaman 500 yang ramah, bukan jejak galat."""
    @app.route("/_uji-boom")
    def _boom():
        raise RuntimeError("meledak")
    app.config["PROPAGATE_EXCEPTIONS"] = False
    resp = app.test_client().get("/_uji-boom")
    assert resp.status_code == 500
    teks = resp.get_data(as_text=True)
    assert "500" in teks
    assert "Terjadi kesalahan" in teks


def test_tentang_terbuka_untuk_umum(client):
    resp = client.get("/tentang")
    assert resp.status_code == 200
    teks = resp.get_data(as_text=True)
    assert "Certainty Factor" in teks
    assert "Rumah Sehat Soteria" in teks
    assert teks.count("<h1") == 1


# ---------------------------------------------------------------------------
# Kotak "Tambahan opsional" PPP (bagian 5)
# ---------------------------------------------------------------------------

TEKS_PPP = "Tambahan opsional: Personalized Protein Powder (PPP)"


@pytest.mark.parametrize("pilihan, tampil", [
    ({"K01": "sangat"}, True),                 # F1 0,9 Sangat Sesuai + K01
    ({"K03": "butuh"}, True),                  # F1 0,54 Sesuai + K03
    ({"K04": "sangat"}, False),                # F1 0,8 Sesuai tetapi bukan K01-K03
    ({"K02": "sangat", "K04": "sangat"}, True),  # F1 0,98 Sangat Sesuai + K02
    ({"K05": "sangat"}, False),                # F1 0,4 Kurang Sesuai
])
def test_kotak_ppp(client, jadi_tamu, pilihan, tampil):
    jadi_tamu()
    teks = kirim(client, pilihan).get_data(as_text=True)
    assert (TEKS_PPP in teks) is tampil


# ---------------------------------------------------------------------------
# Kasus tepi 9.5 (skenario 2, 3, 23)
# ---------------------------------------------------------------------------

def test_skenario_2_dan_23_tanpa_kebutuhan_percobaan_tidak_berkurang(client, jadi_tamu, sql):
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
    assert jumlah(sql, "aturan") == 49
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
    assert sql("SELECT nilai_cf FROM hasil_konsultasi")[0][0] == 0.9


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


# ---------------------------------------------------------------------------
# Akun member (langkah 7, bagian 9.1.2)
# ---------------------------------------------------------------------------

DATA_DAFTAR = {
    "username": "siti_01",
    "email": "Siti@Contoh.test",
    "no_telp": "0812-3456-7890",
    "nama_tampilan": "Siti",
    "password": "rahasia123",
    "konfirmasi": "rahasia123",
    "setuju": "ya",
}


def daftar(client, **ubah):
    data = {**DATA_DAFTAR, **ubah}
    data = {k: v for k, v in data.items() if v is not None}
    return client.post("/daftar", data=data)


def masuk(client, identitas, password):
    return client.post("/masuk", data={"identitas": identitas, "password": password})


def keluar_sesi(client):
    with client.session_transaction() as s:
        s.clear()


def test_daftar_berhasil_langsung_masuk(client, sql):
    resp = daftar(client)
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/konsultasi")
    akun = sql("SELECT * FROM pengguna")[0]
    assert akun["username"] == "siti_01"
    assert akun["email"] == "siti@contoh.test"          # disimpan huruf kecil
    assert akun["no_telp"] == "6281234567890"
    assert akun["nama_tampilan"] == "Siti"
    assert akun["setuju_pada"]
    assert akun["password_hash"] != "rahasia123"         # hanya hash
    assert "rahasia123" not in akun["password_hash"]
    with client.session_transaction() as s:
        assert s["pengguna_id"] == akun["id_pengguna"]
    teks = client.get("/konsultasi").get_data(as_text=True)
    assert "Halo, Siti" in teks


def test_skenario_11_username_sudah_dipakai(client, sql):
    daftar(client)
    keluar_sesi(client)
    resp = daftar(client, username="SITI_01", email="lain@contoh.test")  # beda huruf besar-kecil
    assert resp.status_code == 400
    assert "Username sudah dipakai." in resp.get_data(as_text=True)
    assert jumlah(sql, "pengguna") == 1


@pytest.mark.parametrize("ubah, pesan", [
    ({"password": "pendek", "konfirmasi": "pendek"}, "Kata sandi minimal 8 karakter."),
    ({"konfirmasi": "berbeda123"}, "Konfirmasi kata sandi tidak sama."),
])
def test_skenario_12_kata_sandi_ditolak(client, sql, ubah, pesan):
    resp = daftar(client, **ubah)
    assert resp.status_code == 400
    assert pesan in resp.get_data(as_text=True)
    assert jumlah(sql, "pengguna") == 0


@pytest.mark.parametrize("email", ["bukan-email", "a@b", "spasi @contoh.test", ""])
def test_skenario_24_email_tidak_valid(client, sql, email):
    resp = daftar(client, email=email)
    assert resp.status_code == 400
    assert "Format email tidak valid." in resp.get_data(as_text=True)
    assert jumlah(sql, "pengguna") == 0


def test_skenario_24_email_sudah_terdaftar(client, sql):
    daftar(client)
    keluar_sesi(client)
    resp = daftar(client, username="orang_lain", email="SITI@contoh.test")
    assert "Email sudah terdaftar." in resp.get_data(as_text=True)
    assert jumlah(sql, "pengguna") == 1


@pytest.mark.parametrize("nomor", ["08123abc890", "0812345", "+1 555 1234567", "",
                                   "081234567890123456"])
def test_skenario_25_telepon_tidak_valid(client, sql, nomor):
    resp = daftar(client, no_telp=nomor)
    assert resp.status_code == 400
    assert "Nomor telepon tidak valid." in resp.get_data(as_text=True)
    assert jumlah(sql, "pengguna") == 0


@pytest.mark.parametrize("nomor", ["081234567890", "+6281234567890", "6281234567890",
                                   "+62 812-3456-7890"])
def test_skenario_25_telepon_dinormalkan(client, sql, nomor):
    assert daftar(client, no_telp=nomor).status_code == 302
    assert sql("SELECT no_telp FROM pengguna")[0][0] == "6281234567890"


def test_skenario_26_tanpa_persetujuan(client, sql):
    resp = daftar(client, setuju=None)
    assert resp.status_code == 400
    assert "Centang persetujuan" in resp.get_data(as_text=True)
    assert jumlah(sql, "pengguna") == 0


def test_form_daftar_memuat_teks_persetujuan_lengkap(client):
    teks = client.get("/daftar").get_data(as_text=True)
    assert ("Saya setuju email dan nomor telepon saya digunakan untuk pemulihan akun dan untuk "
            "dihubungi oleh Rumah Sehat Soteria, tidak dibagikan ke pihak lain, dan saya "
            "memahami bahwa rekomendasi ini bukan nasihat medis.") in teks


def test_form_daftar_gagal_tidak_mengembalikan_kata_sandi(client):
    teks = daftar(client, email="salah").get_data(as_text=True)
    assert "rahasia123" not in teks
    assert 'value="siti_01"' in teks


@pytest.mark.parametrize("identitas", ["siti_01", "SITI_01", "siti@contoh.test",
                                       "Siti@Contoh.Test"])
def test_masuk_dengan_username_atau_email(client, identitas):
    daftar(client)
    keluar_sesi(client)
    resp = masuk(client, identitas, "rahasia123")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/")      # member diarahkan ke beranda, bukan konsultasi


@pytest.mark.parametrize("identitas, sandi", [("siti_01", "salah12345"), ("tidakada", "rahasia123")])
def test_skenario_6_masuk_gagal_pesan_sama(client, identitas, sandi):
    daftar(client)
    keluar_sesi(client)
    resp = masuk(client, identitas, sandi)
    assert resp.status_code == 401
    assert "Nama pengguna atau kata sandi salah." in resp.get_data(as_text=True)
    with client.session_transaction() as s:
        assert "pengguna_id" not in s


def test_masuk_menghapus_sesi_tamu(client, jadi_tamu):
    daftar(client)
    keluar_sesi(client)
    jadi_tamu()
    masuk(client, "siti_01", "rahasia123")
    with client.session_transaction() as s:
        assert "tamu_id" not in s
        assert "pengguna_id" in s


def test_keluar(client):
    daftar(client)
    resp = client.post("/keluar")
    assert resp.status_code == 302
    with client.session_transaction() as s:
        assert "pengguna_id" not in s
    assert client.get("/riwayat").status_code == 302


def test_keluar_hanya_lewat_post(client):
    daftar(client)
    assert client.get("/keluar").status_code == 405


# ---------------------------------------------------------------------------
# Riwayat member (skenario 13, 15, 16, 31)
# ---------------------------------------------------------------------------

def test_skenario_13_konsultasi_member_muncul_di_riwayat(client, sql):
    daftar(client)
    kirim(client, {"K01": "sangat", "K05": "butuh"})
    id_pengguna = sql("SELECT id_pengguna FROM pengguna")[0][0]
    assert sql("SELECT id_pengguna FROM konsultasi")[0][0] == id_pengguna
    teks = client.get("/riwayat").get_data(as_text=True)
    assert "Tujuan: Menurunkan berat badan, Melancarkan pencernaan (sulit BAB)" in teks
    assert "Produk teratas: Formula 1 (Shake) (92,4%, Sangat Sesuai)" in teks


def test_riwayat_terbaru_di_atas_dan_detail_bisa_dibuka(client, sql):
    daftar(client)
    kirim(client, {"K06": "butuh"})
    kirim(client, {"K08": "butuh"})
    sql("UPDATE konsultasi SET tanggal = '2026-11-01 08:00:00' WHERE id_konsultasi = 1")
    teks = client.get("/riwayat").get_data(as_text=True)
    # Konsultasi terbaru (K08 Menambah energi) tampil di atas yang lama (K06 Menjaga persendian).
    assert teks.index("Menambah energi") < teks.index("Menjaga persendian")
    assert "1 November 2026, 08.00" in teks
    detail = client.get("/riwayat/1")
    assert detail.status_code == 200
    isi = detail.get_data(as_text=True)
    assert "Collagen Plus Powder (Kolagen)" in isi
    assert "Lihat perhitungan" not in isi      # perhitungan CF kini hanya untuk admin
    assert "bukan nasihat medis" in isi


def test_skenario_15_riwayat_tanpa_login(client, jadi_tamu):
    resp = client.get("/riwayat")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/masuk")
    jadi_tamu()  # tamu juga bukan member
    assert client.get("/riwayat").headers["Location"].endswith("/masuk")
    assert client.get("/riwayat/1").headers["Location"].endswith("/masuk")


def test_skenario_16_riwayat_orang_lain_404(client, jadi_member, jadi_tamu):
    jadi_member("ani")
    kirim(client, {"K08": "butuh"})                     # konsultasi 1 milik ani
    jadi_tamu()
    kirim(client, {"K07": "butuh"})                     # konsultasi 2 milik tamu
    jadi_member("budi")
    for nomor in (1, 2, 999):
        resp = client.get(f"/riwayat/{nomor}")
        assert resp.status_code == 404
        teks = resp.get_data(as_text=True)
        assert "Tidak ditemukan" in teks
        assert "Teh Energi" not in teks and "Collagen" not in teks
    assert "Teh Energi" not in client.get("/riwayat").get_data(as_text=True)


def test_skenario_14_konsultasi_tamu_tidak_muncul_di_riwayat_member(client, jadi_tamu,
                                                                     jadi_member, sql):
    id_tamu = jadi_tamu()
    kirim(client, {"K07": "butuh"})
    baris = sql("SELECT id_pengguna, id_tamu FROM konsultasi")
    assert [tuple(r) for r in baris] == [(None, id_tamu)]
    jadi_member()
    assert "Collagen" not in client.get("/riwayat").get_data(as_text=True)


def test_skenario_31_member_tidak_dibatasi(client, jadi_member, sql):
    jadi_member()
    for _ in range(7):
        assert kirim(client, {"K08": "butuh"}).status_code == 200
    assert jumlah(sql, "konsultasi") == 7


def test_email_dan_telepon_tidak_tampil_di_halaman_member(client):
    daftar(client)
    kirim(client, {"K08": "butuh"})
    for alamat in ("/", "/konsultasi", "/hasil/1", "/produk", "/riwayat", "/riwayat/1", "/tentang"):
        teks = client.get(alamat).get_data(as_text=True)
        assert "siti@contoh.test" not in teks.lower(), alamat
        assert "6281234567890" not in teks, alamat


# ---------------------------------------------------------------------------
# Tamu dan batas 5 percobaan (langkah 7a, bagian 9.1.1)
# ---------------------------------------------------------------------------

def mulai_tamu(client):
    return client.post("/tamu")


def test_skenario_20_coba_sebagai_tamu(client, sql):
    resp = mulai_tamu(client)
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/konsultasi")
    teks = client.get("/konsultasi").get_data(as_text=True)
    assert "Sisa percobaan: 5 dari 5" in teks
    tamu = sql("SELECT id_tamu, token, jumlah_coba FROM tamu")
    assert len(tamu) == 1
    assert len(tamu[0]["token"]) >= 32
    assert tamu[0]["jumlah_coba"] == 0
    with client.session_transaction() as s:
        assert s["tamu_id"] == tamu[0]["id_tamu"]


def test_tamu_ulang_melanjutkan_tamu_yang_sama(client, sql):
    mulai_tamu(client)
    kirim(client, {"K08": "butuh"})
    mulai_tamu(client)
    mulai_tamu(client)
    assert jumlah(sql, "tamu") == 1
    assert "Sisa percobaan: 4 dari 5" in client.get("/konsultasi").get_data(as_text=True)


def test_tamu_hanya_lewat_post(client):
    assert client.get("/tamu").status_code == 405


def test_member_yang_menekan_tamu_tidak_menjadi_tamu(client, jadi_member, sql):
    jadi_member()
    mulai_tamu(client)
    assert jumlah(sql, "tamu") == 0
    with client.session_transaction() as s:
        assert "tamu_id" not in s and "pengguna_id" in s


def test_skenario_21_lima_konsultasi_berhasil(client, sql):
    mulai_tamu(client)
    for ke in range(1, 6):
        resp = kirim(client, {"K08": "butuh"})
        assert resp.status_code == 200, ke
    assert jumlah(sql, "konsultasi") == 5
    assert sql("SELECT jumlah_coba FROM tamu")[0][0] == 5
    teks = client.get("/konsultasi").get_data(as_text=True)
    assert "Batas percobaan tamu sudah habis" in teks


def test_skenario_22_konsultasi_keenam_ditolak(client, sql):
    mulai_tamu(client)
    for _ in range(5):
        kirim(client, {"K08": "butuh"})
    get = client.get("/konsultasi")
    assert get.status_code == 403
    assert "Batas percobaan tamu sudah habis" in get.get_data(as_text=True)
    post = kirim(client, {"K08": "butuh"})
    assert post.status_code == 403
    teks = post.get_data(as_text=True)
    assert "Batas percobaan tamu sudah habis" in teks
    assert 'href="/daftar"' in teks and 'href="/masuk"' in teks
    assert jumlah(sql, "konsultasi") == 5
    assert sql("SELECT jumlah_coba FROM tamu")[0][0] == 5


def test_batas_tamu_diperiksa_di_server_bukan_cookie(client, jadi_tamu, sql):
    # Penghitung ada di basis data; sesi hanya memuat id_tamu.
    jadi_tamu(jumlah_coba=5)
    with client.session_transaction() as s:
        assert set(s.keys()) == {"tamu_id"}
    assert kirim(client, {"K08": "butuh"}).status_code == 403
    assert jumlah(sql, "konsultasi") == 0


def test_tamu_habis_tetap_bisa_melihat_hasil_dan_produk(client, sql):
    mulai_tamu(client)
    for _ in range(5):
        kirim(client, {"K08": "butuh"})
    assert client.get("/hasil/5").status_code == 200
    assert client.get("/produk").status_code == 200


def test_simpan_konsultasi_menolak_tamu_yang_sudah_habis(app, sql):
    # Lapisan kedua: walaupun pemeriksaan awal terlewati (dua kiriman bersamaan),
    # penyimpanan menolak dan tidak menyisakan data setengah jadi.
    import app as modul_app
    import db as modul_db
    sql("INSERT INTO tamu (token, jumlah_coba) VALUES ('x', 5)")
    conn = modul_db.sambung(app.config["DATABASE"])
    try:
        kebutuhan = modul_app.daftar_kebutuhan(conn)
        aturan, produk = modul_app.muat_basis_pengetahuan(conn)
        hasil, langkah = modul_app.cf.hitung_cf({"K08": 0.6}, aturan, {})
        with pytest.raises(modul_app.BatasTamuHabis):
            modul_app.simpan_konsultasi(conn, {"K08": 0.6}, hasil, langkah, kebutuhan,
                                        produk, id_tamu=1)
    finally:
        conn.close()
    assert jumlah(sql, "konsultasi") == 0
    assert jumlah(sql, "detail_konsultasi") == 0
    assert sql("SELECT jumlah_coba FROM tamu")[0][0] == 5


def test_tamu_mendaftar_sesi_tamu_dihapus_dan_konsultasi_tidak_pindah(client, sql):
    mulai_tamu(client)
    kirim(client, {"K08": "butuh"})
    daftar(client)
    with client.session_transaction() as s:
        assert "tamu_id" not in s and "pengguna_id" in s
    assert sql("SELECT id_pengguna FROM konsultasi")[0][0] is None
    assert "Belum ada konsultasi" in client.get("/riwayat").get_data(as_text=True)
    assert client.get("/hasil/1").status_code == 404


def test_navigasi_sesuai_peran(client, jadi_member):
    teks = client.get("/").get_data(as_text=True)
    assert "Mau coba?" in teks and "Riwayat Saya" not in teks
    mulai_tamu(client)
    teks = client.get("/").get_data(as_text=True)
    assert "Mau coba?" in teks and "Riwayat Saya" not in teks
    jadi_member("rina")
    teks = client.get("/").get_data(as_text=True)
    assert "Halo, rina" in teks and "Riwayat Saya" in teks and "Keluar" in teks
    assert "Coba sebagai Tamu" not in teks


# ---------------------------------------------------------------------------
# Lupa kata sandi (langkah 7b, bagian 9.1.3; skenario 27-30)
# ---------------------------------------------------------------------------

def minta_reset(client, email):
    return client.post("/lupa-sandi", data={"email": email})


def tautan_dari(surat):
    m = re.search(r"http://localhost(/reset/\S+)", surat["isi"])
    assert m, surat["isi"]
    return m.group(1)


def test_skenario_27_respons_sama_email_hanya_untuk_yang_terdaftar(client, kotak_surat):
    daftar(client)
    keluar_sesi(client)
    terdaftar = minta_reset(client, "SITI@contoh.test")
    tidak_terdaftar = minta_reset(client, "orang.lain@contoh.test")
    assert terdaftar.status_code == tidak_terdaftar.status_code == 200
    assert terdaftar.get_data() == tidak_terdaftar.get_data()
    teks = terdaftar.get_data(as_text=True)
    assert ("Jika email terdaftar, tautan untuk mengatur ulang kata sandi telah dikirim. "
            "Periksa kotak masuk dan folder spam.") in teks
    assert len(kotak_surat) == 1
    surat = kotak_surat[0]
    assert surat["ke"] == "siti@contoh.test"
    assert "30 menit" in surat["isi"]
    assert "Abaikan email ini jika Anda tidak meminta reset." in surat["isi"]
    assert "/reset/" not in teks  # tautan tidak pernah tampil di halaman web


def test_lupa_sandi_email_tidak_valid(client, kotak_surat):
    resp = minta_reset(client, "bukan-email")
    assert resp.status_code == 400
    assert "Masukkan alamat email yang valid." in resp.get_data(as_text=True)
    assert kotak_surat == []


def test_lupa_sandi_tanpa_smtp_mencetak_tautan_ke_terminal(client, capsys):
    daftar(client)
    keluar_sesi(client)
    resp = minta_reset(client, "siti@contoh.test")
    keluaran = capsys.readouterr().out
    assert re.search(r"http://localhost/reset/\S+", keluaran)
    assert "siti@contoh.test" not in keluaran
    assert "/reset/" not in resp.get_data(as_text=True)


def test_skenario_28_dan_30_reset_sekali_pakai(client, kotak_surat, sql):
    daftar(client)
    keluar_sesi(client)
    minta_reset(client, "siti@contoh.test")
    tautan = tautan_dari(kotak_surat[0])
    form = client.get(tautan)
    assert form.status_code == 200
    assert "Kata sandi baru" in form.get_data(as_text=True)

    hash_lama = sql("SELECT password_hash FROM pengguna")[0][0]
    resp = client.post(tautan, data={"password": "sandiBaru99", "konfirmasi": "sandiBaru99"})
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/masuk")
    assert "Kata sandi berhasil diubah." in client.get("/masuk").get_data(as_text=True)
    assert sql("SELECT password_hash FROM pengguna")[0][0] != hash_lama

    # Pemakaian kedua ditolak.
    for ulang in (client.get(tautan),
                  client.post(tautan, data={"password": "lainLagi99", "konfirmasi": "lainLagi99"})):
        assert ulang.status_code == 400
        teks = ulang.get_data(as_text=True)
        assert "Tautan tidak valid atau sudah kedaluwarsa." in teks
        assert 'href="/lupa-sandi"' in teks

    # Skenario 30: kata sandi lama gagal, baru berhasil.
    assert masuk(client, "siti_01", "rahasia123").status_code == 401
    assert masuk(client, "siti_01", "sandiBaru99").status_code == 302


def test_reset_mengakhiri_sesi_yang_sedang_aktif(client, kotak_surat):
    daftar(client)                       # masih dalam keadaan login
    minta_reset(client, "siti@contoh.test")
    client.post(tautan_dari(kotak_surat[0]),
                data={"password": "sandiBaru99", "konfirmasi": "sandiBaru99"})
    with client.session_transaction() as s:
        assert "pengguna_id" not in s


@pytest.mark.parametrize("data, pesan", [
    ({"password": "pendek", "konfirmasi": "pendek"}, "Kata sandi minimal 8 karakter."),
    ({"password": "sandiBaru99", "konfirmasi": "beda12345"}, "Konfirmasi kata sandi tidak sama."),
])
def test_reset_validasi_kata_sandi(client, kotak_surat, sql, data, pesan):
    daftar(client)
    keluar_sesi(client)
    minta_reset(client, "siti@contoh.test")
    tautan = tautan_dari(kotak_surat[0])
    hash_lama = sql("SELECT password_hash FROM pengguna")[0][0]
    resp = client.post(tautan, data=data)
    assert resp.status_code == 400
    assert pesan in resp.get_data(as_text=True)
    assert sql("SELECT password_hash FROM pengguna")[0][0] == hash_lama
    assert client.get(tautan).status_code == 200  # tautan masih bisa dipakai


def test_skenario_29_tautan_kedaluwarsa(client, kotak_surat, monkeypatch):
    import time
    daftar(client)
    keluar_sesi(client)
    sekarang = time.time()
    with monkeypatch.context() as m:
        m.setattr(time, "time", lambda: sekarang - (30 * 60 + 5))  # dibuat 30 menit 5 detik lalu
        minta_reset(client, "siti@contoh.test")
    resp = client.get(tautan_dari(kotak_surat[0]))
    assert resp.status_code == 400
    assert "Tautan tidak valid atau sudah kedaluwarsa." in resp.get_data(as_text=True)


def test_tautan_29_menit_masih_berlaku(client, kotak_surat, monkeypatch):
    import time
    daftar(client)
    keluar_sesi(client)
    sekarang = time.time()
    with monkeypatch.context() as m:
        m.setattr(time, "time", lambda: sekarang - 29 * 60)
        minta_reset(client, "siti@contoh.test")
    assert client.get(tautan_dari(kotak_surat[0])).status_code == 200


@pytest.mark.parametrize("ubah", [
    lambda t: t[:-3] + ("aaa" if not t.endswith("aaa") else "bbb"),   # tanda tangan diubah
    lambda t: "bukan-token",
    lambda t: t.replace(".", "", 1),
])
def test_skenario_29_token_diubah(client, kotak_surat, ubah):
    daftar(client)
    keluar_sesi(client)
    minta_reset(client, "siti@contoh.test")
    token = tautan_dari(kotak_surat[0]).rsplit("/", 1)[1]
    resp = client.get(f"/reset/{ubah(token)}")
    assert resp.status_code == 400
    assert "Tautan tidak valid atau sudah kedaluwarsa." in resp.get_data(as_text=True)


def test_token_dari_kunci_rahasia_lain_ditolak(client):
    from itsdangerous import URLSafeTimedSerializer
    daftar(client)
    keluar_sesi(client)
    palsu = URLSafeTimedSerializer("kunci-lain", salt="reset-sandi").dumps({"id": 1, "h": "x" * 12})
    assert client.get(f"/reset/{palsu}").status_code == 400


def test_halaman_masuk_memuat_tautan_lupa_sandi(client):
    assert 'href="/lupa-sandi"' in client.get("/masuk").get_data(as_text=True)


# ---------------------------------------------------------------------------
# Perlindungan CSRF
# ---------------------------------------------------------------------------

# (alamat, data) untuk setiap POST publik dan member.
POST_PUBLIK = [
    ("/tamu", {}),
    ("/daftar", DATA_DAFTAR),
    ("/masuk", {"identitas": "siti_01", "password": "rahasia123"}),
    ("/lupa-sandi", {"email": "siti@contoh.test"}),
]


def pasang_token(client, token="token-sah"):
    with client.session_transaction() as s:
        s["csrf_token"] = token


@pytest.mark.parametrize("alamat, data", POST_PUBLIK)
@pytest.mark.parametrize("token_kirim", [None, "", "token-salah", "token-sa"])
def test_skenario_36_post_publik_tanpa_atau_dengan_token_salah_ditolak(client, sql, alamat, data, token_kirim):
    pasang_token(client)
    kirim_data = dict(data)
    if token_kirim is not None:
        kirim_data["csrf_token"] = token_kirim
    resp = client.post(alamat, data=kirim_data, csrf=False)
    assert resp.status_code == 403
    assert "Permintaan tidak dapat diproses" in resp.get_data(as_text=True)
    assert jumlah(sql, "tamu") == 0
    assert jumlah(sql, "pengguna") == 0


def test_post_ditolak_bila_sesi_belum_punya_token(client, sql):
    resp = client.post("/tamu", data={"csrf_token": "apa-saja"}, csrf=False)
    assert resp.status_code == 403
    assert jumlah(sql, "tamu") == 0


def test_hasil_dan_keluar_tanpa_token_ditolak(client, jadi_member, sql):
    jadi_member()
    pasang_token(client)
    resp = client.post("/hasil", data={"kebutuhan": ["K08"], "tingkat_K08": "butuh"}, csrf=False)
    assert resp.status_code == 403
    assert jumlah(sql, "konsultasi") == 0
    assert client.post("/keluar", csrf=False).status_code == 403
    with client.session_transaction() as s:
        assert "pengguna_id" in s  # tetap login


def test_reset_sandi_tanpa_token_ditolak(client, kotak_surat, sql):
    daftar(client)
    keluar_sesi(client)
    minta_reset(client, "siti@contoh.test")
    tautan = tautan_dari(kotak_surat[0])
    hash_lama = sql("SELECT password_hash FROM pengguna")[0][0]
    resp = client.post(tautan, data={"password": "sandiBaru99", "konfirmasi": "sandiBaru99"},
                       csrf=False)
    assert resp.status_code == 403
    assert sql("SELECT password_hash FROM pengguna")[0][0] == hash_lama


def test_semua_form_post_memuat_token(client, jadi_tamu, kotak_surat):
    halaman = ["/", "/daftar", "/masuk", "/lupa-sandi"]
    for alamat in halaman:
        html = client.get(alamat).get_data(as_text=True)
        assert html.count('method="post"') == html.count('name="csrf_token"'), alamat
    jadi_tamu()
    html = client.get("/konsultasi").get_data(as_text=True)
    assert html.count('method="post"') == html.count('name="csrf_token"') == 1


def test_skenario_36_alur_normal_seperti_browser_dengan_token_dari_form(client, sql):
    """Alur lengkap memakai token yang diambil dari HTML, tanpa bantuan klien uji."""
    def kirim_form(alamat_form, alamat_post, data):
        html = client.get(alamat_form).get_data(as_text=True)
        return client.post(alamat_post, csrf=False,
                           data={**data, "csrf_token": token_dari_form(html)})

    assert kirim_form("/", "/tamu", {}).status_code == 302
    resp = kirim_form("/konsultasi", "/hasil", {"kebutuhan": ["K01", "K05"],
                                                "tingkat_K01": "sangat", "tingkat_K05": "butuh"})
    assert resp.status_code == 303
    assert kirim_form("/daftar", "/daftar", DATA_DAFTAR).status_code == 302
    assert kirim_form("/riwayat", "/keluar", {}).status_code == 302
    assert kirim_form("/masuk", "/masuk", {"identitas": "siti_01",
                                           "password": "rahasia123"}).status_code == 302
    assert jumlah(sql, "konsultasi") == 1 and jumlah(sql, "pengguna") == 1


def test_token_berganti_setelah_masuk(client):
    daftar(client)
    keluar_sesi(client)
    html = client.get("/masuk").get_data(as_text=True)
    token_lama = token_dari_form(html)
    client.post("/masuk", csrf=False, data={"identitas": "siti_01", "password": "rahasia123",
                                            "csrf_token": token_lama})
    token_baru = token_dari_form(client.get("/konsultasi").get_data(as_text=True))
    assert token_baru != token_lama


# ---------------------------------------------------------------------------
# ASK_SOTERIA_URL: alamat tetap untuk tautan reset
# ---------------------------------------------------------------------------

def token_dari_form(html):
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert m
    return m.group(1)


def minta_reset_dari_host(client, **opsi_host):
    """Membuka form lalu mengirimnya dari host yang sama (cookie sesi ikut host itu)."""
    form = client.get("/lupa-sandi", **opsi_host).get_data(as_text=True)
    client.post("/lupa-sandi", csrf=False, data={"email": "siti@contoh.test",
                                                 "csrf_token": token_dari_form(form)},
                **opsi_host)


def test_tanpa_url_dasar_memakai_alamat_permintaan(client, kotak_surat):
    daftar(client)
    keluar_sesi(client)
    minta_reset_dari_host(client, base_url="http://192.168.1.10:5000")
    assert kotak_surat[0]["isi"].count("http://192.168.1.10:5000/reset/") == 1


@pytest.mark.parametrize("url_dasar", ["https://soteria.contoh.id", "https://soteria.contoh.id/"])
def test_skenario_37_url_dasar_dipakai_dan_host_palsu_diabaikan(tmp_path, kotak_surat, monkeypatch, url_dasar):
    from app import create_app
    from conftest import KlienUji
    monkeypatch.setenv("ASK_SOTERIA_URL", url_dasar)
    app = create_app({"TESTING": True, "SECRET_KEY": "kunci-uji",
                      "DATABASE": str(tmp_path / "url.db")})
    app.test_client_class = KlienUji
    client = app.test_client()
    daftar(client)
    keluar_sesi(client)
    minta_reset_dari_host(client, base_url="http://situs-jahat.test")
    isi = kotak_surat[0]["isi"]
    assert "https://soteria.contoh.id/reset/" in isi
    assert "situs-jahat.test" not in isi
    assert "contoh.id//reset" not in isi


def test_url_dasar_tidak_sah_diabaikan(app, client, kotak_surat):
    app.config["URL_DASAR"] = "bukan-url"
    daftar(client)
    keluar_sesi(client)
    client.post("/lupa-sandi", data={"email": "siti@contoh.test"})
    assert "http://localhost/reset/" in kotak_surat[0]["isi"]


# ---------------------------------------------------------------------------
# Profil & Pengaturan member (bagian 9.1.4)
# ---------------------------------------------------------------------------

def test_profil_butuh_login(client):
    resp = client.get("/profil")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/masuk")


def test_profil_menampilkan_data_akun(client):
    daftar(client)
    teks = client.get("/profil").get_data(as_text=True)
    assert "Profil &amp; Pengaturan" in teks
    assert "siti_01" in teks
    assert "siti@contoh.test" in teks
    assert "6281234567890" in teks


def test_profil_ubah_data_berhasil(client, sql):
    daftar(client)
    resp = client.post("/profil", data={
        "email": "Siti.Baru@Contoh.test", "no_telp": "0812-1111-2222",
        "nama_tampilan": "Siti B"})
    assert resp.status_code == 302
    akun = sql("SELECT email, no_telp, nama_tampilan, username FROM pengguna")[0]
    assert akun["email"] == "siti.baru@contoh.test"   # disimpan huruf kecil
    assert akun["no_telp"] == "6281211112222"          # dinormalisasi (08… → 62…)
    assert akun["nama_tampilan"] == "Siti B"
    assert akun["username"] == "siti_01"              # username tidak berubah


def test_profil_email_duplikat_ditolak(client, sql):
    daftar(client)                                    # siti_01
    keluar_sesi(client)
    daftar(client, username="andi_02", email="andi@contoh.test")  # login sebagai andi
    resp = client.post("/profil", data={
        "email": "siti@contoh.test", "no_telp": "081234567890",
        "nama_tampilan": "Andi"})
    assert resp.status_code == 400
    assert "Email sudah terdaftar." in resp.get_data(as_text=True)
    # Email andi tidak berubah.
    assert sql("SELECT email FROM pengguna WHERE username = 'andi_02'")[0]["email"] == \
        "andi@contoh.test"


def test_profil_email_tidak_valid_ditolak(client, sql):
    daftar(client)
    resp = client.post("/profil", data={
        "email": "bukan-email", "no_telp": "081234567890", "nama_tampilan": ""})
    assert resp.status_code == 400
    assert "Format email tidak valid" in resp.get_data(as_text=True)
    assert sql("SELECT email FROM pengguna")[0]["email"] == "siti@contoh.test"


def test_ganti_sandi_berhasil(client):
    daftar(client)
    resp = client.post("/profil/sandi", data={
        "sandi_lama": "rahasia123", "password": "sandiBaru9", "konfirmasi": "sandiBaru9"})
    assert resp.status_code == 302
    keluar_sesi(client)
    assert masuk(client, "siti_01", "rahasia123").status_code == 401   # sandi lama gagal
    assert masuk(client, "siti_01", "sandiBaru9").status_code == 302    # sandi baru berhasil


def test_ganti_sandi_lama_salah_ditolak(client):
    daftar(client)
    resp = client.post("/profil/sandi", data={
        "sandi_lama": "salahBanget", "password": "sandiBaru9", "konfirmasi": "sandiBaru9"})
    assert resp.status_code == 302
    keluar_sesi(client)
    assert masuk(client, "siti_01", "rahasia123").status_code == 302    # sandi tetap lama


def test_ganti_sandi_baru_terlalu_pendek_ditolak(client):
    daftar(client)
    client.post("/profil/sandi", data={
        "sandi_lama": "rahasia123", "password": "pendek", "konfirmasi": "pendek"})
    keluar_sesi(client)
    assert masuk(client, "siti_01", "rahasia123").status_code == 302    # tidak berubah


def test_hapus_akun_sandi_salah_ditolak(client, sql):
    daftar(client)
    resp = client.post("/profil/hapus", data={"password": "salah"})
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/profil")
    assert jumlah(sql, "pengguna") == 1


def test_hapus_akun_berhasil_menghapus_riwayat(client, sql):
    daftar(client)
    kirim(client, {"K08": "butuh"})                   # satu konsultasi tersimpan
    assert jumlah(sql, "konsultasi") == 1
    resp = client.post("/profil/hapus", data={"password": "rahasia123"})
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/")
    # Akun dan seluruh konsultasinya terhapus (ON DELETE CASCADE).
    assert jumlah(sql, "pengguna") == 0
    assert jumlah(sql, "konsultasi") == 0
    assert jumlah(sql, "detail_konsultasi") == 0
    assert jumlah(sql, "hasil_konsultasi") == 0
    with client.session_transaction() as s:
        assert "pengguna_id" not in s
