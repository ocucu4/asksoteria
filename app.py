"""Ask Soteria: aplikasi web sistem pakar rekomendasi produk nutrisi (Certainty Factor)."""

import hmac
import json
import os
import re
import secrets
import sqlite3
from functools import wraps
from pathlib import Path

from flask import (Flask, abort, current_app, flash, g, redirect, render_template, request,
                   session, url_for)
from itsdangerous import BadSignature, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

import cf
import db
import mailer

BASE_DIR = Path(__file__).resolve().parent
VERSI = "1.0.0"

# Teks peringatan bagian 8 SPEC (disetujui pemilik toko).
PERINGATAN_PENUH = (
    "Rekomendasi ini hanya berdasarkan pengalaman pemilik toko dan bukan nasihat medis. "
    "Produk ini bukan obat. Ibu hamil, anak kecil, orang yang punya alergi, atau yang sedang "
    "minum obat dari dokter sebaiknya berkonsultasi dengan dokter terlebih dahulu."
)
PERINGATAN_SINGKAT = (
    "Produk ini bukan obat. Ibu hamil, anak kecil, orang yang punya alergi, atau yang sedang "
    "minum obat dari dokter sebaiknya berkonsultasi dengan dokter terlebih dahulu."
)

# Pilihan tingkat di form: nilai yang dikirim form -> label (CF-nya dari cf.TINGKAT_KEBUTUHAN).
TINGKAT_FORM = {
    "sangat": "Sangat butuh",
    "butuh": "Butuh",
    "sedikit": "Sedikit butuh",
}
TINGKAT_BAWAAN = "butuh"

# Syarat kotak "Tambahan opsional" PPP (bagian 5).
KODE_F1 = "P01"
KODE_PPP = "P07"
KEBUTUHAN_PEMICU_PPP = {"K01", "K02", "K03"}
TEKS_PPP = ("Tambahan opsional: Personalized Protein Powder (PPP) dapat dicampurkan ke dalam "
            "shake. Tanyakan ke penjual untuk takarannya.")

INFO_RASA_F1 = ("Rasa Formula 1 yang paling disukai pelanggan adalah vanila, karena bisa "
                "dicampur dengan berbagai buah segar (misalnya pisang, buah naga, atau buah "
                "musiman) sesuai stok.")
PERINGATAN_PRODUK_INFO = ("Konsultasikan dengan dokter sebelum mengonsumsi produk ini, "
                          "terutama jika Anda memiliki kondisi jantung atau sedang dalam "
                          "pengobatan.")

PESAN_PILIH_JALUR ="Silakan masuk, daftar, atau coba sebagai tamu."
PESAN_MINIMAL_SATU = "Pilih minimal satu tujuan."
PESAN_PILIHAN_TIDAK_VALID = ("Maaf, ada pilihan yang tidak dapat kami proses. "
                             "Silakan pilih ulang tujuan Anda.")
PESAN_TIDAK_ADA_HASIL = "Belum ada produk yang cocok. Silakan tanyakan langsung ke penjual."
PESAN_LOGIN_GAGAL = "Nama pengguna atau kata sandi salah."
PESAN_PERLU_MASUK = "Silakan masuk sebagai member untuk membuka halaman ini."

TEKS_PERSETUJUAN = (
    "Saya setuju email dan nomor telepon saya digunakan untuk pemulihan akun dan untuk "
    "dihubungi oleh Rumah Sehat Soteria, tidak dibagikan ke pihak lain, dan saya memahami "
    "bahwa rekomendasi ini bukan nasihat medis."
)

# Aturan pendaftaran member (bagian 9.1.2).
POLA_USERNAME = re.compile(r"[A-Za-z0-9._]{4,30}")
POLA_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
PANJANG_MAKS_EMAIL = 254
PANJANG_MIN_SANDI = 8
PANJANG_MAKS_SANDI = 128
PANJANG_MAKS_NAMA = 50

HASH_SAMARAN = generate_password_hash(secrets.token_hex(16))

# Batas konsultasi untuk tamu (bagian 9.1.1). Penghitung disimpan di server (tabel tamu).
BATAS_TAMU = 5


class BatasTamuHabis(Exception):
    """Tamu sudah memakai seluruh jatah percobaan."""


# Lupa kata sandi (bagian 9.1.3).
MASA_BERLAKU_RESET = 30 * 60  # detik
PESAN_LUPA_TERKIRIM = ("Jika email terdaftar, tautan untuk mengatur ulang kata sandi telah "
                       "dikirim. Periksa kotak masuk dan folder spam.")
PESAN_TAUTAN_TIDAK_VALID = "Tautan tidak valid atau sudah kedaluwarsa."
SUBJEK_RESET = "Atur ulang kata sandi Ask Soteria"

NAMA_BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
              "September", "Oktober", "November", "Desember"]


# ---------------------------------------------------------------------------
# Format angka (gaya Indonesia: koma sebagai pemisah desimal)
# ---------------------------------------------------------------------------

def format_cf(nilai):
    """0.896 -> '0,896'; 1.0 -> '1,0' (maksimal 6 desimal, tanpa nol di belakang)."""
    teks = f"{nilai:.6f}".rstrip("0")
    if teks.endswith("."):
        teks += "0"
    return teks.replace(".", ",")


