"""Entri WSGI untuk hosting produksi (mis. PythonAnywhere).

Server WSGI mengimpor objek `application` dari berkas ini. Atur dulu variabel
lingkungan berikut di server sebelum aplikasi dimuat:

    ASK_SOTERIA_SECRET   wajib; kunci sesi yang tetap (mis. hasil `secrets.token_hex(32)`)
    ASK_SOTERIA_SECURE=1 kirim cookie sesi hanya lewat HTTPS
    ASK_SOTERIA_PROXY=1  aplikasi berada di belakang reverse proxy
    ASK_SOTERIA_URL      alamat publik untuk tautan email
                         (mis. https://namamu.pythonanywhere.com)

Opsional: ASK_SOTERIA_DB untuk lokasi berkas basis data, dan ASK_SOTERIA_SMTP_*
bila ingin email reset kata sandi benar-benar terkirim.
"""

from app import create_app

application = create_app()
