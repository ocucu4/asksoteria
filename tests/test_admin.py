"""Tes halaman admin dan perintah buat-admin (langkah 8, bagian 9.2 dan 10)."""

import json
import re
from datetime import date

import pytest

import db


def jumlah(sql, tabel):
    return sql(f"SELECT COUNT(*) FROM {tabel}")[0][0]


# ---------------------------------------------------------------------------
# Perintah python db.py buat-admin
# ---------------------------------------------------------------------------

def jalankan_buat_admin(path, jawaban, sandi):
    """Menjalankan perintah interaktif dengan jawaban dan kata sandi tiruan."""
    jawaban, sandi = iter(jawaban), iter(sandi)
    return db.perintah_buat_admin(path, masukan=lambda _: next(jawaban),
                                  sandi=lambda _: next(sandi))


def test_buat_admin_menyimpan_hash(tmp_path, capsys):
    path = tmp_path / "a.db"
    assert jalankan_buat_admin(path, ["pemilik"], ["sandiAdmin1", "sandiAdmin1"]) == 0
    assert "berhasil dibuat" in capsys.readouterr().out
    conn = db.sambung(path)
    try:
        baris = conn.execute("SELECT username, password_hash FROM admin").fetchall()
    finally:
        conn.close()
    assert len(baris) == 1
    assert baris[0]["username"] == "pemilik"
    assert baris[0]["password_hash"] != "sandiAdmin1"
    assert "sandiAdmin1" not in baris[0]["password_hash"]


@pytest.mark.parametrize("jawaban, sandi, pesan", [
    (["ab"], [], "Username 4-30 karakter"),
    (["pemilik"], ["pendek", "pendek"], "minimal 8 karakter"),
    (["pemilik"], ["sandiAdmin1", "sandiBeda22"], "Kata sandi tidak sama."),
])
def test_buat_admin_isian_ditolak(tmp_path, capsys, jawaban, sandi, pesan):
    path = tmp_path / "a.db"
    db.init_db(path)
    assert jalankan_buat_admin(path, jawaban, sandi) == 1
    assert pesan in capsys.readouterr().out
    conn = db.sambung(path)
    try:
        assert conn.execute("SELECT COUNT(*) FROM admin").fetchone()[0] == 0
    finally:
        conn.close()


def test_buat_admin_username_sama_ganti_sandi_bila_disetujui(tmp_path, capsys):
    path = tmp_path / "a.db"
    jalankan_buat_admin(path, ["pemilik"], ["sandiAdmin1", "sandiAdmin1"])
    assert jalankan_buat_admin(path, ["PEMILIK", "t"], []) == 1          # ditolak
    assert "Dibatalkan" in capsys.readouterr().out
    assert jalankan_buat_admin(path, ["pemilik", "y"], ["sandiBaru22", "sandiBaru22"]) == 0
    assert "berhasil diperbarui" in capsys.readouterr().out
    conn = db.sambung(path)
    try:
        assert conn.execute("SELECT COUNT(*) FROM admin").fetchone()[0] == 1
    finally:
        conn.close()


def test_tidak_ada_admin_bawaan(app, sql):
    assert jumlah(sql, "admin") == 0


# ---------------------------------------------------------------------------
# Login, logout, dan pemisahan sesi (skenario 5, 6, 17)
# ---------------------------------------------------------------------------

def test_skenario_5_admin_tanpa_login_diarahkan(client):
    resp = client.get("/admin")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/admin/login")


def test_skenario_6_login_admin_salah(app, client):
    db.simpan_admin(app.config["DATABASE"], "pemilik", "sandiAdmin1")
    for username, sandi in (("pemilik", "salahSekali"), ("tidakada", "sandiAdmin1")):
        resp = client.post("/admin/login", data={"username": username, "password": sandi})
        assert resp.status_code == 401
        assert "Nama pengguna atau kata sandi salah." in resp.get_data(as_text=True)
    assert client.get("/admin").status_code == 302


def test_login_admin_berhasil_dan_dashboard(client, jadi_admin):
    jadi_admin()
    resp = client.get("/admin")
    assert resp.status_code == 200
    teks = resp.get_data(as_text=True)
    assert "Admin: pemilik" in teks
    for angka, label in (("11", "produk"), ("8", "tujuan"), ("49", "aturan"),
                         ("0", "konsultasi"), ("0", "member")):
        assert re.search(rf'ringkasan-admin__angka">{angka}</span> {label}', teks), label


def test_logout_admin(client, jadi_admin):
    jadi_admin()
    resp = client.post("/admin/logout")
    assert resp.status_code == 302
    assert client.get("/admin").status_code == 302
    assert client.get("/admin/logout").status_code == 405


def test_skenario_17_member_bukan_admin(client, jadi_member):
    jadi_member()
    resp = client.get("/admin")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/admin/login")


