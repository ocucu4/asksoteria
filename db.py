"""Koneksi SQLite, pembuatan tabel, dan pengisian data awal Ask Soteria.

Perintah terminal:
    python db.py init         membuat tabel dan mengisi data awal (aman dijalankan ulang)
    python db.py cek          menampilkan isi ringkas basis data
    python db.py buat-admin   membuat akun admin (atau mengganti kata sandinya)
"""

import getpass
import os
import re
import sqlite3
import sys
from pathlib import Path

from flask import current_app, g
from werkzeug.security import generate_password_hash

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
        for kode_p, foto in seed_data.FOTO.items():
            conn.execute("UPDATE produk SET foto = ? WHERE kode = ?", (foto, kode_p))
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


POLA_USERNAME_ADMIN = re.compile(r"[A-Za-z0-9._]{4,30}")
PANJANG_MIN_SANDI_ADMIN = 8


def admin_ada(path, username):
    conn = sambung(path)
    try:
        return conn.execute("SELECT 1 FROM admin WHERE lower(username) = lower(?)",
                            (username,)).fetchone() is not None
    finally:
        conn.close()


def simpan_admin(path, username, password):
    """Membuat akun admin, atau mengganti kata sandinya bila username sudah ada.

    Hanya hash kata sandi yang disimpan. Mengembalikan "dibuat" atau "diperbarui".
    Melempar ValueError dengan pesan yang bisa ditampilkan bila isian tidak memenuhi syarat.
    """
    if not POLA_USERNAME_ADMIN.fullmatch(username or ""):
        raise ValueError("Username 4-30 karakter, hanya huruf, angka, titik, atau garis bawah.")
    if len(password or "") < PANJANG_MIN_SANDI_ADMIN:
        raise ValueError(f"Kata sandi minimal {PANJANG_MIN_SANDI_ADMIN} karakter.")
    init_db(path)
    conn = sambung(path)
    try:
        with conn:
            cur = conn.execute("UPDATE admin SET password_hash = ? WHERE lower(username) = lower(?)",
                               (generate_password_hash(password), username))
            if cur.rowcount:
                return "diperbarui"
            conn.execute("INSERT INTO admin (username, password_hash) VALUES (?, ?)",
                         (username, generate_password_hash(password)))
            return "dibuat"
    finally:
        conn.close()


def perintah_buat_admin(path, masukan=input, sandi=getpass.getpass):
    """Perintah interaktif `python db.py buat-admin`. Kata sandi diketik tanpa ditampilkan."""
    print("Membuat akun admin Ask Soteria.")
    username = masukan("Username admin: ").strip()
    if not POLA_USERNAME_ADMIN.fullmatch(username):
        print("Username 4-30 karakter, hanya huruf, angka, titik, atau garis bawah. "
              "Tidak ada perubahan.")
        return 1
    init_db(path)
    if admin_ada(path, username):
        jawab = masukan(f"Admin '{username}' sudah ada. Ganti kata sandinya? (y/t): ").strip().lower()
        if jawab != "y":
            print("Dibatalkan. Tidak ada perubahan.")
            return 1
    kata_sandi = sandi(f"Kata sandi (minimal {PANJANG_MIN_SANDI_ADMIN} karakter): ")
    if kata_sandi != sandi("Ulangi kata sandi: "):
        print("Kata sandi tidak sama. Tidak ada perubahan.")
        return 1
    try:
        hasil = simpan_admin(path, username, kata_sandi)
    except ValueError as galat:
        print(f"{galat} Tidak ada perubahan.")
        return 1
    print(f"Akun admin '{username}' berhasil {hasil}.")
    return 0


def main(argv):
    perintah = argv[1] if len(argv) > 1 else ""
    if perintah == "init":
        init_db(DB_BAWAAN)
        print(f"Basis data siap: {DB_BAWAAN}")
    elif perintah == "cek":
        init_db(DB_BAWAAN)
        cek(DB_BAWAAN)
    elif perintah == "buat-admin":
        return perintah_buat_admin(DB_BAWAAN)
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
