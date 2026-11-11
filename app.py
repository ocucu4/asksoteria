"""Ask Soteria: aplikasi web sistem pakar rekomendasi produk nutrisi (Certainty Factor)."""

import os
import secrets
from pathlib import Path

from flask import Flask, render_template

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

    return app


if __name__ == "__main__":
    # debug hanya aktif bila ASK_SOTERIA_DEBUG=1 (pengembangan di komputer sendiri).
    debug = os.environ.get("ASK_SOTERIA_DEBUG") == "1"
    create_app().run(host="127.0.0.1", port=5000, debug=debug)