def format_persen(nilai):
    """89.6 -> '89,6' (satu desimal, bagian 4.5)."""
    return f"{nilai:.1f}".replace(".", ",")


def format_tanggal(teks):
    """'2026-11-11 14:03:22' -> '11 November 2026, 14.03'."""
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2})(:\d{2})?", teks or "")
    if not m:
        return teks
    tahun, bulan, hari, jam, menit = m.group(1, 2, 3, 4, 5)
    return f"{int(hari)} {NAMA_BULAN[int(bulan) - 1]} {tahun}, {jam}.{menit}"


# ---------------------------------------------------------------------------
# Validasi akun member (bagian 9.1.2)
# ---------------------------------------------------------------------------

def normalisasi_telepon(teks):
    """Menormalkan nomor telepon ke bentuk 62..., atau None bila tidak valid.

    Diterima: 08..., +62..., 62... (spasi, titik, dan tanda hubung diabaikan).
    Setelah dinormalkan harus berupa 10-14 angka.
    """
    nomor = re.sub(r"[\s.\-]", "", teks or "")
    if nomor.startswith("+62"):
        nomor = "62" + nomor[3:]
    elif nomor.startswith("0"):
        nomor = "62" + nomor[1:]
    elif not nomor.startswith("62"):
        return None
    if not re.fullmatch(r"[0-9]{10,14}", nomor):
        return None
    return nomor


def periksa_sandi(sandi, konfirmasi):
    """Pesan galat untuk kata sandi baru, atau None bila memenuhi syarat."""
    if len(sandi) < PANJANG_MIN_SANDI:
        return f"Kata sandi minimal {PANJANG_MIN_SANDI} karakter."
    if len(sandi) > PANJANG_MAKS_SANDI:
        return f"Kata sandi paling banyak {PANJANG_MAKS_SANDI} karakter."
    if sandi != konfirmasi:
        return "Konfirmasi kata sandi tidak sama."
    return None


def periksa_pendaftaran(conn, form):
    """Memvalidasi form pendaftaran di server.

    Mengembalikan (data, galat): data siap simpan dan galat berupa {nama_kolom: pesan}.
    """
    galat = {}
    username = form.get("username", "").strip()
    email = form.get("email", "").strip().lower()
    telepon = form.get("no_telp", "").strip()
    nama = form.get("nama_tampilan", "").strip()
    sandi = form.get("password", "")
    konfirmasi = form.get("konfirmasi", "")

    if not POLA_USERNAME.fullmatch(username):
        galat["username"] = ("Username 4-30 karakter, hanya huruf, angka, titik, "
                             "atau garis bawah.")
    elif conn.execute("SELECT 1 FROM pengguna WHERE lower(username) = lower(?)",
                      (username,)).fetchone():
        galat["username"] = "Username sudah dipakai."

    if len(email) > PANJANG_MAKS_EMAIL or not POLA_EMAIL.fullmatch(email):
        galat["email"] = "Format email tidak valid. Contoh: nama@contoh.com"
    elif conn.execute("SELECT 1 FROM pengguna WHERE email = ?", (email,)).fetchone():
        galat["email"] = "Email sudah terdaftar."

    no_telp = normalisasi_telepon(telepon)
    if no_telp is None:
        galat["no_telp"] = ("Nomor telepon tidak valid. Tulis dengan awalan 08, +62, atau 62, "
                            "berisi 10-14 angka.")

    if len(nama) > PANJANG_MAKS_NAMA:
        galat["nama_tampilan"] = f"Nama tampilan paling banyak {PANJANG_MAKS_NAMA} karakter."

    pesan_sandi = periksa_sandi(sandi, konfirmasi)
    if pesan_sandi:
        galat["password"] = pesan_sandi

    if form.get("setuju") != "ya":
        galat["setuju"] = "Centang persetujuan untuk melanjutkan pendaftaran."

    data = {"username": username, "email": email, "no_telp": no_telp,
            "nama_tampilan": nama or None, "password": sandi}
    return data, galat


# ---------------------------------------------------------------------------
# Identitas pengunjung (member atau tamu)
# ---------------------------------------------------------------------------

def muat_identitas():
    """Mengisi g.member atau g.tamu dari sesi, setelah dicek ke basis data.

    Penanda sesi yang tidak lagi cocok dengan basis data dibuang.
    """
    g.member = None
    g.tamu = None
    g.admin = None
    conn = db.get_db()
    if "admin_id" in session:
        g.admin = conn.execute("SELECT id_admin, username FROM admin WHERE id_admin = ?",
                               (session["admin_id"],)).fetchone()
        if g.admin is None:
            session.pop("admin_id", None)
    if "pengguna_id" in session:
        g.member = conn.execute(
            "SELECT id_pengguna, username, nama_tampilan FROM pengguna WHERE id_pengguna = ?",
            (session["pengguna_id"],)).fetchone()
        if g.member is None:
            session.pop("pengguna_id", None)
    if g.member is None and "tamu_id" in session:
        g.tamu = conn.execute(
            "SELECT id_tamu, jumlah_coba FROM tamu WHERE id_tamu = ?",
            (session["tamu_id"],)).fetchone()
        if g.tamu is None:
            session.pop("tamu_id", None)


