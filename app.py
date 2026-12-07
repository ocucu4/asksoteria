"""Ask Soteria: aplikasi web sistem pakar rekomendasi produk nutrisi (Certainty Factor)."""

import hmac
import json
import math
import os
import re
import secrets
import sqlite3
from datetime import date
from functools import wraps
from pathlib import Path

from flask import (Flask, abort, current_app, flash, g, redirect, render_template, request,
                   session, url_for)
from itsdangerous import BadSignature, URLSafeTimedSerializer
from werkzeug.middleware.proxy_fix import ProxyFix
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
# Urutan menaik (kecil -> besar) agar segmen tampil "Sedikit butuh | Butuh | Sangat butuh".
TINGKAT_FORM = {
    "sedikit": "Sedikit butuh",
    "butuh": "Butuh",
    "sangat": "Sangat butuh",
}
TINGKAT_BAWAAN = "butuh"

# Syarat kotak "Tambahan opsional" PPP (bagian 5).
KODE_F1 = "P01"
KODE_PPP = "P07"
KEBUTUHAN_PEMICU_PPP = {"K01", "K02", "K03"}
BATAS_TAMPIL_HASIL = 5  # Jumlah produk teratas yang ditampilkan ke pengguna/member.
THRESHOLD_CF_MINIMUM = 0.5  # CF gabungan minimum agar produk ikut ditampilkan ke pengguna/member.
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

# Halaman admin (bagian 9.2 dan 9.4).
PESAN_TERSIMPAN = "Berhasil disimpan."
JENIS_PRODUK = {
    "rekomendasi": "Dihitung dalam rekomendasi",
    "tambahan": "Tambahan opsional (tidak dihitung)",
    "info": "Informasi saja (tidak dihitung)",
}
PANJANG_MAKS = {"nama_produk": 100, "bentuk": 50, "deskripsi": 500, "nama_kebutuhan": 80}
# Pilihan penilaian di form aturan: nilai form -> (label, CF pakar). "lain" membuka kolom angka.
PILIHAN_PENILAIAN = {f"{nilai}": (label, nilai) for label, nilai in cf.PENILAIAN_PAKAR.items()}
PESAN_RENTANG_CF = "Nilai harus lebih dari 0 dan paling besar 1."
POLA_FOTO = re.compile(r"[A-Za-z0-9_.-]+\.(?:jpg|jpeg|png|webp)", re.IGNORECASE)
FOLDER_FOTO = BASE_DIR / "static" / "img"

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


def format_tanggal_singkat(teks):
    """'2026-11-11 14:03:22' -> '11 November 2026' (tanpa jam)."""
    return format_tanggal(teks).split(",")[0]


def seri_konsultasi_bulanan(conn, n_bulan=6, hari_ini=None):
    """Jumlah konsultasi per bulan untuk n_bulan terakhir (termasuk bulan ini).

    Mengembalikan daftar titik berurutan dari paling lama ke terbaru, masing-masing
    {"label": "Nov 2026", "semua": x, "member": y, "tamu": z}. Bulan tanpa data diisi nol.
    """
    hari_ini = hari_ini or date.today()
    bulan_list = []
    tahun, bulan = hari_ini.year, hari_ini.month
    for _ in range(max(1, n_bulan)):
        bulan_list.append((tahun, bulan))
        bulan -= 1
        if bulan == 0:
            bulan, tahun = 12, tahun - 1
    bulan_list.reverse()
    awal = f"{bulan_list[0][0]:04d}-{bulan_list[0][1]:02d}-01 00:00:00"
    baris = conn.execute(
        "SELECT strftime('%Y-%m', tanggal) AS ym, "
        "SUM(CASE WHEN id_pengguna IS NOT NULL THEN 1 ELSE 0 END) AS member, "
        "SUM(CASE WHEN id_tamu IS NOT NULL THEN 1 ELSE 0 END) AS tamu, "
        "COUNT(*) AS semua "
        "FROM konsultasi WHERE tanggal >= ? GROUP BY ym", (awal,)).fetchall()
    peta = {r["ym"]: r for r in baris}
    seri = []
    for tahun, bulan in bulan_list:
        r = peta.get(f"{tahun:04d}-{bulan:02d}")
        seri.append({
            "label": f"{NAMA_BULAN[bulan - 1][:3]} {tahun}",
            "semua": r["semua"] if r else 0,
            "member": r["member"] if r else 0,
            "tamu": r["tamu"] if r else 0,
        })
    return seri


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


