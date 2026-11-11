/*
  Ask Soteria — sedikit JavaScript biasa (bagian 2 dan 11.3).
  Semua fitur tetap berfungsi tanpa berkas ini; validasi selalu dilakukan di server.
*/
(function () {
  "use strict";
  document.documentElement.classList.add("js");

  // Form konsultasi: tandai kartu terpilih, hitung pilihan, nonaktifkan tombol bila kosong.
  var form = document.querySelector(".form-konsultasi");
  if (form) {
    var kotak = form.querySelectorAll(".kartu-kebutuhan__centang");
    var tombol = form.querySelector("[data-tombol-rekomendasi]");
    var jumlah = form.querySelector("[data-jumlah-pilihan]");

    var perbarui = function () {
      var n = 0;
      kotak.forEach(function (k) {
        var kartu = k.closest(".kartu-kebutuhan");
        if (kartu) kartu.classList.toggle("kartu-kebutuhan--terpilih", k.checked);
        if (k.checked) n += 1;
      });
      if (jumlah) jumlah.textContent = n === 0 ? "Belum ada tujuan dipilih" : n + " tujuan dipilih";
      if (tombol) tombol.disabled = n === 0;
    };
    kotak.forEach(function (k) { k.addEventListener("change", perbarui); });
    perbarui();
  }

  // Tombol "Tampilkan kata sandi".
  document.querySelectorAll("[data-tampilkan-sandi]").forEach(function (tombol) {
    var isian = document.getElementById(tombol.getAttribute("data-tampilkan-sandi"));
    if (!isian) return;
    tombol.hidden = false;
    var teks = tombol.querySelector("[data-teks]");
    tombol.addEventListener("click", function () {
      var terlihat = isian.type === "text";
      isian.type = terlihat ? "password" : "text";
      tombol.setAttribute("aria-pressed", String(!terlihat));
      if (teks) teks.textContent = terlihat ? "Tampilkan kata sandi" : "Sembunyikan kata sandi";
    });
  });

  // Admin aturan: kolom "Angka lain" hanya tampil bila penilaian "Angka lain" dipilih.
  var penilaian = document.getElementById("penilaian");
  var angkaLain = document.querySelector(".kolom--angka-lain");
  if (penilaian && angkaLain) {
    var aturTampil = function () { angkaLain.hidden = penilaian.value !== "lain"; };
    penilaian.addEventListener("change", aturTampil);
    aturTampil();
  }

  // Konfirmasi sebelum menghapus.
  document.querySelectorAll("form[data-konfirmasi]").forEach(function (f) {
    f.addEventListener("submit", function (e) {
      if (!window.confirm(f.getAttribute("data-konfirmasi"))) e.preventDefault();
    });
  });
})();