# ---------------------------------------------------------------------------
# Perlindungan CSRF (tanpa pustaka tambahan)
# ---------------------------------------------------------------------------

KUNCI_CSRF = "csrf_token"


def token_csrf():
    """Token acak per sesi; dipasang sebagai hidden field di setiap form POST."""
    if KUNCI_CSRF not in session:
        session[KUNCI_CSRF] = secrets.token_urlsafe(32)
    return session[KUNCI_CSRF]


def periksa_csrf():
    """Menolak (403) setiap POST yang tokennya tidak ada atau tidak cocok dengan sesi.

    Perbandingan memakai hmac.compare_digest agar lama pemeriksaan tidak membocorkan isi token.
    """
    if request.method != "POST":
        return
    dikirim = request.form.get(KUNCI_CSRF, "")
    disimpan = session.get(KUNCI_CSRF, "")
    if not dikirim or not disimpan or not hmac.compare_digest(
            dikirim.encode("utf-8"), disimpan.encode("utf-8")):
        abort(403)


def identitas_required(fungsi):
    """Halaman hanya untuk member atau tamu aktif; selain itu diarahkan ke beranda."""
    @wraps(fungsi)
    def pembungkus(*args, **kwargs):
        if g.member is None and g.tamu is None:
            flash(PESAN_PILIH_JALUR, "info")
            return redirect(url_for("beranda"))
        return fungsi(*args, **kwargs)
    return pembungkus


def admin_required(fungsi):
    """Halaman admin; tanpa sesi admin diarahkan ke /admin/login.

    Sesi admin (session["admin_id"]) terpisah dari sesi member (session["pengguna_id"]),
    sehingga login sebagai member tidak memberi akses admin.
    """
    @wraps(fungsi)
    def pembungkus(*args, **kwargs):
        if g.admin is None:
            flash("Silakan masuk sebagai admin.", "info")
            return redirect(url_for("admin_login"))
        return fungsi(*args, **kwargs)
    return pembungkus


def member_required(fungsi):
    """Halaman khusus member; tanpa login member diarahkan ke /masuk."""
    @wraps(fungsi)
    def pembungkus(*args, **kwargs):
        if g.member is None:
            flash(PESAN_PERLU_MASUK, "info")
            return redirect(url_for("masuk"))
        return fungsi(*args, **kwargs)
    return pembungkus


def sisa_percobaan_tamu():
    """Sisa konsultasi tamu saat ini, atau None bila pengunjung bukan tamu."""
    if g.get("tamu") is None:
        return None
    return max(BATAS_TAMU - g.tamu["jumlah_coba"], 0)


def batas_tamu_habis():
    return g.get("tamu") is not None and g.tamu["jumlah_coba"] >= BATAS_TAMU


def serializer_reset():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="reset-sandi")


def buat_token_reset(akun):
    """Token reset berisi id akun dan 12 karakter terakhir hash kata sandi saat ini.

    Karena hash berubah setelah kata sandi diganti, token otomatis hanya bisa dipakai sekali.
    """
    return serializer_reset().dumps({"id": akun["id_pengguna"],
                                     "h": akun["password_hash"][-12:]})


def baca_token_reset(conn, token):
    """Akun pemilik token bila token sah, belum kedaluwarsa, dan belum terpakai; selain itu None."""
    try:
        data = serializer_reset().loads(token, max_age=MASA_BERLAKU_RESET)
    except BadSignature:  # termasuk SignatureExpired
        return None
    if not isinstance(data, dict) or not isinstance(data.get("id"), int) \
            or not isinstance(data.get("h"), str):
        return None
    akun = conn.execute("SELECT id_pengguna, username, password_hash FROM pengguna "
                        "WHERE id_pengguna = ?", (data["id"],)).fetchone()
    if akun is None or not hmac.compare_digest(akun["password_hash"][-12:], data["h"]):
        return None
    return akun


def tautan_mutlak(endpoint, **nilai):
    """Alamat lengkap untuk dikirim lewat email.

    Bila ASK_SOTERIA_URL diatur (http/https), alamat itu yang dipakai sehingga tautan
    tidak bisa dibelokkan lewat header Host palsu. Bila tidak, dipakai alamat permintaan
    (aman untuk demo di localhost).
    """
    dasar = current_app.config.get("URL_DASAR", "")
    if re.match(r"https?://[^\s/]+", dasar):
        return dasar.rstrip("/") + url_for(endpoint, **nilai)
    return url_for(endpoint, _external=True, **nilai)


def isi_email_reset(username, tautan):
    return (
        f"Halo {username},\n\n"
        "Kami menerima permintaan untuk mengatur ulang kata sandi akun Ask Soteria Anda. "
        "Buka tautan berikut untuk membuat kata sandi baru:\n\n"
        f"{tautan}\n\n"
        "Tautan ini berlaku selama 30 menit dan hanya dapat dipakai satu kali.\n\n"
        "Abaikan email ini jika Anda tidak meminta reset.\n\n"
        "Salam,\nRumah Sehat Soteria\n"
    )


