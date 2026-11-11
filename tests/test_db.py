"""Tes basis data: skema, data awal (bagian 5 dan 6), idempotensi, dan foreign key."""

import sqlite3

import pytest

import db
import seed_data


@pytest.fixture
def conn(tmp_path):
    path = tmp_path / "uji.db"
    db.init_db(path)
    c = db.sambung(path)
    yield c
    c.close()


def hitung(conn, tabel):
    return conn.execute(f"SELECT COUNT(*) FROM {tabel}").fetchone()[0]


def test_sembilan_tabel_dibuat(conn):
    nama = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
    assert nama == {"kebutuhan", "produk", "aturan", "pengguna", "tamu", "konsultasi",
                    "detail_konsultasi", "hasil_konsultasi", "admin"}


def test_data_awal_sesuai_spec(conn):
    assert hitung(conn, "kebutuhan") == 8
    assert hitung(conn, "produk") == 8
    assert hitung(conn, "aturan") == 14
    jenis = dict(conn.execute("SELECT kode, jenis FROM produk"))
    assert jenis["P07"] == "tambahan"
    assert jenis["P08"] == "info"
    assert all(jenis[f"P0{i}"] == "rekomendasi" for i in range(1, 7))
    k05 = conn.execute("SELECT nama_kebutuhan FROM kebutuhan WHERE kode = 'K05'").fetchone()[0]
    assert k05 == "Melancarkan pencernaan (sulit BAB)"


def test_aturan_sama_dengan_tabel_6_2(conn):
    baris = conn.execute(
        "SELECT k.kode, p.kode, a.cf_pakar FROM aturan a "
        "JOIN kebutuhan k USING (id_kebutuhan) JOIN produk p USING (id_produk)").fetchall()
    assert sorted(tuple(r) for r in baris) == sorted(seed_data.ATURAN)
    # Aturan hanya menunjuk produk berjenis rekomendasi.
    jenis = conn.execute(
        "SELECT DISTINCT p.jenis FROM aturan a JOIN produk p USING (id_produk)").fetchall()
    assert [r[0] for r in jenis] == ["rekomendasi"]


def test_init_db_idempoten(tmp_path):
    path = tmp_path / "uji.db"
    for _ in range(3):
        db.init_db(path)
    c = db.sambung(path)
    try:
        assert (hitung(c, "kebutuhan"), hitung(c, "produk"), hitung(c, "aturan")) == (8, 8, 14)
    finally:
        c.close()


def test_init_db_tidak_mengembalikan_aturan_yang_dihapus_admin(tmp_path):
    path = tmp_path / "uji.db"
    db.init_db(path)
    c = db.sambung(path)
    with c:
        c.execute("DELETE FROM aturan WHERE id_aturan = 1")
    c.close()
    db.init_db(path)
    c = db.sambung(path)
    try:
        assert hitung(c, "aturan") == 13
    finally:
        c.close()


def test_basis_data_lama_mendapat_kolom_rincian(tmp_path):
    path = tmp_path / "lama.db"
    c = sqlite3.connect(path)
    c.executescript("""
        CREATE TABLE hasil_konsultasi (
            id_hasil INTEGER PRIMARY KEY AUTOINCREMENT,
            id_konsultasi INTEGER NOT NULL, id_produk INTEGER NOT NULL,
            nilai_cf REAL NOT NULL, kategori TEXT NOT NULL);
        INSERT INTO hasil_konsultasi (id_konsultasi, id_produk, nilai_cf, kategori)
            VALUES (1, 1, 0.8, 'Sesuai');
    """)
    c.close()
    db.init_db(path)
    db.init_db(path)  # tetap idempoten
    c = db.sambung(path)
    try:
        kolom = [r["name"] for r in c.execute("PRAGMA table_info(hasil_konsultasi)")]
        assert kolom.count("rincian") == 1
        assert c.execute("SELECT rincian FROM hasil_konsultasi").fetchone()[0] == "[]"
    finally:
        c.close()


def test_foreign_key_aktif(conn):
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO aturan (id_kebutuhan, id_produk, cf_pakar) VALUES (999, 1, 0.5)")


def test_cek_constraint_cf_pakar(conn):
    for nilai in (0, 1.5, -0.2):
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO aturan (id_kebutuhan, id_produk, cf_pakar) VALUES (2, 3, ?)",
                         (nilai,))


def test_aturan_ganda_ditolak(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO aturan (id_kebutuhan, id_produk, cf_pakar) VALUES (1, 1, 0.6)")


def test_konsultasi_harus_tepat_satu_pemilik(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO konsultasi (id_pengguna, id_tamu) VALUES (NULL, NULL)")
    conn.execute("INSERT INTO tamu (token) VALUES ('abc')")
    conn.execute("INSERT INTO konsultasi (id_tamu) VALUES (1)")
    assert hitung(conn, "konsultasi") == 1


def test_aplikasi_memakai_basis_data_uji(app):
    with app.app_context():
        assert db.get_db().execute("SELECT COUNT(*) FROM produk").fetchone()[0] == 8
