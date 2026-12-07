/*
  Layar "Menganalisis" pada form konsultasi.
  Saat pengguna menekan "Lihat Rekomendasi", tampilkan cincin progres sebentar
  lalu lanjut ke halaman hasil. Progresif: tanpa JS, form langsung terkirim.
  Efek cincin: window.Anillo (anillo.js).
*/
(function () {
  "use strict";
  var form = document.querySelector(".form-konsultasi");
  var overlay = document.querySelector("[data-loader-analisa]");
  if (!form || !overlay || typeof window.Anillo !== "function") return;

  var el = overlay.querySelector("[data-anillo]");
  var anillo = window.Anillo(el);
  var kurangGerak = matchMedia("(prefers-reduced-motion: reduce)").matches;
  var terkirim = false;

  form.addEventListener("submit", function (e) {
    // Tombol dinonaktifkan saat belum ada tujuan dipilih, jadi submit tak terjadi.
    if (terkirim) return;
    terkirim = true;
    e.preventDefault();

    overlay.classList.add("is-tampil");
    overlay.setAttribute("aria-hidden", "false");

    // Kanvas cincin baru punya ukuran setelah overlay tampil; picu pengukuran ulang.
    window.dispatchEvent(new Event("resize"));

    anillo.vacia(0);
    anillo.fija(1, kurangGerak ? 0 : 2200);
    window.setTimeout(function () { form.submit(); }, kurangGerak ? 700 : 2600);
  });
})();
