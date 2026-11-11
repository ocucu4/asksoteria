"""Ask Soteria: aplikasi web sistem pakar rekomendasi produk nutrisi (Certainty Factor)."""

import os
import secrets
from functools import wraps
from pathlib import Path

from flask import Flask, flash, g, redirect, render_template, request, session, url_for

import cf
import db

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

PESAN_PILIH_JALUR = "Silakan masuk, daftar, atau coba sebagai tamu."
PESAN_MINIMAL_SATU = "Pilih minimal satu tujuan."
PESAN_PILIHAN_TIDAK_VALID = ("Maaf, ada pilihan yang tidak dapat kami proses. "
                             "Silakan pilih ulang tujuan Anda.")
PESAN_TIDAK_ADA_HASIL = "Belum ada produk yang cocok. Silakan tanyakan langsung ke penjual."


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


# ---------------------------------------------------------------------------
# Identitas pengunjung (member atau tamu)
# ---------------------------------------------------------------------------

def muat_identitas():
    """Mengisi g.member atau g.tamu dari sesi, setelah dicek ke basis data.

    Penanda sesi yang tidak lagi cocok dengan basis data dibuang.
    """
    g.member = None
    g.tamu = None
    conn = db.get_db()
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


def identitas_required(fungsi):
    """Halaman hanya untuk member atau tamu aktif; selain itu diarahkan ke beranda."""
    @wraps(fungsi)
    def pembungkus(*args, **kwargs):
        if g.member is None and g.tamu is None:
            flash(PESAN_PILIH_JALUR, "info")
            return redirect(url_for("beranda"))
        return fungsi(*args, **kwargs)
    return pembungkus


# ---------------------------------------------------------------------------
# Basis pengetahuan dari database
# ---------------------------------------------------------------------------

def daftar_kebutuhan(conn):
    return conn.execute(
        "SELECT id_kebutuhan, kode, nama_kebutuhan FROM kebutuhan ORDER BY kode").fetchall()