def mulai_sesi_member(id_pengguna):
    """Sesi lama (termasuk sesi tamu) dihapus sebelum sesi member diisi (bagian 10)."""
    session.clear()
    session["pengguna_id"] = id_pengguna


# ---------------------------------------------------------------------------
# Basis pengetahuan dari database
# ---------------------------------------------------------------------------

def daftar_kebutuhan(conn):
    return conn.execute(
        "SELECT id_kebutuhan, kode, nama_kebutuhan FROM kebutuhan ORDER BY kode").fetchall()


def muat_basis_pengetahuan(conn):
    """Membaca aturan dan produk untuk hitung_cf.

    Hanya produk berjenis 'rekomendasi' yang ikut dihitung; produk 'tambahan' dan 'info'
    tidak pernah masuk perhitungan walaupun ada aturan yang menunjuknya.
    """
    aturan = {}
    for r in conn.execute(
            "SELECT k.kode AS kode_k, p.kode AS kode_p, a.cf_pakar "
            "FROM aturan a JOIN kebutuhan k ON k.id_kebutuhan = a.id_kebutuhan "
            "JOIN produk p ON p.id_produk = a.id_produk "
            "WHERE p.jenis = 'rekomendasi' ORDER BY p.kode"):
        aturan.setdefault(r["kode_k"], {})[r["kode_p"]] = r["cf_pakar"]
    produk = {r["kode"]: r for r in conn.execute(
        "SELECT id_produk, kode, nama_produk, jenis FROM produk")}
    return aturan, produk


# ---------------------------------------------------------------------------
# Proses konsultasi
# ---------------------------------------------------------------------------

def baca_pilihan(form, kebutuhan):
    """Memvalidasi isian form konsultasi di server (jangan percaya form).

    Mengembalikan (pilihan, galat):
        pilihan : {kode_kebutuhan: kunci_tingkat} terurut menurut kode kebutuhan
        galat   : None bila valid, atau pesan untuk pengguna
    Kode kebutuhan yang tidak ada di database, atau tingkat di luar tiga pilihan,
    membuat seluruh kiriman ditolak.
    """
    kode_sah = [k["kode"] for k in kebutuhan]
    dipilih = form.getlist("kebutuhan")
    if not dipilih:
        return {}, PESAN_MINIMAL_SATU
    if any(kode not in kode_sah for kode in dipilih):
        return {}, PESAN_PILIHAN_TIDAK_VALID
    pilihan = {}
    for kode in kode_sah:  # urutan tetap menurut kode, duplikat otomatis hilang
        if kode in dipilih:
            tingkat = form.get(f"tingkat_{kode}")
            if tingkat not in TINGKAT_FORM:
                return {}, PESAN_PILIHAN_TIDAK_VALID
            pilihan[kode] = tingkat
    return pilihan, None


def cf_pengguna(kunci_tingkat):
    return cf.TINGKAT_KEBUTUHAN[TINGKAT_FORM[kunci_tingkat]]


def label_tingkat(nilai_cf):
    """Kebalikan dari cf_pengguna, untuk menampilkan tingkat dari nilai yang tersimpan."""
    for label, nilai in cf.TINGKAT_KEBUTUHAN.items():
        if abs(nilai - nilai_cf) < 1e-9:
            return label
    return format_cf(nilai_cf)


def buat_rincian(kode_produk, langkah, nama_k):
    """Langkah perhitungan satu produk dalam bentuk yang disimpan sebagai JSON.

    Nama kebutuhan ikut disimpan agar riwayat tetap tampil apa adanya walaupun
    data kebutuhan diubah admin di kemudian hari.
    """
    return [{"kebutuhan": l["kebutuhan"], "nama_kebutuhan": nama_k[l["kebutuhan"]],
             "cf_pakar": l["cf_pakar"], "cf_user": l["cf_user"],
             "nilai": l["nilai"], "gabungan": l["gabungan"]}
            for l in langkah if l["produk"] == kode_produk]


def simpan_konsultasi(conn, pilihan_cf, hasil, langkah, kebutuhan, produk,
                      id_pengguna=None, id_tamu=None):
    """Menyimpan satu konsultasi beserta pilihan, hasil, dan rincian perhitungannya.

    Semua dalam satu transaksi. Tepat satu pemilik: id_pengguna (member) atau id_tamu
    (tamu). Untuk tamu, jumlah_coba bertambah 1 di transaksi yang sama, hanya bila masih
    di bawah BATAS_TAMU; jika tidak, BatasTamuHabis dilempar dan tidak ada yang tersimpan.
    Mengembalikan id_konsultasi.
    """
    id_k = {k["kode"]: k["id_kebutuhan"] for k in kebutuhan}
    nama_k = {k["kode"]: k["nama_kebutuhan"] for k in kebutuhan}
    with conn:
        if id_tamu is not None:
            # Pemeriksaan dan penambahan dalam satu perintah agar dua kiriman bersamaan
            # tidak bisa melewati batas.
            cur = conn.execute(
                "UPDATE tamu SET jumlah_coba = jumlah_coba + 1 "
                "WHERE id_tamu = ? AND jumlah_coba < ?", (id_tamu, BATAS_TAMU))
            if cur.rowcount != 1:
                raise BatasTamuHabis()
        cur = conn.execute("INSERT INTO konsultasi (id_pengguna, id_tamu) VALUES (?, ?)",
                           (id_pengguna, id_tamu))
        id_konsultasi = cur.lastrowid
        conn.executemany(
            "INSERT INTO detail_konsultasi (id_konsultasi, id_kebutuhan, cf_user) VALUES (?, ?, ?)",
            [(id_konsultasi, id_k[kode], nilai) for kode, nilai in pilihan_cf.items()])
        # Baris hasil disisipkan sesuai urutan peringkat; id_hasil menjaga urutan itu.
        conn.executemany(
            "INSERT INTO hasil_konsultasi (id_konsultasi, id_produk, nilai_cf, kategori, rincian) "
            "VALUES (?, ?, ?, ?, ?)",
            [(id_konsultasi, produk[h["kode"]]["id_produk"], h["cf"], h["label"],
              json.dumps(buat_rincian(h["kode"], langkah, nama_k), ensure_ascii=False))
             for h in hasil])
    return id_konsultasi


