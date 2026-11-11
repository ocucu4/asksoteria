-- Skema basis data Ask Soteria (bagian 7.1 SPEC). Semua CREATE memakai IF NOT EXISTS agar aman dijalankan ulang.

CREATE TABLE IF NOT EXISTS kebutuhan (
    id_kebutuhan   INTEGER PRIMARY KEY AUTOINCREMENT,
    kode           TEXT NOT NULL UNIQUE,
    nama_kebutuhan TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS produk (
    id_produk   INTEGER PRIMARY KEY AUTOINCREMENT,
    kode        TEXT NOT NULL UNIQUE,
    nama_produk TEXT NOT NULL,
    bentuk      TEXT NOT NULL,
    deskripsi   TEXT NOT NULL,
    jenis       TEXT NOT NULL CHECK (jenis IN ('rekomendasi','tambahan','info')),
    foto        TEXT
);

CREATE TABLE IF NOT EXISTS aturan (
    id_aturan    INTEGER PRIMARY KEY AUTOINCREMENT,
    id_kebutuhan INTEGER NOT NULL REFERENCES kebutuhan(id_kebutuhan) ON DELETE CASCADE,
    id_produk    INTEGER NOT NULL REFERENCES produk(id_produk) ON DELETE CASCADE,
    cf_pakar     REAL NOT NULL CHECK (cf_pakar > 0 AND cf_pakar <= 1),
    UNIQUE (id_kebutuhan, id_produk)
);

CREATE TABLE IF NOT EXISTS pengguna (
    id_pengguna   INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    email         TEXT NOT NULL UNIQUE,          -- disimpan huruf kecil
    no_telp       TEXT NOT NULL,                 -- dinormalisasi, mis. 628123456789
    password_hash TEXT NOT NULL,
    nama_tampilan TEXT,
    setuju_pada   TEXT NOT NULL,                 -- waktu persetujuan data pribadi
    dibuat        TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS tamu (
    id_tamu     INTEGER PRIMARY KEY AUTOINCREMENT,
    token       TEXT NOT NULL UNIQUE,            -- acak, disimpan di sesi peramban
    jumlah_coba INTEGER NOT NULL DEFAULT 0 CHECK (jumlah_coba >= 0),
    dibuat      TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS konsultasi (
    id_konsultasi INTEGER PRIMARY KEY AUTOINCREMENT,
    id_pengguna   INTEGER REFERENCES pengguna(id_pengguna) ON DELETE CASCADE,
    id_tamu       INTEGER REFERENCES tamu(id_tamu) ON DELETE CASCADE,
    tanggal       TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    CHECK ((id_pengguna IS NULL) + (id_tamu IS NULL) = 1)   -- tepat satu pemilik
);

CREATE TABLE IF NOT EXISTS detail_konsultasi (
    id_detail     INTEGER PRIMARY KEY AUTOINCREMENT,
    id_konsultasi INTEGER NOT NULL REFERENCES konsultasi(id_konsultasi) ON DELETE CASCADE,
    id_kebutuhan  INTEGER NOT NULL REFERENCES kebutuhan(id_kebutuhan),
    cf_user       REAL NOT NULL CHECK (cf_user > 0 AND cf_user <= 1)
);

CREATE TABLE IF NOT EXISTS hasil_konsultasi (
    id_hasil      INTEGER PRIMARY KEY AUTOINCREMENT,
    id_konsultasi INTEGER NOT NULL REFERENCES konsultasi(id_konsultasi) ON DELETE CASCADE,
    id_produk     INTEGER NOT NULL REFERENCES produk(id_produk),
    nilai_cf      REAL NOT NULL,
    kategori      TEXT NOT NULL,
    rincian       TEXT NOT NULL DEFAULT '[]'    -- JSON langkah perhitungan CF produk ini
);

CREATE TABLE IF NOT EXISTS admin (
    id_admin      INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
