"""Tes halaman admin dan perintah buat-admin (langkah 8, bagian 9.2 dan 10)."""

import re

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
    for angka, label in (("8", "produk"), ("8", "tujuan"), ("14", "aturan"),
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
    assert jumlah(sql, "produk") == 8 and jumlah(sql, "kebutuhan") == 8


def test_member_tidak_bisa_mengubah_data_admin(client, jadi_member, sql):
    jadi_member()
    resp = client.post("/admin/produk", data=PRODUK_BARU)
    assert resp.headers["Location"].endswith("/admin/login")
    assert jumlah(sql, "produk") == 8


def test_daftar_produk_admin(client, jadi_admin):
    jadi_admin()
    teks = client.get("/admin/produk").get_data(as_text=True)
    kode = re.findall(r'<tr data-kode="(P\d+)"', teks)
    assert kode == [f"P0{i}" for i in range(1, 9)]
    assert "Informasi saja (tidak dihitung)" in teks


def test_tambah_produk_kode_otomatis(client, jadi_admin, jadi_tamu, sql):
    jadi_admin()
    resp = client.post("/admin/produk", data=PRODUK_BARU)
    assert resp.status_code == 302
    assert "Berhasil disimpan." in client.get("/admin/produk").get_data(as_text=True)
    baru = sql("SELECT * FROM produk WHERE kode = 'P09'")[0]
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
    assert jumlah(sql, "produk") == 8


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
    assert jumlah(sql, "produk") == 8


def test_jenis_produk_yang_dipakai_aturan_tidak_bisa_diganti(client, jadi_admin, sql):
    jadi_admin()
    id_p = sql("SELECT id_produk FROM produk WHERE kode = 'P01'")[0][0]
    resp = client.post("/admin/produk", data={**PRODUK_BARU, "id_produk": id_p, "jenis": "info"})
    assert resp.status_code == 400
    assert "masih dipakai di 4 aturan" in resp.get_data(as_text=True)  # K01, K02, K03, K04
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


def test_login_admin_tanpa_csrf_ditolak(app, client):
    db.simpan_admin(app.config["DATABASE"], "pemilik", "sandiAdmin1")
    resp = client.post("/admin/login", csrf=False,
                       data={"username": "pemilik", "password": "sandiAdmin1"})
    assert resp.status_code == 403
    with client.session_transaction() as s:
        assert "admin_id" not in s