def susun_perhitungan(rincian):
    """Menambahkan teks rumus pada setiap langkah tersimpan (tanpa menghitung ulang CF)."""
    baris, lama = [], None
    for r in rincian:
        if lama is None:
            rumus = f"{format_cf(r['nilai'])} (nilai awal)"
        else:
            rumus = (f"{format_cf(lama)} + {format_cf(r['nilai'])} × "
                     f"(1 − {format_cf(lama)}) = {format_cf(r['gabungan'])}")
        baris.append({**r, "tingkat": label_tingkat(r["cf_user"]), "rumus": rumus})
        lama = r["gabungan"]
    return baris


def muat_tampilan_konsultasi(conn, id_konsultasi):
    """Menyusun data halaman hasil dari data tersimpan (bagian 9.3), apa adanya.

    Dipakai oleh /hasil/<id> dan /riwayat/<id>. Tidak menghitung ulang CF, sehingga
    perubahan aturan oleh admin tidak mengubah hasil konsultasi yang sudah lalu.
    """
    detail = conn.execute(
        "SELECT k.kode, k.nama_kebutuhan, d.cf_user FROM detail_konsultasi d "
        "JOIN kebutuhan k ON k.id_kebutuhan = d.id_kebutuhan "
        "WHERE d.id_konsultasi = ? ORDER BY d.id_detail", (id_konsultasi,)).fetchall()
    ringkasan = [{"nama": d["nama_kebutuhan"], "tingkat": label_tingkat(d["cf_user"])}
                 for d in detail]

    kartu = []
    for h in conn.execute(
            "SELECT p.kode, p.nama_produk, p.bentuk, p.deskripsi, p.foto, "
            "h.nilai_cf, h.kategori, h.rincian FROM hasil_konsultasi h "
            "JOIN produk p ON p.id_produk = h.id_produk "
            "WHERE h.id_konsultasi = ? ORDER BY h.id_hasil", (id_konsultasi,)):
        rincian = json.loads(h["rincian"] or "[]")
        kartu.append({
            "kode": h["kode"],
            "nama": h["nama_produk"],
            "bentuk": h["bentuk"],
            "deskripsi": h["deskripsi"],
            "foto": h["foto"],
            "cf": h["nilai_cf"],
            "persen": round(h["nilai_cf"] * 100, 1),
            "label": h["kategori"],
            "alasan": [r["nama_kebutuhan"] for r in rincian],
            "perhitungan": susun_perhitungan(rincian),
        })

    # PPP tampil bila F1 berlabel Sesuai atau lebih dan pengguna memilih K01, K02, atau K03.
    f1 = next((k for k in kartu if k["kode"] == KODE_F1), None)
    ppp = conn.execute("SELECT 1 FROM produk WHERE kode = ? AND jenis = 'tambahan'",
                       (KODE_PPP,)).fetchone()
    tampil_ppp = (
        f1 is not None
        and f1["label"] in ("Sesuai", "Sangat Sesuai")
        and bool(KEBUTUHAN_PEMICU_PPP & {d["kode"] for d in detail})
        and ppp is not None
    )
    return {"ringkasan": ringkasan, "kartu": kartu, "tampil_ppp": tampil_ppp,
            "pesan_kosong": PESAN_TIDAK_ADA_HASIL, "teks_ppp": TEKS_PPP}


def cari_konsultasi_milik_pengunjung(conn, id_konsultasi):
    """Konsultasi hanya dikembalikan bila milik pengunjung saat ini; selain itu None.

    Member dicocokkan dengan id_pengguna dari sesi, tamu dengan id_tamu dari sesi.
    Nomor di URL saja tidak cukup untuk membuka konsultasi.
    """
    if g.member is not None:
        return conn.execute(
            "SELECT id_konsultasi, tanggal FROM konsultasi "
            "WHERE id_konsultasi = ? AND id_pengguna = ?",
            (id_konsultasi, g.member["id_pengguna"])).fetchone()
    if g.tamu is not None:
        return conn.execute(
            "SELECT id_konsultasi, tanggal FROM konsultasi "
            "WHERE id_konsultasi = ? AND id_tamu = ?",
            (id_konsultasi, g.tamu["id_tamu"])).fetchone()
    return None


