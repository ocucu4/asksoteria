import sys
from pathlib import Path

import pytest

# Pastikan modul di root proyek (app, cf, db) bisa diimpor dari folder tests.
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from flask.testing import FlaskClient  # noqa: E402

from app import KUNCI_CSRF, create_app  # noqa: E402
import db  # noqa: E402


class KlienUji(FlaskClient):
    """Klien uji yang menyertakan token CSRF sah pada setiap POST, seperti form di browser.

    Pakai post(..., csrf=False) untuk mengirim POST apa adanya (menguji penolakan CSRF).
    """

    def post(self, *args, csrf=True, **kwargs):
        if csrf:
            data = kwargs.get("data") or {}
            if isinstance(data, dict) and KUNCI_CSRF not in data:
                with self.session_transaction() as s:
                    token = s.setdefault(KUNCI_CSRF, "token-csrf-uji")
                kwargs["data"] = {**data, KUNCI_CSRF: token}
        return super().post(*args, **kwargs)


@pytest.fixture
def app(tmp_path):
    """Aplikasi uji dengan basis data sementara (tidak menyentuh basis data asli)."""
    aplikasi = create_app({
        "TESTING": True,
        "SECRET_KEY": "kunci-uji",
        "DATABASE": str(tmp_path / "uji.db"),
    })
    aplikasi.test_client_class = KlienUji
    return aplikasi


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def sql(app):
    """Menjalankan SQL langsung ke basis data uji: sql(query, params) -> list baris."""
    def jalankan(query, params=()):
        conn = db.sambung(app.config["DATABASE"])
        try:
            with conn:
                return conn.execute(query, params).fetchall()
        finally:
            conn.close()
    return jalankan


@pytest.fixture
def jadi_tamu(client, sql):
    """Membuat baris tamu dan memasang id-nya di sesi klien. Mengembalikan id_tamu."""
    def buat(jumlah_coba=0, token="token-uji"):
        sql("INSERT INTO tamu (token, jumlah_coba) VALUES (?, ?)", (token, jumlah_coba))
        id_tamu = sql("SELECT id_tamu FROM tamu WHERE token = ?", (token,))[0][0]
        with client.session_transaction() as s:
            s.clear()
            s["tamu_id"] = id_tamu
        return id_tamu
    return buat


@pytest.fixture
def jadi_member(client, sql):
    """Membuat akun member contoh dan memasang id-nya di sesi klien. Mengembalikan id_pengguna."""
    def buat(username="budi"):
        sql("INSERT INTO pengguna (username, email, no_telp, password_hash, setuju_pada) "
            "VALUES (?, ?, ?, ?, datetime('now'))",
            (username, f"{username}@contoh.test", "6281234567890", "hash-uji"))
        id_pengguna = sql("SELECT id_pengguna FROM pengguna WHERE username = ?", (username,))[0][0]
        with client.session_transaction() as s:
            s.clear()
            s["pengguna_id"] = id_pengguna
        return id_pengguna
    return buat


@pytest.fixture
def jadi_admin(app, client):
    """Membuat akun admin lewat db.simpan_admin lalu login lewat form /admin/login."""
    def buat(username="pemilik", password="sandiAdmin1"):
        db.simpan_admin(app.config["DATABASE"], username, password)
        resp = client.post("/admin/login", data={"username": username, "password": password})
        assert resp.status_code == 302, resp.get_data(as_text=True)
        return username
    return buat


@pytest.fixture(autouse=True)
def tanpa_smtp(monkeypatch):
    """Tes tidak pernah mengirim email sungguhan, walaupun variabel SMTP diatur di komputer."""
    for nama in ("HOST", "PORT", "USER", "PASS", "FROM"):
        monkeypatch.delenv(f"ASK_SOTERIA_SMTP_{nama}", raising=False)


@pytest.fixture
def kotak_surat(monkeypatch):
    """Mengganti mailer.kirim_email dengan tiruan; mengembalikan daftar email yang 'terkirim'."""
    import mailer
    terkirim = []

    def tiruan(ke, subjek, isi):
        terkirim.append({"ke": ke, "subjek": subjek, "isi": isi})
        return True

    monkeypatch.setattr(mailer, "kirim_email", tiruan)
    return terkirim