def periksa_edit_profil(conn, form, id_pengguna):
    """Memvalidasi perubahan profil member (email, telepon, nama tampilan).

    Username tidak bisa diubah (menjadi identitas masuk). Mengembalikan (data, galat).
    """
    galat = {}
    email = form.get("email", "").strip().lower()
    telepon = form.get("no_telp", "").strip()
    nama = form.get("nama_tampilan", "").strip()

    if len(email) > PANJANG_MAKS_EMAIL or not POLA_EMAIL.fullmatch(email):
        galat["email"] = "Format email tidak valid. Contoh: nama@contoh.com"
    elif conn.execute("SELECT 1 FROM pengguna WHERE email = ? AND id_pengguna != ?",
                      (email, id_pengguna)).fetchone():
        galat["email"] = "Email sudah terdaftar."

    no_telp = normalisasi_telepon(telepon)
    if no_telp is None:
        galat["no_telp"] = ("Nomor telepon tidak valid. Tulis dengan awalan 08, +62, atau 62, "
                            "berisi 10-14 angka.")

    if len(nama) > PANJANG_MAKS_NAMA:
        galat["nama_tampilan"] = f"Nama tampilan paling banyak {PANJANG_MAKS_NAMA} karakter."

    data = {"email": email, "no_telp": no_telp, "nama_tampilan": nama or None}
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