def daftar_riwayat_member(conn, id_pengguna):
    """Konsultasi milik satu member, terbaru di atas, dengan kebutuhan dan produk teratas."""
    daftar = []
    for k in conn.execute(
            "SELECT id_konsultasi, tanggal FROM konsultasi WHERE id_pengguna = ? "
            "ORDER BY tanggal DESC, id_konsultasi DESC", (id_pengguna,)):
        kebutuhan = [r[0] for r in conn.execute(
            "SELECT kb.nama_kebutuhan FROM detail_konsultasi d "
            "JOIN kebutuhan kb ON kb.id_kebutuhan = d.id_kebutuhan "
            "WHERE d.id_konsultasi = ? ORDER BY d.id_detail", (k["id_konsultasi"],))]
        teratas = conn.execute(
            "SELECT p.nama_produk, h.nilai_cf, h.kategori FROM hasil_konsultasi h "
            "JOIN produk p ON p.id_produk = h.id_produk "
            "WHERE h.id_konsultasi = ? ORDER BY h.id_hasil LIMIT 1",
            (k["id_konsultasi"],)).fetchone()
        daftar.append({"id": k["id_konsultasi"], "tanggal": k["tanggal"],
                       "kebutuhan": kebutuhan, "teratas": teratas})
    return daftar


# ---------------------------------------------------------------------------
# Aplikasi
# ---------------------------------------------------------------------------