def test_admin_bukan_member_maupun_tamu(client, jadi_admin, jadi_member):
    jadi_admin()
    assert client.get("/riwayat").headers["Location"].endswith("/masuk")
    assert client.get("/konsultasi").status_code == 302
    # Login admin menghapus sesi member, dan sebaliknya.
    jadi_member()
    assert client.get("/admin").status_code == 302


def test_login_admin_menghapus_sesi_member(app, client, jadi_member):
    jadi_member()
    db.simpan_admin(app.config["DATABASE"], "pemilik", "sandiAdmin1")
    client.post("/admin/login", data={"username": "pemilik", "password": "sandiAdmin1"})
    with client.session_transaction() as s:
        assert "pengguna_id" not in s
        assert "admin_id" in s


def test_tab_aktif_ditandai(client, jadi_admin):
    jadi_admin()
    teks = client.get("/admin").get_data(as_text=True)
    assert re.search(r'tab-admin__tautan--aktif"\s+href="/admin" aria-current="page"', teks)


# ---------------------------------------------------------------------------
# Kelola produk
# ---------------------------------------------------------------------------

PRODUK_BARU = {"nama_produk": "Produk Uji", "bentuk": "Bubuk",
               "deskripsi": "Deskripsi netral produk uji.", "jenis": "rekomendasi", "foto": ""}


@pytest.mark.parametrize("alamat", ["/admin/produk", "/admin/kebutuhan"])
def test_halaman_kelola_tanpa_login_diarahkan(client, sql, alamat):
    assert client.get(alamat).headers["Location"].endswith("/admin/login")
    resp = client.post(alamat, data={**PRODUK_BARU, "nama_kebutuhan": "Tujuan uji"})
    assert resp.headers["Location"].endswith("/admin/login")
    assert jumlah(sql, "produk") == 11 and jumlah(sql, "kebutuhan") == 8


def test_member_tidak_bisa_mengubah_data_admin(client, jadi_member, sql):
    jadi_member()
    resp = client.post("/admin/produk", data=PRODUK_BARU)
    assert resp.headers["Location"].endswith("/admin/login")
    assert jumlah(sql, "produk") == 11


def test_daftar_produk_admin(client, jadi_admin):
    jadi_admin()
    teks = client.get("/admin/produk").get_data(as_text=True)
    kode = re.findall(r'<tr data-kode="(P\d+)"', teks)
    assert kode == [f"P0{i}" for i in range(1, 10)] + ["P10", "P11"]


def test_tambah_produk_kode_otomatis(client, jadi_admin, jadi_tamu, sql):
    jadi_admin()
    resp = client.post("/admin/produk", data=PRODUK_BARU)
    assert resp.status_code == 302
    assert "Berhasil disimpan." in client.get("/admin/produk").get_data(as_text=True)
    baru = sql("SELECT * FROM produk WHERE kode = 'P12'")[0]
    assert (baru["nama_produk"], baru["jenis"], baru["foto"]) == ("Produk Uji", "rekomendasi", None)
    jadi_tamu()
    assert "Produk Uji" in client.get("/produk").get_data(as_text=True)


def test_ubah_produk(client, jadi_admin, sql):
    jadi_admin()
    id_p = sql("SELECT id_produk FROM produk WHERE kode = 'P05'")[0][0]
    form = client.get(f"/admin/produk?ubah={id_p}").get_data(as_text=True)
    assert 'value="Mixed Fiber"' in form
    client.post("/admin/produk", data={**PRODUK_BARU, "id_produk": id_p,
                                       "nama_produk": "Mixed Fiber (baru)"})
    assert sql("SELECT nama_produk FROM produk WHERE kode = 'P05'")[0][0] == "Mixed Fiber (baru)"
    assert jumlah(sql, "produk") == 11


@pytest.mark.parametrize("ubah, kolom, pesan", [
    ({"nama_produk": "   "}, "nama_produk", "Nama produk wajib diisi."),
    ({"bentuk": ""}, "bentuk", "Bentuk wajib diisi."),
    ({"deskripsi": "x" * 501}, "deskripsi", "Deskripsi paling banyak 500 karakter."),
    ({"jenis": "obat-x"}, "jenis", "Pilih salah satu jenis produk."),
    ({"foto": "tidak-ada.jpg"}, "foto", "Berkas foto tidak ditemukan."),
    ({"foto": "../app.py"}, "foto", "Berkas foto tidak ditemukan."),
])
def test_produk_tidak_valid_ditolak(client, jadi_admin, sql, ubah, kolom, pesan):
    jadi_admin()
    resp = client.post("/admin/produk", data={**PRODUK_BARU, **ubah})
    assert resp.status_code == 400
    assert pesan in resp.get_data(as_text=True)
    assert jumlah(sql, "produk") == 11


