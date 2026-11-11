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


def test_login_admin_tanpa_csrf_ditolak(app, client):
    db.simpan_admin(app.config["DATABASE"], "pemilik", "sandiAdmin1")
    resp = client.post("/admin/login", csrf=False,
                       data={"username": "pemilik", "password": "sandiAdmin1"})
    assert resp.status_code == 403
    with client.session_transaction() as s:
        assert "admin_id" not in s