def create_app(config=None):
    """Membuat dan mengonfigurasi aplikasi Flask."""
    app = Flask(__name__)
    app.config.update(
        # Kunci rahasia hanya dari variabel lingkungan; tanpa itu dibuat acak (pengembangan).
        SECRET_KEY=os.environ.get("ASK_SOTERIA_SECRET") or secrets.token_hex(32),
        # Alamat publik opsional untuk tautan di email (mis. https://soteria.contoh.id).
        URL_DASAR=os.environ.get("ASK_SOTERIA_URL", "").strip(),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if config:
        app.config.update(config)
    db.init_app(app)

    app.add_template_filter(format_cf, "cf")
    app.add_template_filter(format_persen, "persen")
    app.add_template_filter(format_tanggal, "tanggal")
    app.jinja_env.globals["csrf_token"] = token_csrf
    app.before_request(periksa_csrf)
    app.before_request(muat_identitas)

    @app.context_processor
    def data_umum():
        return {
            "versi": VERSI,
            "peringatan_penuh": PERINGATAN_PENUH,
            "peringatan_singkat": PERINGATAN_SINGKAT,
            "member": g.get("member"),
            "tamu": g.get("tamu"),
            "admin": g.get("admin"),
            "sisa_tamu": sisa_percobaan_tamu(),
            "batas_tamu": BATAS_TAMU,
        }

    def halaman_batas_tamu():
        return render_template("batas_tamu.html"), 403

    @app.errorhandler(404)
    def tidak_ditemukan(_galat):
        return render_template("404.html"), 404

    @app.errorhandler(403)
    def ditolak(_galat):
        return render_template("403.html"), 403

    @app.get("/")
    def beranda():
        return render_template("index.html")

    def tampilkan_form(kebutuhan, terpilih=None, galat=None, status=200):
        return render_template(
            "konsultasi.html", kebutuhan=kebutuhan, terpilih=terpilih or {},
            tingkat_form=TINGKAT_FORM, tingkat_bawaan=TINGKAT_BAWAAN, galat=galat,
        ), status

    @app.post("/tamu")
    def tamu():
        """Mulai (atau lanjutkan) sesi tamu, lalu ke halaman konsultasi (bagian 9.1.1)."""
        if g.member is None and g.tamu is None:
            conn = db.get_db()
            with conn:
                cur = conn.execute("INSERT INTO tamu (token) VALUES (?)",
                                   (secrets.token_urlsafe(32),))
            session.clear()
            session["tamu_id"] = cur.lastrowid
        return redirect(url_for("konsultasi"))

    @app.get("/konsultasi")
    @identitas_required
    def konsultasi():
        if batas_tamu_habis():
            return halaman_batas_tamu()
        return tampilkan_form(daftar_kebutuhan(db.get_db()))

    @app.post("/hasil")
    @identitas_required
    def hasil():
        """Proses konsultasi: validasi pilihan, hitung CF, simpan, lalu arahkan ke hasilnya.

        Pengalihan ke GET /hasil/<id> mencegah konsultasi tersimpan dua kali saat halaman
        hasil dimuat ulang.
        """
        if batas_tamu_habis():
            return halaman_batas_tamu()
        conn = db.get_db()
        kebutuhan = daftar_kebutuhan(conn)
        pilihan, galat = baca_pilihan(request.form, kebutuhan)
        if galat:
            # Kiriman tidak valid: tidak disimpan dan tidak mengurangi percobaan tamu.
            # Pilihan yang masih sah dicentang kembali agar pengguna tidak mengulang dari awal.
            dikirim = request.form.getlist("kebutuhan")
            terpilih = {k["kode"]: request.form.get(f"tingkat_{k['kode']}")
                        for k in kebutuhan if k["kode"] in dikirim
                        and request.form.get(f"tingkat_{k['kode']}") in TINGKAT_FORM}
            return tampilkan_form(kebutuhan, terpilih, galat, status=400)

        pilihan_cf = {kode: cf_pengguna(t) for kode, t in pilihan.items()}
        aturan, produk = muat_basis_pengetahuan(conn)
        nama_produk = {kode: p["nama_produk"] for kode, p in produk.items()}
        hasil_cf, langkah = cf.hitung_cf(pilihan_cf, aturan, nama_produk)

        try:
            id_konsultasi = simpan_konsultasi(
                conn, pilihan_cf, hasil_cf, langkah, kebutuhan, produk,
                id_pengguna=g.member["id_pengguna"] if g.member else None,
                id_tamu=g.tamu["id_tamu"] if g.member is None else None,
            )
        except BatasTamuHabis:
            return halaman_batas_tamu()
        return redirect(url_for("lihat_hasil", id_konsultasi=id_konsultasi), code=303)

    @app.get("/hasil/<int:id_konsultasi>")
    @identitas_required
    def lihat_hasil(id_konsultasi):
        conn = db.get_db()
        if cari_konsultasi_milik_pengunjung(conn, id_konsultasi) is None:
            abort(404)
        return render_template("hasil.html", adalah_tamu=g.member is None,
                               **muat_tampilan_konsultasi(conn, id_konsultasi))

    @app.get("/produk")
    @identitas_required
    def produk():
        """Daftar semua produk, termasuk produk tambahan (PPP) dan info (Herbalifeline)."""
        daftar = db.get_db().execute(
            "SELECT kode, nama_produk, bentuk, deskripsi, jenis, foto FROM produk "
            "ORDER BY CASE jenis WHEN 'rekomendasi' THEN 0 WHEN 'tambahan' THEN 1 ELSE 2 END, "
            "kode").fetchall()
        return render_template("produk.html", daftar=daftar, kode_f1=KODE_F1,
                               info_rasa_f1=INFO_RASA_F1,
                               peringatan_produk_info=PERINGATAN_PRODUK_INFO)

    @app.get("/tentang")
    def tentang():
        return render_template("tentang.html")

    # ---------------- Akun member (bagian 9.1.2) ----------------

    @app.route("/daftar", methods=["GET", "POST"])
    def daftar():
        if request.method == "GET":
            return render_template("daftar.html", isian={}, galat={},
                                   teks_persetujuan=TEKS_PERSETUJUAN)
        conn = db.get_db()
        data, galat = periksa_pendaftaran(conn, request.form)
        if not galat:
            try:
                with conn:
                    cur = conn.execute(
                        "INSERT INTO pengguna (username, email, no_telp, password_hash, "
                        "nama_tampilan, setuju_pada) "
                        "VALUES (?, ?, ?, ?, ?, datetime('now','localtime'))",
                        (data["username"], data["email"], data["no_telp"],
                         generate_password_hash(data["password"]), data["nama_tampilan"]))
            except sqlite3.IntegrityError:
                # Username atau email terpakai di antara pemeriksaan dan penyimpanan.
                galat["username"] = "Username atau email sudah terdaftar."
            else:
                mulai_sesi_member(cur.lastrowid)
                flash("Pendaftaran berhasil. Selamat datang di Ask Soteria.", "berhasil")
                return redirect(url_for("konsultasi"))
        # Kata sandi tidak pernah dikirim balik ke form.
        isian = {k: request.form.get(k, "") for k in ("username", "email", "no_telp",
                                                      "nama_tampilan")}
        isian["setuju"] = request.form.get("setuju") == "ya"
        return render_template("daftar.html", isian=isian, galat=galat,
                               teks_persetujuan=TEKS_PERSETUJUAN), 400

    @app.route("/masuk", methods=["GET", "POST"])
    def masuk():
        if request.method == "GET":
            return render_template("masuk.html", identitas="", galat=None)
        identitas = request.form.get("identitas", "").strip()
        sandi = request.form.get("password", "")
        akun = db.get_db().execute(
            "SELECT id_pengguna, password_hash FROM pengguna "
            "WHERE lower(username) = lower(?) OR email = lower(?)",
            (identitas, identitas)).fetchone()
        # Hash samaran diperiksa juga bila akun tidak ada, agar lama respons tidak
        # membocorkan username atau email mana yang terdaftar.
        hash_cek = akun["password_hash"] if akun else HASH_SAMARAN
        if check_password_hash(hash_cek, sandi) and akun:
            mulai_sesi_member(akun["id_pengguna"])
            flash("Anda berhasil masuk.", "berhasil")
            return redirect(url_for("konsultasi"))
        # Pesan sama untuk username tidak ada maupun kata sandi salah.
        return render_template("masuk.html", identitas=identitas,
                               galat=PESAN_LOGIN_GAGAL), 401

    @app.route("/lupa-sandi", methods=["GET", "POST"])
    def lupa_sandi():
        """Meminta tautan reset. Respons sama persis untuk email terdaftar maupun tidak."""
        if request.method == "GET":
            return render_template("lupa_sandi.html", email="", galat=None, terkirim=False)
        email = request.form.get("email", "").strip().lower()
        if len(email) > PANJANG_MAKS_EMAIL or not POLA_EMAIL.fullmatch(email):
            return render_template("lupa_sandi.html", email=email, terkirim=False,
                                   galat="Masukkan alamat email yang valid."), 400
        akun = db.get_db().execute(
            "SELECT id_pengguna, username, email, password_hash FROM pengguna WHERE email = ?",
            (email,)).fetchone()
        if akun is not None:
            tautan = tautan_mutlak("reset_sandi", token=buat_token_reset(akun))
            mailer.kirim_email(akun["email"], SUBJEK_RESET,
                               isi_email_reset(akun["username"], tautan))
        # Isian email tidak ditampilkan kembali agar halaman benar-benar identik.
        return render_template("lupa_sandi.html", email="", galat=None, terkirim=True,
                               pesan=PESAN_LUPA_TERKIRIM)

    @app.route("/reset/<token>", methods=["GET", "POST"])
    def reset_sandi(token):
        conn = db.get_db()
        akun = baca_token_reset(conn, token)
        if akun is None:
            return render_template("reset_sandi.html", valid=False,
                                   galat=PESAN_TAUTAN_TIDAK_VALID), 400
        if request.method == "GET":
            return render_template("reset_sandi.html", valid=True, galat=None, token=token)
        pesan = periksa_sandi(request.form.get("password", ""),
                              request.form.get("konfirmasi", ""))
        if pesan:
            return render_template("reset_sandi.html", valid=True, galat=pesan,
                                   token=token), 400
        with conn:
            conn.execute("UPDATE pengguna SET password_hash = ? WHERE id_pengguna = ?",
                         (generate_password_hash(request.form["password"]),
                          akun["id_pengguna"]))
        session.clear()
        flash("Kata sandi berhasil diubah. Silakan masuk dengan kata sandi baru.", "berhasil")
        return redirect(url_for("masuk"))

    @app.post("/keluar")
    @member_required
    def keluar():
        session.clear()
        flash("Anda telah keluar.", "berhasil")
        return redirect(url_for("beranda"))

    # ---------------- Admin (bagian 9.2) ----------------

    @app.route("/admin/login", methods=["GET", "POST"])
    def admin_login():
        if request.method == "GET":
            return render_template("admin/login.html", username="", galat=None)
        username = request.form.get("username", "").strip()
        sandi = request.form.get("password", "")
        akun = db.get_db().execute(
            "SELECT id_admin, password_hash FROM admin WHERE lower(username) = lower(?)",
            (username,)).fetchone()
        hash_cek = akun["password_hash"] if akun else HASH_SAMARAN
        if check_password_hash(hash_cek, sandi) and akun:
            session.clear()
            session["admin_id"] = akun["id_admin"]
            flash("Anda masuk sebagai admin.", "berhasil")
            return redirect(url_for("admin_dashboard"))
        return render_template("admin/login.html", username=username,
                               galat=PESAN_LOGIN_GAGAL), 401

    @app.post("/admin/logout")
    @admin_required
    def admin_logout():
        session.clear()
        flash("Anda telah keluar dari halaman admin.", "berhasil")
        return redirect(url_for("admin_login"))

    @app.get("/admin")
    @admin_required
    def admin_dashboard():
        conn = db.get_db()
        jumlah = {}
        # Nama tabel dari daftar tetap ini, bukan dari input pengguna.
        for kunci, tabel in (("produk", "produk"), ("kebutuhan", "kebutuhan"),
                             ("aturan", "aturan"), ("konsultasi", "konsultasi"),
                             ("member", "pengguna")):
            jumlah[kunci] = conn.execute(f"SELECT COUNT(*) FROM {tabel}").fetchone()[0]
        return render_template("admin/dashboard.html", jumlah=jumlah)

    @app.get("/riwayat")
    @member_required
    def riwayat():
        daftar_k = daftar_riwayat_member(db.get_db(), g.member["id_pengguna"])
        return render_template("riwayat.html", daftar=daftar_k, detail=None)

    @app.get("/riwayat/<int:id_konsultasi>")
    @member_required
    def riwayat_detail(id_konsultasi):
        conn = db.get_db()
        # Kepemilikan: id dari URL harus cocok dengan id_pengguna di sesi.
        konsul = conn.execute(
            "SELECT id_konsultasi, tanggal FROM konsultasi "
            "WHERE id_konsultasi = ? AND id_pengguna = ?",
            (id_konsultasi, g.member["id_pengguna"])).fetchone()
        if konsul is None:
            abort(404)
        return render_template("riwayat.html", daftar=None, detail=konsul,
                               **muat_tampilan_konsultasi(conn, id_konsultasi))

    return app


if __name__ == "__main__":
    # debug hanya aktif bila ASK_SOTERIA_DEBUG=1 (pengembangan di komputer sendiri).
    debug = os.environ.get("ASK_SOTERIA_DEBUG") == "1"
    create_app().run(host="127.0.0.1", port=5000, debug=debug)