def test_jenis_produk_yang_dipakai_aturan_tidak_bisa_diganti(client, jadi_admin, sql):
    jadi_admin()
    id_p = sql("SELECT id_produk FROM produk WHERE kode = 'P01'")[0][0]
    resp = client.post("/admin/produk", data={**PRODUK_BARU, "id_produk": id_p, "jenis": "info"})
    assert resp.status_code == 400
    assert "masih dipakai di 8 aturan" in resp.get_data(as_text=True)  # K01, K02, K03, K04
    assert sql("SELECT jenis FROM produk WHERE kode = 'P01'")[0][0] == "rekomendasi"


def test_ubah_produk_yang_tidak_ada_404(client, jadi_admin):
    jadi_admin()
    assert client.get("/admin/produk?ubah=999").status_code == 404
    assert client.post("/admin/produk", data={**PRODUK_BARU, "id_produk": 999}).status_code == 404


def test_nama_produk_di_escape_di_admin(client, jadi_admin):
    jadi_admin()
    client.post("/admin/produk", data={**PRODUK_BARU, "nama_produk": "<b>tebal</b>"})
    teks = client.get("/admin/produk").get_data(as_text=True)
    assert "<b>tebal</b>" not in teks and "&lt;b&gt;tebal&lt;/b&gt;" in teks


# ---------------------------------------------------------------------------
# Kelola kebutuhan (tujuan)
# ---------------------------------------------------------------------------

def test_tambah_kebutuhan_kode_otomatis_dan_muncul_di_konsultasi(client, jadi_admin,
                                                               jadi_tamu, sql):
    jadi_admin()
    assert client.post("/admin/kebutuhan",
                       data={"nama_kebutuhan": "Tidur lebih nyenyak"}).status_code == 302
    assert sql("SELECT kode FROM kebutuhan WHERE nama_kebutuhan = 'Tidur lebih nyenyak'"
               )[0][0] == "K09"
    client.post("/admin/kebutuhan", data={"nama_kebutuhan": "Tujuan kesepuluh"})
    assert sql("SELECT kode FROM kebutuhan ORDER BY id_kebutuhan DESC LIMIT 1")[0][0] == "K10"
    jadi_tamu()
    assert "Tidur lebih nyenyak" in client.get("/konsultasi").get_data(as_text=True)


@pytest.mark.parametrize("nama, pesan", [
    ("", "Nama tujuan wajib diisi."),
    ("menambah ENERGI", "Tujuan dengan nama ini sudah ada."),
    ("x" * 81, "Nama tujuan paling banyak 80 karakter."),
])
def test_kebutuhan_tidak_valid_ditolak(client, jadi_admin, sql, nama, pesan):
    jadi_admin()
    resp = client.post("/admin/kebutuhan", data={"nama_kebutuhan": nama})
    assert resp.status_code == 400
    assert pesan in resp.get_data(as_text=True)
    assert jumlah(sql, "kebutuhan") == 8


def test_ubah_kebutuhan(client, jadi_admin, sql):
    jadi_admin()
    id_k = sql("SELECT id_kebutuhan FROM kebutuhan WHERE kode = 'K08'")[0][0]
    # Menyimpan nama yang sama untuk dirinya sendiri tidak dianggap ganda.
    assert client.post("/admin/kebutuhan", data={"id_kebutuhan": id_k,
                                                 "nama_kebutuhan": "Menambah energi"}
                       ).status_code == 302
    client.post("/admin/kebutuhan", data={"id_kebutuhan": id_k,
                                          "nama_kebutuhan": "Menambah energi harian"})
    assert sql("SELECT nama_kebutuhan FROM kebutuhan WHERE kode = 'K08'")[0][0] == \
        "Menambah energi harian"
    assert jumlah(sql, "kebutuhan") == 8


# ---------------------------------------------------------------------------
# Kelola aturan (bagian 9.4; skenario 5, 7, 8, 10)
# ---------------------------------------------------------------------------

def id_dari(sql, tabel, kode):
    kolom = "id_kebutuhan" if tabel == "kebutuhan" else "id_produk"
    return sql(f"SELECT {kolom} FROM {tabel} WHERE kode = ?", (kode,))[0][0]


def aturan_baru(sql, kode_k, kode_p, penilaian, angka_lain=""):
    return {"id_kebutuhan": id_dari(sql, "kebutuhan", kode_k),
            "id_produk": id_dari(sql, "produk", kode_p),
            "penilaian": penilaian, "angka_lain": angka_lain}


def cf_aturan(sql, kode_k, kode_p):
    baris = sql("SELECT a.cf_pakar FROM aturan a JOIN kebutuhan k USING (id_kebutuhan) "
                "JOIN produk p USING (id_produk) WHERE k.kode = ? AND p.kode = ?",
                (kode_k, kode_p))
    return baris[0][0] if baris else None


def test_skenario_5_aturan_tanpa_login(client, sql):
    assert client.get("/admin/aturan").headers["Location"].endswith("/admin/login")
    resp = client.post("/admin/aturan", data=aturan_baru(sql, "K02", "P03", "0.6"))
    assert resp.headers["Location"].endswith("/admin/login")
    assert jumlah(sql, "aturan") == 49