def muat_tampilan_konsultasi(conn, id_konsultasi, batas=None):
    """Menyusun data halaman hasil dari data tersimpan (bagian 9.3), apa adanya.

    Dipakai oleh /hasil/<id> dan /riwayat/<id>. Tidak menghitung ulang CF, sehingga
    perubahan aturan oleh admin tidak mengubah hasil konsultasi yang sudah lalu.

    batas membatasi jumlah kartu produk yang ditampilkan ke pengguna/member: produk dengan CF
    gabungan di bawah THRESHOLD_CF_MINIMUM dibuang, sisanya diurutkan menurut CF gabungan (turun)
    lalu dipotong n teratas. Hanya memengaruhi URUTAN & JUMLAH yang DITAMPILKAN; perhitungan CF
    dan data tersimpan tidak berubah. batas None (mis. tampilan admin) menampilkan semua apa
    adanya (urutan tersimpan).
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

    # Untuk tampilan pengguna/member: buang produk di bawah ambang CF, urutkan menurut CF
    # gabungan (turun), lalu ambil n teratas. Tidak mengubah perhitungan maupun data tersimpan.
    if batas is not None:
        kartu = [k for k in kartu if k["cf"] >= THRESHOLD_CF_MINIMUM]
        kartu = sorted(kartu, key=lambda k: -k["cf"])[:batas]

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
    return ringkas_konsultasi(conn, conn.execute(
        "SELECT id_konsultasi, tanggal FROM konsultasi WHERE id_pengguna = ? "
        "ORDER BY tanggal DESC, id_konsultasi DESC", (id_pengguna,)).fetchall())


def daftar_riwayat_admin(conn, batas=50):
    """Konsultasi terakhir dari semua pengguna; pemilik berisi username member atau None (tamu)."""
    return ringkas_konsultasi(conn, conn.execute(
        "SELECT k.id_konsultasi, k.tanggal, p.username FROM konsultasi k "
        "LEFT JOIN pengguna p ON p.id_pengguna = k.id_pengguna "
        "ORDER BY k.tanggal DESC, k.id_konsultasi DESC LIMIT ?", (batas,)).fetchall())


def ringkas_konsultasi(conn, baris_konsultasi):
    """Melengkapi tiap konsultasi dengan nama kebutuhan yang dipilih dan produk teratasnya."""
    daftar = []
    for k in baris_konsultasi:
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
                       "kebutuhan": kebutuhan, "teratas": teratas,
                       "pemilik": k["username"] if "username" in k.keys() else None})
    return daftar


def tingkat_cocok(cf_pakar):
    """Label tingkat kecocokan versi pemilik toko untuk satu aturan (tanpa persen).

    Dipakai di halaman Detail Produk (khusus member): penilaian pakar per tujuan dari
    basis aturan, bukan skor hasil konsultasi. >=0.8 "Sangat sesuai", >=0.5 "Sesuai",
    selain itu "Kurang sesuai". Mengembalikan (label, kelas-css).
    """
    if cf_pakar >= 0.8:
        return ("Sangat sesuai", "sangat")
    if cf_pakar >= 0.5:
        return ("Sesuai", "sesuai")
    return ("Kurang sesuai", "kurang")


# ---------------------------------------------------------------------------
# Admin: produk dan kebutuhan
# ---------------------------------------------------------------------------

def kode_berikutnya(conn, tabel, awalan):
    """Kode otomatis berikutnya, mis. K09 setelah K08 (bagian 6.1).

    tabel hanya diisi konstanta 'produk' atau 'kebutuhan' dari kode ini, bukan dari input.
    """
    angka = []
    for (kode,) in conn.execute(f"SELECT kode FROM {tabel}"):
        m = re.fullmatch(re.escape(awalan) + r"(\d+)", kode)
        if m:
            angka.append(int(m.group(1)))
    return f"{awalan}{max(angka, default=0) + 1:02d}"


def periksa_teks(form, nama, label, galat, wajib=True):
    """Membaca isian teks, memeriksa wajib dan panjang maksimal, mencatat galat bila ada."""
    nilai = " ".join(form.get(nama, "").split()) if nama != "deskripsi" else form.get(nama, "").strip()
    if wajib and not nilai:
        galat[nama] = f"{label} wajib diisi."
    elif len(nilai) > PANJANG_MAKS[nama]:
        galat[nama] = f"{label} paling banyak {PANJANG_MAKS[nama]} karakter."
    return nilai


def periksa_produk(conn, form, id_produk=None):
    """Validasi form produk di server. Mengembalikan (data, galat)."""
    galat = {}
    data = {
        "nama_produk": periksa_teks(form, "nama_produk", "Nama produk", galat),
        "bentuk": periksa_teks(form, "bentuk", "Bentuk", galat),
        "deskripsi": periksa_teks(form, "deskripsi", "Deskripsi", galat),
        "jenis": form.get("jenis", ""),
        "foto": form.get("foto", "").strip() or None,
    }
    if data["jenis"] not in JENIS_PRODUK:
        galat["jenis"] = "Pilih salah satu jenis produk."
    elif id_produk is not None and data["jenis"] != "rekomendasi":
        dipakai = conn.execute("SELECT COUNT(*) FROM aturan WHERE id_produk = ?",
                               (id_produk,)).fetchone()[0]
        if dipakai:
            galat["jenis"] = (f"Produk ini masih dipakai di {dipakai} aturan. Hapus aturannya dulu "
                              "di halaman Aturan sebelum mengubah jenisnya.")
    if data["foto"] is not None and (not POLA_FOTO.fullmatch(data["foto"])
                                     or not (FOLDER_FOTO / data["foto"]).is_file()):
        galat["foto"] = ("Berkas foto tidak ditemukan. Taruh berkas .jpg, .png, atau .webp di "
                         "folder static/img, lalu tulis nama berkasnya saja.")
    return data, galat


def periksa_kebutuhan(conn, form, id_kebutuhan=None):
    """Validasi form kebutuhan (tujuan) di server. Mengembalikan (data, galat)."""
    galat = {}
    nama = periksa_teks(form, "nama_kebutuhan", "Nama tujuan", galat)
    if "nama_kebutuhan" not in galat and conn.execute(
            "SELECT 1 FROM kebutuhan WHERE lower(nama_kebutuhan) = lower(?) "
            "AND id_kebutuhan IS NOT ?", (nama, id_kebutuhan)).fetchone():
        galat["nama_kebutuhan"] = "Tujuan dengan nama ini sudah ada."
    return {"nama_kebutuhan": nama}, galat


def label_penilaian(cf_pakar):
    """0.8 -> 'Cocok sekali'; nilai di luar tiga tingkat -> 'Angka lain'."""
    for label, nilai in cf.PENILAIAN_PAKAR.items():
        if abs(nilai - cf_pakar) < 1e-9:
            return label
    return "Angka lain"


def periksa_aturan(conn, form, id_aturan=None):
    """Validasi form aturan di server (bagian 9.4). Mengembalikan (data, galat).

    - tujuan harus ada; produk harus ada dan berjenis 'rekomendasi'
    - CF pakar dari tiga tingkat penilaian, atau "Angka lain" dengan 0 < nilai <= 1
    - pasangan tujuan-produk tidak boleh ganda
    """
    galat = {}
    id_k = ambil_id(form.get("id_kebutuhan"))
    id_p = ambil_id(form.get("id_produk"))
    if id_k is None or conn.execute("SELECT 1 FROM kebutuhan WHERE id_kebutuhan = ?",
                                    (id_k,)).fetchone() is None:
        galat["id_kebutuhan"] = "Pilih tujuan."
    produk = conn.execute("SELECT jenis FROM produk WHERE id_produk = ?",
                          (id_p,)).fetchone() if id_p is not None else None
    if produk is None or produk["jenis"] != "rekomendasi":
        galat["id_produk"] = "Pilih produk dari daftar (hanya produk yang dihitung dalam rekomendasi)."

    penilaian = form.get("penilaian", "")
    cf_pakar = None
    if penilaian in PILIHAN_PENILAIAN:
        cf_pakar = PILIHAN_PENILAIAN[penilaian][1]
    elif penilaian == "lain":
        teks = form.get("angka_lain", "").strip().replace(",", ".")
        if not teks:
            galat["angka_lain"] = "Isi angkanya bila memilih Angka lain."
        else:
            try:
                cf_pakar = float(teks)
            except ValueError:
                cf_pakar = None
            if cf_pakar is None or not math.isfinite(cf_pakar) or not 0 < cf_pakar <= 1:
                galat["angka_lain"] = PESAN_RENTANG_CF
                cf_pakar = None
            else:
                cf_pakar = round(cf_pakar, cf.PRESISI)
    else:
        galat["penilaian"] = "Pilih salah satu penilaian."

    if "id_kebutuhan" not in galat and "id_produk" not in galat and conn.execute(
            "SELECT 1 FROM aturan WHERE id_kebutuhan = ? AND id_produk = ? AND id_aturan IS NOT ?",
            (id_k, id_p, id_aturan)).fetchone():
        galat["id_produk"] = ("Aturan untuk tujuan dan produk ini sudah ada. "
                              "Ubah aturan yang sudah ada di tabel.")
    return {"id_kebutuhan": id_k, "id_produk": id_p, "cf_pakar": cf_pakar}, galat


def ambil_id(nilai):
    """Mengubah id dari form/URL menjadi int, atau None bila kosong atau tidak sah."""
    try:
        return int(nilai) if nilai not in (None, "") else None
    except (TypeError, ValueError):
        return None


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
        # Cookie sesi hanya lewat HTTPS; diaktifkan di server (ASK_SOTERIA_SECURE=1),
        # dibiarkan mati saat pengembangan agar http://127.0.0.1 tetap bisa login.
        SESSION_COOKIE_SECURE=os.environ.get("ASK_SOTERIA_SECURE") == "1",
    )
    if config:
        app.config.update(config)
    # Di belakang reverse proxy (mis. PythonAnywhere): percayai satu lapis header
    # X-Forwarded-* agar deteksi HTTPS dan tautan absolut benar. Hanya bila diminta
    # lewat ASK_SOTERIA_PROXY=1, supaya tidak memercayai header palsu saat lokal.
    if os.environ.get("ASK_SOTERIA_PROXY") == "1":
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    db.init_app(app)

    app.add_template_filter(format_cf, "cf")
    app.add_template_filter(format_persen, "persen")
    app.add_template_filter(format_tanggal, "tanggal")
    app.add_template_filter(format_tanggal_singkat, "tanggal_singkat")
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

    @app.errorhandler(500)
    def galat_server(_galat):
        return render_template("500.html"), 500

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
                               **muat_tampilan_konsultasi(conn, id_konsultasi,
                                                          batas=BATAS_TAMPIL_HASIL))

    @app.get("/produk")
    def produk():
        """Daftar semua produk, termasuk produk tambahan (PPP) dan info (Herbalifeline).

        Halaman publik (bagian 9.5 langkah 6): pengunjung tanpa identitas boleh melihat
        katalog produk tanpa harus masuk atau memulai sesi tamu.
        """
        daftar = db.get_db().execute(
            "SELECT kode, nama_produk, bentuk, deskripsi, jenis, foto FROM produk "
            "ORDER BY CASE jenis WHEN 'rekomendasi' THEN 0 WHEN 'tambahan' THEN 1 ELSE 2 END, "
            "kode").fetchall()
        return render_template("produk.html", daftar=daftar, kode_f1=KODE_F1,
                               info_rasa_f1=INFO_RASA_F1,
                               peringatan_produk_info=PERINGATAN_PRODUK_INFO)

    @app.get("/produk/<kode>")
    @member_required
    def detail_produk(kode):
        """Detail satu produk, KHUSUS member (tamu/publik tidak punya akses).

        Menampilkan foto, deskripsi, dan tujuan hidup sehat yang cocok dengan produk
        ini (dari basis aturan). Tanpa skor persen agar tidak menyesatkan di luar
        konteks konsultasi; kecocokan sesungguhnya muncul dari hasil konsultasi.
        """
        conn = db.get_db()
        p = conn.execute(
            "SELECT kode, nama_produk, bentuk, deskripsi, jenis, foto "
            "FROM produk WHERE kode = ?", (kode,)).fetchone()
        if p is None:
            abort(404)
        baris = conn.execute(
            "SELECT k.nama_kebutuhan, a.cf_pakar FROM aturan a "
            "JOIN kebutuhan k ON k.id_kebutuhan = a.id_kebutuhan "
            "JOIN produk pr ON pr.id_produk = a.id_produk "
            "WHERE pr.kode = ? ORDER BY a.cf_pakar DESC, k.kode", (kode,)).fetchall()
        tujuan = []
        for r in baris:
            label, kelas = tingkat_cocok(r["cf_pakar"])
            tujuan.append({"nama": r["nama_kebutuhan"], "label": label, "kelas": kelas})
        return render_template("detail_produk.html", p=p, tujuan=tujuan,
                               kode_f1=KODE_F1, info_rasa_f1=INFO_RASA_F1,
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
            return redirect(url_for("beranda"))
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

    # ---------------- Profil & Pengaturan member (bagian 9.1.2) ----------------

    def _baca_profil(conn):
        """Data akun member yang sedang masuk untuk halaman profil."""
        return conn.execute(
            "SELECT username, email, no_telp, nama_tampilan, dibuat FROM pengguna "
            "WHERE id_pengguna = ?", (g.member["id_pengguna"],)).fetchone()

    @app.get("/profil")
    @member_required
    def profil():
        return render_template("profil.html", akun=_baca_profil(db.get_db()),
                               isian={}, galat={})

    @app.post("/profil")
    @member_required
    def simpan_profil():
        conn = db.get_db()
        data, galat = periksa_edit_profil(conn, request.form, g.member["id_pengguna"])
        if not galat:
            try:
                with conn:
                    conn.execute(
                        "UPDATE pengguna SET email = ?, no_telp = ?, nama_tampilan = ? "
                        "WHERE id_pengguna = ?",
                        (data["email"], data["no_telp"], data["nama_tampilan"],
                         g.member["id_pengguna"]))
            except sqlite3.IntegrityError:
                # Email terpakai di antara pemeriksaan dan penyimpanan.
                galat["email"] = "Email sudah terdaftar."
            else:
                flash("Profil berhasil diperbarui.", "berhasil")
                return redirect(url_for("profil"))
        isian = {k: request.form.get(k, "") for k in ("email", "no_telp", "nama_tampilan")}
        return render_template("profil.html", akun=_baca_profil(conn),
                               isian=isian, galat=galat), 400

    @app.post("/profil/sandi")
    @member_required
    def ganti_sandi():
        conn = db.get_db()
        hash_lama = conn.execute(
            "SELECT password_hash FROM pengguna WHERE id_pengguna = ?",
            (g.member["id_pengguna"],)).fetchone()["password_hash"]
        if not check_password_hash(hash_lama, request.form.get("sandi_lama", "")):
            flash("Kata sandi saat ini salah.", "galat")
            return redirect(url_for("profil"))
        pesan = periksa_sandi(request.form.get("password", ""),
                              request.form.get("konfirmasi", ""))
        if pesan:
            flash(pesan, "galat")
            return redirect(url_for("profil"))
        with conn:
            conn.execute("UPDATE pengguna SET password_hash = ? WHERE id_pengguna = ?",
                         (generate_password_hash(request.form["password"]),
                          g.member["id_pengguna"]))
        flash("Kata sandi berhasil diubah.", "berhasil")
        return redirect(url_for("profil"))

    @app.post("/profil/hapus")
    @member_required
    def hapus_akun():
        conn = db.get_db()
        hash_akun = conn.execute(
            "SELECT password_hash FROM pengguna WHERE id_pengguna = ?",
            (g.member["id_pengguna"],)).fetchone()["password_hash"]
        if not check_password_hash(hash_akun, request.form.get("password", "")):
            flash("Kata sandi salah. Akun tidak dihapus.", "galat")
            return redirect(url_for("profil"))
        # Penghapusan pengguna meng-cascade ke konsultasi dan seluruh rinciannya
        # (ON DELETE CASCADE), sehingga tidak ada data kesehatan yang tertinggal.
        with conn:
            conn.execute("DELETE FROM pengguna WHERE id_pengguna = ?",
                         (g.member["id_pengguna"],))
        session.clear()
        flash("Akun Anda beserta seluruh riwayat konsultasi telah dihapus permanen.",
              "berhasil")
        return redirect(url_for("beranda"))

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
        grafik = seri_konsultasi_bulanan(conn)
        return render_template("admin/dashboard.html", jumlah=jumlah, grafik=grafik,
                               grafik_json=json.dumps(grafik, ensure_ascii=False),
                               tab_aktif="admin_dashboard")

    @app.route("/admin/produk", methods=["GET", "POST"])
    @admin_required
    def admin_produk():
        """Daftar, tambah, dan ubah produk. Produk tidak dihapus (bagian 9.2)."""
        conn = db.get_db()

        def tampilkan(isian, galat, id_ubah=None, status=200):
            daftar = conn.execute(
                "SELECT p.*, (SELECT COUNT(*) FROM aturan a WHERE a.id_produk = p.id_produk) "
                "AS jumlah_aturan FROM produk p ORDER BY p.kode").fetchall()
            return render_template("admin/produk.html", daftar=daftar, isian=isian, galat=galat,
                                   id_ubah=id_ubah, jenis_produk=JENIS_PRODUK,
                                   tab_aktif="admin_produk"), status

        if request.method == "GET":
            id_ubah = ambil_id(request.args.get("ubah"))
            if id_ubah is None:
                return tampilkan({"jenis": "rekomendasi"}, {})
            baris = conn.execute("SELECT * FROM produk WHERE id_produk = ?", (id_ubah,)).fetchone()
            if baris is None:
                abort(404)
            return tampilkan(dict(baris), {}, id_ubah)

        id_ubah = ambil_id(request.form.get("id_produk"))
        if id_ubah is not None and conn.execute(
                "SELECT 1 FROM produk WHERE id_produk = ?", (id_ubah,)).fetchone() is None:
            abort(404)
        data, galat = periksa_produk(conn, request.form, id_ubah)
        if galat:
            return tampilkan({**data, "foto": request.form.get("foto", "")}, galat, id_ubah, 400)
        with conn:
            if id_ubah is None:
                conn.execute(
                    "INSERT INTO produk (kode, nama_produk, bentuk, deskripsi, jenis, foto) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (kode_berikutnya(conn, "produk", "P"), data["nama_produk"], data["bentuk"],
                     data["deskripsi"], data["jenis"], data["foto"]))
            else:
                conn.execute(
                    "UPDATE produk SET nama_produk = ?, bentuk = ?, deskripsi = ?, jenis = ?, "
                    "foto = ? WHERE id_produk = ?",
                    (data["nama_produk"], data["bentuk"], data["deskripsi"], data["jenis"],
                     data["foto"], id_ubah))
        flash(PESAN_TERSIMPAN, "berhasil")
        return redirect(url_for("admin_produk"))

    @app.route("/admin/kebutuhan", methods=["GET", "POST"])
    @admin_required
    def admin_kebutuhan():
        """Daftar, tambah, dan ubah kebutuhan (tujuan). Kode baru dibuat otomatis."""
        conn = db.get_db()

        def tampilkan(isian, galat, id_ubah=None, status=200):
            daftar = conn.execute(
                "SELECT k.*, (SELECT COUNT(*) FROM aturan a WHERE a.id_kebutuhan = k.id_kebutuhan) "
                "AS jumlah_aturan FROM kebutuhan k ORDER BY k.kode").fetchall()
            return render_template("admin/kebutuhan.html", daftar=daftar, isian=isian,
                                   galat=galat, id_ubah=id_ubah,
                                   tab_aktif="admin_kebutuhan"), status

        if request.method == "GET":
            id_ubah = ambil_id(request.args.get("ubah"))
            if id_ubah is None:
                return tampilkan({}, {})
            baris = conn.execute("SELECT * FROM kebutuhan WHERE id_kebutuhan = ?",
                                 (id_ubah,)).fetchone()
            if baris is None:
                abort(404)
            return tampilkan(dict(baris), {}, id_ubah)

        id_ubah = ambil_id(request.form.get("id_kebutuhan"))
        if id_ubah is not None and conn.execute(
                "SELECT 1 FROM kebutuhan WHERE id_kebutuhan = ?", (id_ubah,)).fetchone() is None:
            abort(404)
        data, galat = periksa_kebutuhan(conn, request.form, id_ubah)
        if galat:
            return tampilkan(data, galat, id_ubah, 400)
        with conn:
            if id_ubah is None:
                conn.execute("INSERT INTO kebutuhan (kode, nama_kebutuhan) VALUES (?, ?)",
                             (kode_berikutnya(conn, "kebutuhan", "K"), data["nama_kebutuhan"]))
            else:
                conn.execute("UPDATE kebutuhan SET nama_kebutuhan = ? WHERE id_kebutuhan = ?",
                             (data["nama_kebutuhan"], id_ubah))
        flash(PESAN_TERSIMPAN, "berhasil")
        return redirect(url_for("admin_kebutuhan"))

    @app.route("/admin/aturan", methods=["GET", "POST"])
    @admin_required
    def admin_aturan():
        """Daftar, tambah, ubah, dan hapus aturan beserta CF pakar (bagian 9.4)."""
        conn = db.get_db()

        def tampilkan(isian, galat, id_ubah=None, status=200):
            daftar = conn.execute(
                "SELECT a.id_aturan, a.cf_pakar, k.kode AS kode_k, k.nama_kebutuhan, "
                "p.kode AS kode_p, p.nama_produk, p.jenis "
                "FROM aturan a JOIN kebutuhan k ON k.id_kebutuhan = a.id_kebutuhan "
                "JOIN produk p ON p.id_produk = a.id_produk ORDER BY k.kode, p.kode").fetchall()
            return render_template(
                "admin/aturan.html", daftar=daftar, isian=isian, galat=galat, id_ubah=id_ubah,
                kebutuhan=daftar_kebutuhan(conn),
                produk=conn.execute("SELECT id_produk, kode, nama_produk FROM produk "
                                    "WHERE jenis = 'rekomendasi' ORDER BY kode").fetchall(),
                pilihan_penilaian=PILIHAN_PENILAIAN, label_penilaian=label_penilaian,
                tab_aktif="admin_aturan"), status

        if request.method == "GET":
            id_ubah = ambil_id(request.args.get("ubah"))
            if id_ubah is None:
                return tampilkan({"penilaian": ""}, {})
            baris = conn.execute("SELECT * FROM aturan WHERE id_aturan = ?",
                                 (id_ubah,)).fetchone()
            if baris is None:
                abort(404)
            kunci = next((k for k, (_, v) in PILIHAN_PENILAIAN.items()
                          if abs(v - baris["cf_pakar"]) < 1e-9), "lain")
            isian = {"id_kebutuhan": baris["id_kebutuhan"], "id_produk": baris["id_produk"],
                     "penilaian": kunci,
                     "angka_lain": format_cf(baris["cf_pakar"]) if kunci == "lain" else ""}
            return tampilkan(isian, {}, id_ubah)

        id_aturan = ambil_id(request.form.get("id_aturan"))
        if id_aturan is not None and conn.execute(
                "SELECT 1 FROM aturan WHERE id_aturan = ?", (id_aturan,)).fetchone() is None:
            abort(404)

        if request.form.get("aksi") == "hapus":
            if id_aturan is None:
                abort(404)
            with conn:
                conn.execute("DELETE FROM aturan WHERE id_aturan = ?", (id_aturan,))
            flash("Aturan berhasil dihapus.", "berhasil")
            return redirect(url_for("admin_aturan"))

        data, galat = periksa_aturan(conn, request.form, id_aturan)
        if galat:
            isian = {"id_kebutuhan": data["id_kebutuhan"], "id_produk": data["id_produk"],
                     "penilaian": request.form.get("penilaian", ""),
                     "angka_lain": request.form.get("angka_lain", "")}
            return tampilkan(isian, galat, id_aturan, 400)
        with conn:
            if id_aturan is None:
                conn.execute("INSERT INTO aturan (id_kebutuhan, id_produk, cf_pakar) "
                             "VALUES (?, ?, ?)",
                             (data["id_kebutuhan"], data["id_produk"], data["cf_pakar"]))
            else:
                conn.execute("UPDATE aturan SET id_kebutuhan = ?, id_produk = ?, cf_pakar = ? "
                             "WHERE id_aturan = ?",
                             (data["id_kebutuhan"], data["id_produk"], data["cf_pakar"],
                              id_aturan))
        flash(PESAN_TERSIMPAN, "berhasil")
        return redirect(url_for("admin_aturan"))

    @app.get("/admin/riwayat")
    @admin_required
    def admin_riwayat():
        """50 konsultasi terakhir dari semua pengguna; ?id=<n> menampilkan detailnya."""
        conn = db.get_db()
        if "id" in request.args:
            id_konsultasi = ambil_id(request.args.get("id"))
            konsul = conn.execute(
                "SELECT k.id_konsultasi, k.tanggal, p.username FROM konsultasi k "
                "LEFT JOIN pengguna p ON p.id_pengguna = k.id_pengguna "
                "WHERE k.id_konsultasi = ?", (id_konsultasi,)).fetchone() \
                if id_konsultasi is not None else None
            if konsul is None:
                abort(404)
            return render_template("admin/riwayat.html", daftar=None, detail=konsul,
                                   judul_pilihan="Pilihan pelanggan", tab_aktif="admin_riwayat",
                                   **muat_tampilan_konsultasi(conn, id_konsultasi))
        return render_template("admin/riwayat.html", daftar=daftar_riwayat_admin(conn),
                               detail=None, tab_aktif="admin_riwayat")

    @app.get("/admin/member")
    @admin_required
    def admin_member():
        """Daftar member (hanya baca). Kata sandi tidak pernah ditampilkan."""
        daftar = db.get_db().execute(
            "SELECT p.id_pengguna, p.username, p.nama_tampilan, p.email, p.no_telp, p.dibuat, "
            "COUNT(k.id_konsultasi) AS jumlah_konsultasi FROM pengguna p "
            "LEFT JOIN konsultasi k ON k.id_pengguna = p.id_pengguna "
            "GROUP BY p.id_pengguna ORDER BY p.dibuat DESC, p.id_pengguna DESC").fetchall()
        return render_template("admin/member.html", daftar=daftar, tab_aktif="admin_member")

    @app.get("/admin/member/<int:id_pengguna>")
    @admin_required
    def admin_member_detail(id_pengguna):
        """Detail satu member (hanya baca) beserta riwayat konsultasinya."""
        conn = db.get_db()
        m = conn.execute(
            "SELECT p.id_pengguna, p.username, p.nama_tampilan, p.email, p.no_telp, p.dibuat, "
            "COUNT(k.id_konsultasi) AS jumlah_konsultasi FROM pengguna p "
            "LEFT JOIN konsultasi k ON k.id_pengguna = p.id_pengguna "
            "WHERE p.id_pengguna = ? GROUP BY p.id_pengguna", (id_pengguna,)).fetchone()
        if m is None:
            abort(404)
        konsultasi = ringkas_konsultasi(conn, conn.execute(
            "SELECT k.id_konsultasi, k.tanggal FROM konsultasi k "
            "WHERE k.id_pengguna = ? ORDER BY k.tanggal DESC, k.id_konsultasi DESC",
            (id_pengguna,)).fetchall())
        return render_template("admin/detail_member.html", m=m, konsultasi=konsultasi,
                               tab_aktif="admin_member")

    @app.get("/admin/profil")
    @admin_required
    def admin_profil():
        """Profil admin: ubah username atau kata sandi akun admin sendiri."""
        return render_template("admin/profil.html", akun=g.admin, isian={}, galat={},
                               tab_aktif="admin_profil")

    @app.post("/admin/profil")
    @admin_required
    def admin_profil_simpan():
        """Ubah username admin; dikonfirmasi dengan kata sandi saat ini."""
        conn = db.get_db()
        username_baru = request.form.get("username", "").strip()
        sandi = request.form.get("sandi_konfirmasi", "")
        galat = {}
        hash_akun = conn.execute(
            "SELECT password_hash FROM admin WHERE id_admin = ?",
            (g.admin["id_admin"],)).fetchone()["password_hash"]

        if not POLA_USERNAME.fullmatch(username_baru):
            galat["username"] = ("Username 4-30 karakter, hanya huruf, angka, titik, "
                                 "atau garis bawah.")
        elif conn.execute(
                "SELECT 1 FROM admin WHERE lower(username) = lower(?) AND id_admin != ?",
                (username_baru, g.admin["id_admin"])).fetchone():
            galat["username"] = "Username sudah dipakai."
        if not check_password_hash(hash_akun, sandi):
            galat["sandi_konfirmasi"] = "Kata sandi salah."

        if not galat:
            try:
                with conn:
                    conn.execute("UPDATE admin SET username = ? WHERE id_admin = ?",
                                 (username_baru, g.admin["id_admin"]))
            except sqlite3.IntegrityError:
                # Username terpakai di antara pemeriksaan dan penyimpanan.
                galat["username"] = "Username sudah dipakai."
            else:
                flash("Username admin berhasil diperbarui.", "berhasil")
                return redirect(url_for("admin_profil"))
        isian = {"username": username_baru}
        return render_template("admin/profil.html", akun=g.admin, isian=isian,
                               galat=galat, tab_aktif="admin_profil"), 400

    @app.post("/admin/profil/sandi")
    @admin_required
    def admin_profil_sandi():
        """Ubah kata sandi admin: perlu kata sandi lama, lalu kata sandi baru dua kali."""
        conn = db.get_db()
        hash_lama = conn.execute(
            "SELECT password_hash FROM admin WHERE id_admin = ?",
            (g.admin["id_admin"],)).fetchone()["password_hash"]
        if not check_password_hash(hash_lama, request.form.get("sandi_lama", "")):
            flash("Kata sandi saat ini salah.", "galat")
            return redirect(url_for("admin_profil"))
        pesan = periksa_sandi(request.form.get("password", ""),
                              request.form.get("konfirmasi", ""))
        if pesan:
            flash(pesan, "galat")
            return redirect(url_for("admin_profil"))
        with conn:
            conn.execute("UPDATE admin SET password_hash = ? WHERE id_admin = ?",
                         (generate_password_hash(request.form["password"]),
                          g.admin["id_admin"]))
        flash("Kata sandi admin berhasil diubah.", "berhasil")
        return redirect(url_for("admin_profil"))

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
                               **muat_tampilan_konsultasi(conn, id_konsultasi,
                                                          batas=BATAS_TAMPIL_HASIL))

    return app


if __name__ == "__main__":
    # debug hanya aktif bila ASK_SOTERIA_DEBUG=1 (pengembangan di komputer sendiri).
    debug = os.environ.get("ASK_SOTERIA_DEBUG") == "1"
    create_app().run(host="127.0.0.1", port=5000, debug=debug)
