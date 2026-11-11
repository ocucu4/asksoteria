"""Tes aplikasi Flask (skenario bagian 12.2 SPEC ditambahkan bertahap)."""


def test_beranda_tampil(client):
    resp = client.get("/")
    assert resp.status_code == 200
    teks = resp.get_data(as_text=True)
    assert '<html lang="id">' in teks
    assert "Ask Soteria" in teks
    for tombol in ("Daftar", "Masuk", "Coba sebagai Tamu (5 kali)"):
        assert tombol in teks
    assert "Produk ini bukan obat." in teks