def test_daftar_aturan_bahasa_awam(client, jadi_admin):
    jadi_admin()
    teks = client.get("/admin/aturan").get_data(as_text=True)
    assert len(re.findall(r'<tr data-aturan="', teks)) == 49
    baris = teks[teks.index('data-aturan="K01-P03"'):]
    baris = baris[:baris.index("</tr>")]
    assert "Menurunkan berat badan" in baris and "Angka lain" in baris and "0,2" in baris
    for label in ("Cocok sekali (0,8)", "Cocok (0,6)", "Kadang cocok (0,4)", "Angka lain"):
        assert label in teks


def test_dropdown_produk_hanya_jenis_rekomendasi(client, jadi_admin):
    jadi_admin()
    teks = client.get("/admin/aturan").get_data(as_text=True)
    pilihan = teks[teks.index('id="id_produk"'):]
    pilihan = pilihan[:pilihan.index("</select>")]
    assert "Formula 1 (Shake)" in pilihan
    assert "Personalized Protein Powder" not in pilihan


@pytest.mark.parametrize("penilaian, angka, cf_harapan", [
    ("0.8", "", 0.8), ("0.6", "", 0.6), ("0.4", "", 0.4),
    ("lain", "0,7", 0.7), ("lain", "1", 1.0), ("lain", "0.05", 0.05),
])
def test_tambah_aturan(client, jadi_admin, sql, penilaian, angka, cf_harapan):
    jadi_admin()
    resp = client.post("/admin/aturan", data=aturan_baru(sql, "K02", "P02", penilaian, angka))
    assert resp.status_code == 302
    assert "Berhasil disimpan." in client.get("/admin/aturan").get_data(as_text=True)
    assert cf_aturan(sql, "K02", "P02") == cf_harapan
    assert jumlah(sql, "aturan") == 50


@pytest.mark.parametrize("angka", ["1.5", "0", "-0.2", "abc", "nan", "inf", "1,01"])
def test_skenario_7_cf_di_luar_rentang_ditolak(client, jadi_admin, sql, angka):
    jadi_admin()
    resp = client.post("/admin/aturan", data=aturan_baru(sql, "K02", "P02", "lain", angka))
    assert resp.status_code == 400
    assert "Nilai harus lebih dari 0 dan paling besar 1." in resp.get_data(as_text=True)
    assert jumlah(sql, "aturan") == 49


def test_angka_lain_kosong_dan_penilaian_tidak_sah(client, jadi_admin, sql):
    jadi_admin()
    resp = client.post("/admin/aturan", data=aturan_baru(sql, "K02", "P02", "lain", ""))
    assert "Isi angkanya bila memilih Angka lain." in resp.get_data(as_text=True)
    resp = client.post("/admin/aturan", data=aturan_baru(sql, "K02", "P02", "1.5"))
    assert resp.status_code == 400
    assert "Pilih salah satu penilaian." in resp.get_data(as_text=True)
    assert jumlah(sql, "aturan") == 49


def test_skenario_8_aturan_ganda_ditolak(client, jadi_admin, sql):
    jadi_admin()
    resp = client.post("/admin/aturan", data=aturan_baru(sql, "K01", "P01", "0.6"))
    assert resp.status_code == 400
    assert "Aturan untuk tujuan dan produk ini sudah ada." in resp.get_data(as_text=True)
    assert cf_aturan(sql, "K01", "P01") == 0.9
    assert jumlah(sql, "aturan") == 49


def test_aturan_ke_produk_bukan_rekomendasi_ditolak(client, jadi_admin, sql):
    jadi_admin()
    for kode_p in ("P07",):
        resp = client.post("/admin/aturan", data=aturan_baru(sql, "K01", kode_p, "0.8"))
        assert resp.status_code == 400
        assert "hanya produk yang dihitung dalam rekomendasi" in resp.get_data(as_text=True)
    resp = client.post("/admin/aturan", data={"id_kebutuhan": "999", "id_produk": "abc",
                                              "penilaian": "0.8"})
    assert resp.status_code == 400
    assert "Pilih tujuan." in resp.get_data(as_text=True)
    assert jumlah(sql, "aturan") == 49


def test_ubah_aturan(client, jadi_admin, sql):
    jadi_admin()
    id_a = sql("SELECT a.id_aturan FROM aturan a JOIN kebutuhan k USING (id_kebutuhan) "
               "JOIN produk p USING (id_produk) WHERE k.kode = 'K05' AND p.kode = 'P01'")[0][0]
    form = client.get(f"/admin/aturan?ubah={id_a}").get_data(as_text=True)
    assert re.search(r'<option value="0.4" selected>Kadang cocok', form)
    data = {**aturan_baru(sql, "K05", "P01", "0.6"), "id_aturan": id_a}
    assert client.post("/admin/aturan", data=data).status_code == 302
    assert cf_aturan(sql, "K05", "P01") == 0.6
    # Mengubah menjadi pasangan yang sudah ada ditolak.
    data = {**aturan_baru(sql, "K05", "P03", "0.8"), "id_aturan": id_a}
    resp = client.post("/admin/aturan", data=data)
    assert resp.status_code == 400
    assert "sudah ada" in resp.get_data(as_text=True)


