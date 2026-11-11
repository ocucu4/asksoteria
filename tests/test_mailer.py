"""Tes mailer.py: fallback cetak ke terminal dan pengiriman SMTP (dengan tiruan)."""

import smtplib

import mailer

ISI = "Halo budi,\n\nhttp://localhost/reset/abc\n"


def test_tanpa_smtp_dicetak_ke_terminal_tanpa_alamat(capsys):
    assert mailer.kirim_email("budi@contoh.test", "Subjek uji", ISI) is True
    keluaran = capsys.readouterr()
    assert "http://localhost/reset/abc" in keluaran.out
    assert "budi@contoh.test" not in keluaran.out + keluaran.err


class SMTPTiruan:
    terakhir = None

    def __init__(self, host, port, timeout=None):
        self.host, self.port, self.timeout = host, port, timeout
        self.langkah = []
        SMTPTiruan.terakhir = self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def starttls(self, context=None):
        self.langkah.append("starttls")

    def login(self, user, password):
        self.langkah.append(("login", user, password))

    def send_message(self, pesan):
        self.langkah.append("kirim")
        self.pesan = pesan


def atur_smtp(monkeypatch, **nilai):
    bawaan = {"HOST": "smtp.contoh.test", "PORT": "2525", "USER": "toko@contoh.test",
              "PASS": "sandi-aplikasi", "FROM": "Rumah Sehat Soteria <toko@contoh.test>"}
    for kunci, isi in {**bawaan, **nilai}.items():
        monkeypatch.setenv(f"ASK_SOTERIA_SMTP_{kunci}", isi)


def test_dengan_smtp_memakai_starttls_dan_login(monkeypatch, capsys):
    atur_smtp(monkeypatch)
    monkeypatch.setattr(smtplib, "SMTP", SMTPTiruan)
    assert mailer.kirim_email("budi@contoh.test", "Subjek uji", ISI) is True
    smtp = SMTPTiruan.terakhir
    assert (smtp.host, smtp.port) == ("smtp.contoh.test", 2525)
    assert smtp.langkah == ["starttls", ("login", "toko@contoh.test", "sandi-aplikasi"), "kirim"]
    assert smtp.pesan["To"] == "budi@contoh.test"
    assert smtp.pesan["From"] == "Rumah Sehat Soteria <toko@contoh.test>"
    assert "http://localhost/reset/abc" in smtp.pesan.get_content()
    assert capsys.readouterr().out == ""  # tidak dicetak saat SMTP diatur


def test_port_tidak_valid_memakai_587(monkeypatch):
    atur_smtp(monkeypatch, PORT="bukan-angka")
    assert mailer.konfigurasi_smtp()["port"] == 587


def test_smtp_gagal_tidak_melempar_dan_tidak_mencetak_alamat(monkeypatch, capsys):
    atur_smtp(monkeypatch)

    class SMTPGagal(SMTPTiruan):
        def login(self, user, password):
            raise smtplib.SMTPAuthenticationError(535, b"gagal")

    monkeypatch.setattr(smtplib, "SMTP", SMTPGagal)
    assert mailer.kirim_email("budi@contoh.test", "Subjek uji", ISI) is False
    keluaran = capsys.readouterr()
    assert "budi@contoh.test" not in keluaran.out + keluaran.err
    assert "sandi-aplikasi" not in keluaran.out + keluaran.err
