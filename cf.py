"""Logika Certainty Factor Ask Soteria (bagian 4 SPEC).

Modul ini murni: tidak bergantung pada Flask maupun basis data, sehingga mudah diuji.
"""

# CF pengguna untuk setiap pilihan tingkat di form (bagian 4.3).
TINGKAT_KEBUTUHAN = {
    "Sangat butuh": 1.0,
    "Butuh": 0.6,
    "Sedikit butuh": 0.2,
}

# Penilaian pemilik toko dan CF pakar yang dipakai (bagian 4.2).
PENILAIAN_PAKAR = {
    "Cocok sekali": 0.8,
    "Cocok": 0.6,
    "Kadang cocok": 0.4,
}

PRESISI = 6  # semua nilai dibulatkan 6 desimal di setiap langkah


def interpretasi(nilai):
    """Mengubah nilai CF akhir menjadi label tingkat kecocokan (bagian 4.5).

    > 0.8 -> "Sangat Sesuai"; 0.5 sampai 0.8 -> "Sesuai"; < 0.5 -> "Kurang Sesuai".
    Nilai persis 0.8 termasuk "Sesuai".
    """
    nilai = round(nilai, PRESISI)
    if nilai > 0.8:
        return "Sangat Sesuai"
    elif nilai >= 0.5:
        return "Sesuai"
    return "Kurang Sesuai"


def hitung_cf(pilihan, aturan, nama_produk):
    """Menghitung tingkat kecocokan setiap produk dengan metode Certainty Factor.

    Parameter:
        pilihan     : {kode_kebutuhan: cf_pengguna}, mis. {"K01": 1.0, "K05": 0.6}
        aturan      : {kode_kebutuhan: {kode_produk: cf_pakar}}; hanya produk berjenis
                      "rekomendasi" yang boleh dimasukkan oleh pemanggil
        nama_produk : {kode_produk: nama}, dipakai untuk pengurutan nama A-Z

    Untuk setiap aturan yang terpenuhi: CF_aturan = CF_pakar x CF_pengguna.
    Jika satu produk didukung beberapa kebutuhan, digabung berurutan:
    CF_gabungan = CF_lama + CF_baru x (1 - CF_lama).

    Nilai kembali: (hasil, langkah)
        hasil   : list dict {kode, cf, persen, label, jumlah_kebutuhan}, hanya produk
                  dengan CF > 0, diurutkan menurut CF turun, jumlah kebutuhan turun,
                  lalu nama produk A-Z
        langkah : list dict {produk, kebutuhan, cf_pakar, cf_user, nilai, gabungan}
                  sesuai urutan perhitungan, untuk fitur "Lihat perhitungan"
    """
    skor, jumlah, langkah = {}, {}, []
    for kode_k, cf_user in pilihan.items():
        for kode_p, cf_pakar in aturan.get(kode_k, {}).items():
            # CF satu aturan
            nilai = round(cf_pakar * cf_user, PRESISI)
            if kode_p not in skor:
                skor[kode_p] = nilai
            else:
                # Gabungkan dengan CF yang sudah ada untuk produk yang sama
                lama = skor[kode_p]
                skor[kode_p] = round(lama + nilai * (1 - lama), PRESISI)
            jumlah[kode_p] = jumlah.get(kode_p, 0) + 1
            langkah.append({"produk": kode_p, "kebutuhan": kode_k,
                            "cf_pakar": cf_pakar, "cf_user": cf_user,
                            "nilai": nilai, "gabungan": skor[kode_p]})
    hasil = [{"kode": p, "cf": v, "persen": round(v * 100, 1),
              "label": interpretasi(v), "jumlah_kebutuhan": jumlah[p]}
             for p, v in skor.items() if v > 0]
    hasil.sort(key=lambda x: (-x["cf"], -x["jumlah_kebutuhan"],
                              nama_produk.get(x["kode"], x["kode"])))
    return hasil, langkah