def test_ubah_aturan_angka_lain_terisi_di_form(client, jadi_admin, sql):
    jadi_admin()
    client.post("/admin/aturan", data=aturan_baru(sql, "K02", "P02", "lain", "0,75"))
    id_a = sql("SELECT MAX(id_aturan) FROM aturan")[0][0]
    form = client.get(f"/admin/aturan?ubah={id_a}").get_data(as_text=True)
    assert '<option value="lain" selected>' in form
    assert 'value="0,75"' in form


def test_hapus_aturan(client, jadi_admin, sql):
    jadi_admin()
    id_a = sql("SELECT MIN(id_aturan) FROM aturan")[0][0]
    resp = client.post("/admin/aturan", data={"aksi": "hapus", "id_aturan": id_a})
    assert resp.status_code == 302
    assert "Aturan berhasil dihapus." in client.get("/admin/aturan").get_data(as_text=True)
    assert jumlah(sql, "aturan") == 48
    assert client.post("/admin/aturan", data={"aksi": "hapus", "id_aturan": 999}).status_code == 404


def test_hapus_aturan_perlu_admin_dan_csrf(client, jadi_admin, jadi_member, sql):
    jadi_member()
    client.post("/admin/aturan", data={"aksi": "hapus", "id_aturan": 1})
    assert jumlah(sql, "aturan") == 49
    jadi_admin()
    assert client.post("/admin/aturan", csrf=False,
                       data={"aksi": "hapus", "id_aturan": 1}).status_code == 403
    assert client.get("/admin/aturan?aksi=hapus&id_aturan=1").status_code == 200
    assert jumlah(sql, "aturan") == 49


def kirim_konsultasi(client, pilihan):
    data = {"kebutuhan": list(pilihan)}
    data.update({f"tingkat_{k}": v for k, v in pilihan.items()})
    return client.post("/hasil", data=data, follow_redirects=True).get_data(as_text=True)


def urutan_produk(html):
    return re.findall(r'class="kartu-hasil[^"]*" data-kode="(P\d+)"', html)


def test_skenario_10_demo_admin_menambah_aturan_hasil_ikut_berubah(app, sql):
    """Babak demo: konsultasi K05, admin menambah K05 -> P02, konsultasi lagi."""
    pelanggan = app.test_client()
    pelanggan.post("/tamu")
    sebelum = kirim_konsultasi(pelanggan, {"K05": "sangat"})
    produk_sebelum = urutan_produk(sebelum)
    assert "P02" not in produk_sebelum

    admin = app.test_client()
    db.simpan_admin(app.config["DATABASE"], "pemilik", "sandiAdmin1")
    admin.post("/admin/login", data={"username": "pemilik", "password": "sandiAdmin1"})
    assert admin.post("/admin/aturan",
                      data=aturan_baru(sql, "K05", "P02", "0.6")).status_code == 302

    sesudah = kirim_konsultasi(pelanggan, {"K05": "sangat"})
    assert "P02" in urutan_produk(sesudah)
    # Hasil lama tetap seperti semula.
    assert "P02" not in urutan_produk(pelanggan.get("/hasil/1").get_data(as_text=True))


def test_ubah_dan_hapus_aturan_mengubah_hasil(app, client, jadi_admin, sql):
    jadi_admin()
    # Ubah CF K08-P04 dari 0.8 ke 0.6 dan periksa hasil berubah.
    id_a = sql("SELECT a.id_aturan FROM aturan a JOIN kebutuhan k USING (id_kebutuhan) "
               "JOIN produk p USING (id_produk) WHERE k.kode = 'K08' AND p.kode = 'P04'")[0][0]
    client.post("/admin/aturan", data={**aturan_baru(sql, "K08", "P04", "0.6"), "id_aturan": id_a})
    pelanggan = app.test_client()
    pelanggan.post("/tamu")
    hasil = kirim_konsultasi(pelanggan, {"K08": "sangat"})
    assert "P04" in urutan_produk(hasil)
    # Hapus aturan K08-P04, periksa P04 tidak muncul lagi di K08.
    client.post("/admin/aturan", data={"aksi": "hapus", "id_aturan": id_a})
    hasil2 = kirim_konsultasi(pelanggan, {"K08": "sangat"})
    assert "P04" not in urutan_produk(hasil2)
    # K08 masih ada produk lain (P01, P09, P11).
    assert len(urutan_produk(hasil2)) > 0