def muat_basis_pengetahuan(conn):
    """Membaca aturan dan nama produk untuk hitung_cf.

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
        "SELECT id_produk, kode, nama_produk, bentuk, deskripsi, jenis, foto FROM produk")}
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


def susun_tampilan_hasil(pilihan_cf, hasil, langkah, kebutuhan, produk):
    """Menyiapkan data halaman hasil dari keluaran hitung_cf (bagian 9.3)."""
    nama_k = {k["kode"]: k["nama_kebutuhan"] for k in kebutuhan}
    ringkasan = [{"nama": nama_k[kode], "tingkat": label_tingkat(nilai)}
                 for kode, nilai in pilihan_cf.items()]

    kartu = []
    for h in hasil:
        p = produk[h["kode"]]
        alasan = [nama_k[l["kebutuhan"]] for l in langkah if l["produk"] == h["kode"]]
        kartu.append({
            "kode": p["kode"],
            "nama": p["nama_produk"],
            "bentuk": p["bentuk"],
            "deskripsi": p["deskripsi"],
            "foto": p["foto"],
            "cf": h["cf"],
            "persen": h["persen"],
            "label": h["label"],
            "alasan": alasan,
        })

    perhitungan = susun_perhitungan(hasil, langkah, nama_k, produk, pilihan_cf)

    # PPP tampil bila F1 berlabel Sesuai atau lebih dan pengguna memilih K01, K02, atau K03.
    f1 = next((h for h in hasil if h["kode"] == KODE_F1), None)
    tampil_ppp = (
        f1 is not None
        and f1["label"] in ("Sesuai", "Sangat Sesuai")
        and bool(KEBUTUHAN_PEMICU_PPP & set(pilihan_cf))
        and KODE_PPP in produk and produk[KODE_PPP]["jenis"] == "tambahan"
    )
    return {"ringkasan": ringkasan, "kartu": kartu, "tampil_ppp": tampil_ppp,
            "perhitungan": perhitungan}


def susun_perhitungan(hasil, langkah, nama_k, produk, pilihan_cf):
    """Mengelompokkan langkah hitung_cf per produk untuk fitur "Lihat perhitungan" (9.3 no. 5).

    Urutan produk mengikuti urutan hasil; urutan baris mengikuti urutan penggabungan CF.
    Setiap baris memuat rumus yang dipakai agar alasan munculnya produk bisa ditelusuri.
    """
    kelompok = []
    for h in hasil:
        baris, lama = [], None
        for l in langkah:
            if l["produk"] != h["kode"]:
                continue
            if lama is None:
                rumus = f"{format_cf(l['nilai'])} (nilai awal)"
            else:
                rumus = (f"{format_cf(lama)} + {format_cf(l['nilai'])} × "
                         f"(1 − {format_cf(lama)}) = {format_cf(l['gabungan'])}")
            baris.append({
                "kebutuhan": nama_k[l["kebutuhan"]],
                "tingkat": label_tingkat(pilihan_cf[l["kebutuhan"]]),
                "cf_pakar": l["cf_pakar"],
                "cf_user": l["cf_user"],
                "nilai": l["nilai"],
                "gabungan": l["gabungan"],
                "rumus": rumus,
            })
            lama = l["gabungan"]
        kelompok.append({
            "kode": h["kode"],
            "nama": produk[h["kode"]]["nama_produk"],
            "cf": h["cf"],
            "persen": h["persen"],
            "label": h["label"],
            "baris": baris,
        })
    return kelompok


def simpan_konsultasi(conn, pilihan_cf, hasil, kebutuhan, produk, id_pengguna=None, id_tamu=None):
    """Menyimpan satu konsultasi beserta pilihan dan hasilnya dalam satu transaksi.

    Tepat satu pemilik: id_pengguna (member) atau id_tamu (tamu). Untuk tamu,
    jumlah_coba bertambah 1 di transaksi yang sama.
    """
    id_k = {k["kode"]: k["id_kebutuhan"] for k in kebutuhan}
    with conn:
        cur = conn.execute("INSERT INTO konsultasi (id_pengguna, id_tamu) VALUES (?, ?)",
                           (id_pengguna, id_tamu))
        id_konsultasi = cur.lastrowid
        conn.executemany(
            "INSERT INTO detail_konsultasi (id_konsultasi, id_kebutuhan, cf_user) VALUES (?, ?, ?)",
            [(id_konsultasi, id_k[kode], nilai) for kode, nilai in pilihan_cf.items()])
        conn.executemany(
            "INSERT INTO hasil_konsultasi (id_konsultasi, id_produk, nilai_cf, kategori) "
            "VALUES (?, ?, ?, ?)",
            [(id_konsultasi, produk[h["kode"]]["id_produk"], h["cf"], h["label"]) for h in hasil])
        if id_tamu is not None:
            conn.execute("UPDATE tamu SET jumlah_coba = jumlah_coba + 1 WHERE id_tamu = ?",
                         (id_tamu,))
    return id_konsultasi


# ---------------------------------------------------------------------------
# Aplikasi
# ---------------------------------------------------------------------------

def create_app(config=None):
    """Membuat dan mengonfigurasi aplikasi Flask."""
    app = Flask(__name__)
    app.config.update(
        # Kunci rahasia hanya dari variabel lingkungan; tanpa itu dibuat acak (pengembangan).
        SECRET_KEY=os.environ.get("ASK_SOTERIA_SECRET") or secrets.token_hex(32),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if config:
        app.config.update(config)
    db.init_app(app)

    app.add_template_filter(format_cf, "cf")
    app.add_template_filter(format_persen, "persen")
    app.before_request(muat_identitas)

    @app.context_processor
    def data_umum():
        return {
            "versi": VERSI,
            "peringatan_penuh": PERINGATAN_PENUH,
            "peringatan_singkat": PERINGATAN_SINGKAT,
        }

    @app.get("/")
    def beranda():
        return render_template("index.html")

    def tampilkan_form(kebutuhan, terpilih=None, galat=None, status=200):
        return render_template(
            "konsultasi.html", kebutuhan=kebutuhan, terpilih=terpilih or {},
            tingkat_form=TINGKAT_FORM, tingkat_bawaan=TINGKAT_BAWAAN, galat=galat,
        ), status

    @app.get("/konsultasi")
    @identitas_required
    def konsultasi():
        return tampilkan_form(daftar_kebutuhan(db.get_db()))

    @app.post("/hasil")
    @identitas_required
    def hasil():
        """Proses konsultasi: validasi pilihan, hitung CF, simpan, lalu tampilkan hasil."""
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

        simpan_konsultasi(
            conn, pilihan_cf, hasil_cf, kebutuhan, produk,
            id_pengguna=g.member["id_pengguna"] if g.member else None,
            id_tamu=g.tamu["id_tamu"] if g.member is None else None,
        )
        data = susun_tampilan_hasil(pilihan_cf, hasil_cf, langkah, kebutuhan, produk)
        return render_template("hasil.html", pesan_kosong=PESAN_TIDAK_ADA_HASIL,
                               teks_ppp=TEKS_PPP, adalah_tamu=g.member is None, **data)

    return app


if __name__ == "__main__":
    # debug hanya aktif bila ASK_SOTERIA_DEBUG=1 (pengembangan di komputer sendiri).
    debug = os.environ.get("ASK_SOTERIA_DEBUG") == "1"
    create_app().run(host="127.0.0.1", port=5000, debug=debug)
