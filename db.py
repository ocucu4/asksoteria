"""Koneksi SQLite, pembuatan tabel, dan pengisian data awal Ask Soteria.

Perintah terminal:
    python db.py init   membuat tabel dan mengisi data awal (aman dijalankan ulang)
    python db.py cek    menampilkan isi ringkas basis data
"""

import os
import sqlite3
import sys
from pathlib import Path

from flask import current_app, g

import seed_data

BASE_DIR = Path(__file__).resolve().parent
SKEMA = BASE_DIR / "schema.sql"
# Lokasi basis data bawaan; bisa diganti lewat variabel lingkungan ASK_SOTERIA_DB.
DB_BAWAAN = Path(os.environ.get("ASK_SOTERIA_DB") or BASE_DIR / "ask_soteria.db")


def sambung(path):
    """Membuka koneksi SQLite dengan foreign key aktif dan baris berbentuk dict-like."""
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(path):
    """Membuat tabel bila belum ada, lalu mengisi data awal bila basis data masih kosong.

    Idempoten: dijalankan berkali-kali tidak menggandakan data. Data awal hanya dimuat
    ketika tabel kebutuhan dan produk sama-sama kosong, sehingga perubahan dari halaman
    admin (termasuk aturan yang dihapus) tidak tertimpa saat aplikasi dijalankan ulang.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sambung(path)
    try:
        conn.executescript(SKEMA.read_text(encoding="utf-8"))
        perbarui_skema(conn)
        jumlah_k = conn.execute("SELECT COUNT(*) FROM kebutuhan").fetchone()[0]
        jumlah_p = conn.execute("SELECT COUNT(*) FROM produk").fetchone()[0]
        if jumlah_k == 0 and jumlah_p == 0:
            isi_data_awal(conn)
    finally:
        conn.close()


def perbarui_skema(conn):
    """Menambah kolom baru pada basis data lama (CREATE IF NOT EXISTS tidak menambah kolom).

    Saat ini: kolom hasil_konsultasi.rincian (JSON langkah perhitungan).
    """
    kolom = {r["name"] for r in conn.execute("PRAGMA table_info(hasil_konsultasi)")}
    if "rincian" not in kolom:
        with conn:
            conn.execute("ALTER TABLE hasil_konsultasi "
                         "ADD COLUMN rincian TEXT NOT NULL DEFAULT '[]'")


def isi_data_awal(conn):
    """Memasukkan kebutuhan, produk, dan aturan dari seed_data.py dalam satu transaksi."""
    with conn:
        conn.executemany(
            "INSERT OR IGNORE INTO kebutuhan (kode, nama_kebutuhan) VALUES (?, ?)",
            seed_data.KEBUTUHAN,
        )
        conn.executemany(
            "INSERT OR IGNORE INTO produk (kode, nama_produk, bentuk, deskripsi, jenis) "
            "VALUES (:kode, :nama_produk, :bentuk, :deskripsi, :jenis)",
            seed_data.PRODUK,
        )
        for kode_k, kode_p, cf_pakar in seed_data.ATURAN:
            conn.execute(
                "INSERT OR IGNORE INTO aturan (id_kebutuhan, id_produk, cf_pakar) "
                "SELECT k.id_kebutuhan, p.id_produk, ? FROM kebutuhan k, produk p "
                "WHERE k.kode = ? AND p.kode = ?",
                (cf_pakar, kode_k, kode_p),
            )


def get_db():
    """Koneksi basis data untuk satu permintaan (disimpan di flask.g)."""
    if "db" not in g:
        g.db = sambung(current_app.config["DATABASE"])
    return g.db


def tutup_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_app(app):
    """Mendaftarkan penutupan koneksi dan memastikan basis data siap dipakai."""
    app.config.setdefault("DATABASE", str(DB_BAWAAN))
    app.teardown_appcontext(tutup_db)
    init_db(app.config["DATABASE"])


def cek(path):
    """Mencetak ringkasan isi basis data (untuk pemeriksaan cepat)."""
    conn = sambung(path)
    try:
        # Nama tabel berasal dari daftar tetap di bawah ini, bukan dari input pengguna.
        for tabel in ("kebutuhan", "produk", "aturan", "pengguna", "tamu",
                      "konsultasi", "detail_konsultasi", "hasil_konsultasi", "admin"):
            jumlah = conn.execute(f"SELECT COUNT(*) FROM {tabel}").fetchone()[0]
            print(f"{tabel:<18} {jumlah}")
        print("\nAturan (kebutuhan -> produk, CF pakar):")
        baris = conn.execute(
            "SELECT k.kode AS kk, k.nama_kebutuhan, p.kode AS kp, p.nama_produk, a.cf_pakar "
            "FROM aturan a JOIN kebutuhan k USING (id_kebutuhan) JOIN produk p USING (id_produk) "
            "ORDER BY k.kode, p.kode"
        )
        for r in baris:
            print(f"  {r['kk']} {r['nama_kebutuhan']:<36} -> {r['kp']} {r['nama_produk']:<38} {r['cf_pakar']}")
    finally:
        conn.close()


def main(argv):
    perintah = argv[1] if len(argv) > 1 else ""
    if perintah == "init":
        init_db(DB_BAWAAN)
        print(f"Basis data siap: {DB_BAWAAN}")
    elif perintah == "cek":
        init_db(DB_BAWAAN)
        cek(DB_BAWAAN)
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