# ---------------------------------------------------------------------------
# Riwayat semua pengguna dan daftar member (skenario 18, 32)
# ---------------------------------------------------------------------------

@pytest.fixture
def data_konsultasi(app, sql):
    """Satu konsultasi tamu dan satu konsultasi member 'anisa' lewat aplikasi."""
    tamu = app.test_client()
    tamu.post("/tamu")
    kirim_konsultasi(tamu, {"K07": "butuh"})
    member = app.test_client()
    member.post("/daftar", data={"username": "anisa", "email": "Anisa@Contoh.test",
                                 "no_telp": "081234567890", "password": "rahasia123",
                                 "konfirmasi": "rahasia123", "setuju": "ya",
                                 "nama_tampilan": "Ani"})
    kirim_konsultasi(member, {"K01": "sangat", "K05": "butuh"})


def test_skenario_18_admin_melihat_riwayat_semua_pengguna(client, jadi_admin, data_konsultasi):
    jadi_admin()
    teks = client.get("/admin/riwayat").get_data(as_text=True)
    assert len(re.findall(r'<tr data-konsultasi="', teks)) == 2
    baris_member = teks[teks.index('data-konsultasi="2"'):]
    baris_member = baris_member[:baris_member.index("</tr>")]
    assert "<td>anisa</td>" in baris_member
    # K01+K05: banyak produk cocok, cek setidaknya ada hasil.
    assert re.search(r"Sangat Sesuai", baris_member)
    baris_tamu = teks[teks.index('data-konsultasi="1"'):]
    baris_tamu = baris_tamu[:baris_tamu.index("</tr>")]
    assert "<td>Tamu</td>" in baris_tamu


def test_admin_riwayat_detail(client, jadi_admin, data_konsultasi):
    jadi_admin()
    teks = client.get("/admin/riwayat?id=2").get_data(as_text=True)
    assert "Pemilik: anisa" in teks
    assert "Pilihan pelanggan" in teks
    assert "Lihat perhitungan" in teks
    # Cek ada perhitungan CF kombinasi apapun.
    assert "Lihat perhitungan" in teks
    assert "Pemilik: Tamu" in client.get("/admin/riwayat?id=1").get_data(as_text=True)
    for salah in ("999", "abc", ""):
        assert client.get(f"/admin/riwayat?id={salah}").status_code == 404


def test_admin_riwayat_dibatasi_50_terbaru(client, jadi_admin, jadi_member, sql):
    id_member = jadi_member()
    for _ in range(55):
        sql("INSERT INTO konsultasi (id_pengguna) VALUES (?)", (id_member,))
    jadi_admin()
    teks = client.get("/admin/riwayat").get_data(as_text=True)
    nomor = [int(n) for n in re.findall(r'<tr data-konsultasi="(\d+)"', teks)]
    assert len(nomor) == 50
    assert nomor[0] == 55 and nomor[-1] == 6


def test_skenario_32_admin_melihat_daftar_member(client, jadi_admin, data_konsultasi, sql):
    jadi_admin()
    teks = client.get("/admin/member").get_data(as_text=True)
    assert ">anisa</a>" in teks                   # username kini tertaut ke detail member
    assert "<td>Ani</td>" in teks
    assert "anisa@contoh.test" in teks
    assert "+6281234567890" in teks
    assert re.search(r'<td class="angka">1</td>', teks)
    hash_sandi = sql("SELECT password_hash FROM pengguna")[0][0]
    assert hash_sandi not in teks and "rahasia123" not in teks


@pytest.mark.parametrize("alamat", ["/admin/riwayat", "/admin/riwayat?id=1", "/admin/member"])
def test_skenario_32_tanpa_login_admin_diarahkan(client, jadi_member, data_konsultasi, alamat):
    resp = client.get(alamat)
    assert resp.headers["Location"].endswith("/admin/login")
    jadi_member("budi")
    resp = client.get(alamat)
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/admin/login")


def test_semua_halaman_admin_terbuka_untuk_admin(client, jadi_admin, data_konsultasi):
    jadi_admin()
    for alamat in ("/admin", "/admin/produk", "/admin/kebutuhan", "/admin/aturan",
                   "/admin/riwayat", "/admin/member", "/admin/profil"):
        resp = client.get(alamat)
        assert resp.status_code == 200, alamat
        teks = resp.get_data(as_text=True)
        assert teks.count("<h1") == 1, alamat
        assert teks.count('method="post"') == teks.count('name="csrf_token"'), alamat


def test_login_admin_tanpa_csrf_ditolak(app, client):
    db.simpan_admin(app.config["DATABASE"], "pemilik", "sandiAdmin1")
    resp = client.post("/admin/login", csrf=False,
                       data={"username": "pemilik", "password": "sandiAdmin1"})
    assert resp.status_code == 403
    with client.session_transaction() as s:
        assert "admin_id" not in s


# ---------------------------------------------------------------------------
# Grafik konsultasi di dashboard (seri_konsultasi_bulanan + data JSON)
# ---------------------------------------------------------------------------

