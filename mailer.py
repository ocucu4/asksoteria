"""Pengiriman email Ask Soteria lewat SMTP (STARTTLS).

Konfigurasi hanya dari variabel lingkungan (bagian 9.1.3):
    ASK_SOTERIA_SMTP_HOST, ASK_SOTERIA_SMTP_PORT (bawaan 587),
    ASK_SOTERIA_SMTP_USER, ASK_SOTERIA_SMTP_PASS, ASK_SOTERIA_SMTP_FROM

Tanpa ASK_SOTERIA_SMTP_HOST (pengembangan lokal), isi email dicetak ke terminal dan
tidak dikirim. Alamat penerima tidak pernah dicetak agar data pribadi tidak masuk log.
"""

import os
import smtplib
import ssl
import sys
from email.message import EmailMessage

PORT_BAWAAN = 587
BATAS_WAKTU_DETIK = 15


def konfigurasi_smtp():
    """Membaca konfigurasi SMTP dari variabel lingkungan, atau None bila belum diatur."""
    host = os.environ.get("ASK_SOTERIA_SMTP_HOST", "").strip()
    if not host:
        return None
    try:
        port = int(os.environ.get("ASK_SOTERIA_SMTP_PORT") or PORT_BAWAAN)
    except ValueError:
        port = PORT_BAWAAN
    user = os.environ.get("ASK_SOTERIA_SMTP_USER", "")
    return {
        "host": host,
        "port": port,
        "user": user,
        "password": os.environ.get("ASK_SOTERIA_SMTP_PASS", ""),
        "pengirim": os.environ.get("ASK_SOTERIA_SMTP_FROM") or user,
    }


def kirim_email(ke, subjek, isi):
    """Mengirim email teks biasa. Mengembalikan True bila terkirim (atau dicetak), False bila gagal.

    Kegagalan SMTP tidak dilempar ke pemanggil, supaya tampilan ke pengguna tetap sama.
    """
    cfg = konfigurasi_smtp()
    if cfg is None:
        print("\n=== Ask Soteria (mode pengembangan): email tidak dikirim karena SMTP belum diatur ===")
        print(f"Subjek: {subjek}")
        print(isi)
        print("=== akhir email ===\n", flush=True)
        return True

    pesan = EmailMessage()
    pesan["Subject"] = subjek
    pesan["From"] = cfg["pengirim"]
    pesan["To"] = ke
    pesan.set_content(isi)
    try:
        with smtplib.SMTP(cfg["host"], cfg["port"], timeout=BATAS_WAKTU_DETIK) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            if cfg["user"]:
                smtp.login(cfg["user"], cfg["password"])
            smtp.send_message(pesan)
        return True
    except (smtplib.SMTPException, OSError) as galat:
        # Hanya jenis galat yang dicetak; alamat penerima dan kredensial tidak.
        print(f"Ask Soteria: email gagal dikirim ({type(galat).__name__}).", file=sys.stderr)
        return False