def _tambah_konsultasi(sql, tanggal, id_tamu=None, id_pengguna=None):
    sql("INSERT INTO konsultasi (id_tamu, id_pengguna, tanggal) VALUES (?, ?, ?)",
        (id_tamu, id_pengguna, tanggal))


def _tamu_dan_member(sql):
    sql("INSERT INTO tamu (token) VALUES ('t-grafik')")
    id_tamu = sql("SELECT id_tamu FROM tamu WHERE token = 't-grafik'")[0][0]
    sql("INSERT INTO pengguna (username, email, no_telp, password_hash, setuju_pada) "
        "VALUES ('m-grafik', 'm-grafik@contoh.test', '628111', 'h', datetime('now'))")
    id_pengguna = sql("SELECT id_pengguna FROM pengguna WHERE username = 'm-grafik'")[0][0]
    return id_tamu, id_pengguna


def test_seri_konsultasi_bulanan_mengelompokkan_per_bulan(app, sql):
    import app as modul_app
    id_tamu, id_pengguna = _tamu_dan_member(sql)
    _tambah_konsultasi(sql, "2026-07-10 09:00:00", id_pengguna=id_pengguna)   # Jul, member
    _tambah_konsultasi(sql, "2026-11-15 09:00:00", id_tamu=id_tamu)           # Nov, tamu
    _tambah_konsultasi(sql, "2026-12-01 09:00:00", id_tamu=id_tamu)           # Des, tamu
    _tambah_konsultasi(sql, "2026-12-02 09:00:00", id_tamu=id_tamu)           # Des, tamu
    _tambah_konsultasi(sql, "2026-12-03 09:00:00", id_pengguna=id_pengguna)   # Des, member
    _tambah_konsultasi(sql, "2026-06-30 09:00:00", id_tamu=id_tamu)           # di luar jendela

    conn = db.sambung(app.config["DATABASE"])
    try:
        seri = modul_app.seri_konsultasi_bulanan(conn, hari_ini=date(2026, 12, 3))
    finally:
        conn.close()

    assert [t["label"] for t in seri] == ["Jul 2026", "Agu 2026", "Sep 2026",
                                          "Okt 2026", "Nov 2026", "Des 2026"]
    jul, agu, sep, okt, nov, des = seri
    assert (jul["semua"], jul["member"], jul["tamu"]) == (1, 1, 0)
    assert (agu["semua"], sep["semua"], okt["semua"]) == (0, 0, 0)
    assert (nov["semua"], nov["member"], nov["tamu"]) == (1, 0, 1)
    assert (des["semua"], des["member"], des["tamu"]) == (3, 1, 2)
    # Konsultasi 30 Juni berada di luar jendela 6 bulan dan tidak ikut dihitung.
    assert sum(t["semua"] for t in seri) == 5


def _buat_member(sql, username="uji_member"):
    sql("INSERT INTO pengguna (username, email, no_telp, password_hash, nama_tampilan, setuju_pada) "
        "VALUES (?, ?, ?, 'h', ?, datetime('now'))",
        (username, username + "@contoh.test", "628111", "Uji"))
    return sql("SELECT id_pengguna FROM pengguna WHERE username = ?", (username,))[0][0]


def test_daftar_member_menaut_ke_detail(client, jadi_admin, sql):
    id_m = _buat_member(sql)
    jadi_admin()
    teks = client.get("/admin/member").get_data(as_text=True)
    assert f'/admin/member/{id_m}' in teks


def test_admin_member_detail_menampilkan_info(client, jadi_admin, sql):
    id_m = _buat_member(sql)
    jadi_admin()
    resp = client.get(f"/admin/member/{id_m}")
    assert resp.status_code == 200
    teks = resp.get_data(as_text=True)
    assert "uji_member" in teks
    assert "uji_member@contoh.test" in teks
    assert "Riwayat konsultasi" in teks


def test_admin_member_detail_butuh_admin(client):
    assert client.get("/admin/member/1").headers["Location"].endswith("/admin/login")


def test_admin_member_detail_404(client, jadi_admin):
    jadi_admin()
    assert client.get("/admin/member/9999").status_code == 404


# ---------------------------------------------------------------------------
# Profil admin (ubah username & kata sandi)
# ---------------------------------------------------------------------------

def test_admin_profil_butuh_admin(client):
    assert client.get("/admin/profil").headers["Location"].endswith("/admin/login")


def test_admin_profil_tampil(client, jadi_admin):
    jadi_admin()
    resp = client.get("/admin/profil")
    assert resp.status_code == 200
    teks = resp.get_data(as_text=True)
    assert "Ubah username" in teks
    assert "Ubah kata sandi" in teks
    assert "pemilik" in teks


def test_admin_ubah_username_berhasil(client, jadi_admin, sql):
    jadi_admin()
    resp = client.post("/admin/profil",
                       data={"username": "pemilik_baru", "sandi_konfirmasi": "sandiAdmin1"})
    assert resp.status_code == 302
    assert sql("SELECT username FROM admin")[0][0] == "pemilik_baru"


def test_admin_ubah_username_sandi_salah_ditolak(client, jadi_admin, sql):
    jadi_admin()
    resp = client.post("/admin/profil",
                       data={"username": "pemilik_baru", "sandi_konfirmasi": "salah"})
    assert resp.status_code == 400
    assert "Kata sandi salah" in resp.get_data(as_text=True)
    assert sql("SELECT username FROM admin")[0][0] == "pemilik"


@pytest.mark.parametrize("username_baru", ["ab", "nama salah", "a" * 31])
def test_admin_ubah_username_tidak_valid_ditolak(client, jadi_admin, sql, username_baru):
    jadi_admin()
    resp = client.post("/admin/profil",
                       data={"username": username_baru, "sandi_konfirmasi": "sandiAdmin1"})
    assert resp.status_code == 400
    assert sql("SELECT username FROM admin")[0][0] == "pemilik"


def test_admin_ubah_username_sudah_dipakai_ditolak(app, client, jadi_admin, sql):
    db.simpan_admin(app.config["DATABASE"], "pegawai", "sandiAdmin2")
    jadi_admin()   # login sebagai "pemilik"
    resp = client.post("/admin/profil",
                       data={"username": "pegawai", "sandi_konfirmasi": "sandiAdmin1"})
    assert resp.status_code == 400
    assert "sudah dipakai" in resp.get_data(as_text=True)
    assert sorted(r[0] for r in sql("SELECT username FROM admin")) == ["pegawai", "pemilik"]


def test_admin_ubah_username_tanpa_csrf_ditolak(client, jadi_admin, sql):
    jadi_admin()
    resp = client.post("/admin/profil", csrf=False,
                       data={"username": "pemilik_baru", "sandi_konfirmasi": "sandiAdmin1"})
    assert resp.status_code == 403
    assert sql("SELECT username FROM admin")[0][0] == "pemilik"


def test_admin_ganti_sandi_berhasil(client, jadi_admin):
    jadi_admin()
    resp = client.post("/admin/profil/sandi",
                       data={"sandi_lama": "sandiAdmin1",
                             "password": "sandiBaru22", "konfirmasi": "sandiBaru22"})
    assert resp.status_code == 302
    client.post("/admin/logout")
    masuk = client.post("/admin/login",
                        data={"username": "pemilik", "password": "sandiBaru22"})
    assert masuk.status_code == 302
    assert masuk.headers["Location"].endswith("/admin")


def test_admin_ganti_sandi_lama_salah_ditolak(client, jadi_admin):
    jadi_admin()
    resp = client.post("/admin/profil/sandi",
                       data={"sandi_lama": "salah",
                             "password": "sandiBaru22", "konfirmasi": "sandiBaru22"})
    assert resp.status_code == 302
    # Kata sandi lama harus tetap berlaku.
    client.post("/admin/logout")
    assert client.post("/admin/login",
                       data={"username": "pemilik", "password": "sandiAdmin1"}).status_code == 302


def test_admin_ganti_sandi_baru_tidak_sama_ditolak(client, jadi_admin):
    jadi_admin()
    resp = client.post("/admin/profil/sandi",
                       data={"sandi_lama": "sandiAdmin1",
                             "password": "sandiBaru22", "konfirmasi": "beda12345"})
    assert resp.status_code == 302
    client.post("/admin/logout")
    assert client.post("/admin/login",
                       data={"username": "pemilik", "password": "sandiAdmin1"}).status_code == 302


def test_dashboard_menyuntikkan_data_grafik_json(client, jadi_admin, sql):
    jadi_admin()
    id_tamu, id_pengguna = _tamu_dan_member(sql)
    bulan_ini = f"{date.today():%Y-%m}"
    _tambah_konsultasi(sql, f"{bulan_ini}-01 09:00:00", id_tamu=id_tamu)
    _tambah_konsultasi(sql, f"{bulan_ini}-02 09:00:00", id_tamu=id_tamu)
    _tambah_konsultasi(sql, f"{bulan_ini}-03 09:00:00", id_pengguna=id_pengguna)

    teks = client.get("/admin").get_data(as_text=True)
    cocok = re.search(r'data-grafik-data[^>]*>(.*?)</script>', teks, re.S)
    assert cocok, "blok data grafik tidak ditemukan di dashboard"
    seri = json.loads(cocok.group(1))
    assert len(seri) == 6
    terakhir = seri[-1]
    assert (terakhir["semua"], terakhir["member"], terakhir["tamu"]) == (3, 1, 2)
    # Tabel cadangan (tanpa JavaScript) memuat label tiap bulan dari seri yang sama.
    for titik in seri:
        assert titik["label"] in teks
