/*
  Ask Soteria — JavaScript progresif (SayBriefly UI).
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
  document.querySelectorAll("[data-tampilkan-sandi]").forEach(function (tombolSandi) {
    var isian = document.getElementById(tombolSandi.getAttribute("data-tampilkan-sandi"));
    if (!isian) return;
    tombolSandi.hidden = false;
    var teks = tombolSandi.querySelector("[data-teks]");
    tombolSandi.addEventListener("click", function () {
      var terlihat = isian.type === "text";
      isian.type = terlihat ? "password" : "text";
      tombolSandi.setAttribute("aria-pressed", String(!terlihat));
      if (teks) teks.textContent = terlihat ? "Tampilkan kata sandi" : "Sembunyikan kata sandi";
    });
  });

  // Notifikasi flash: tombol tutup & sembunyi otomatis.
  document.querySelectorAll(".flash").forEach(function (kartu) {
    var tutup = kartu.querySelector("[data-tutup-flash]");
    if (tutup) {
      tutup.hidden = false;
      tutup.addEventListener("click", function () { kartu.remove(); });
    }
    window.setTimeout(function () {
      if (kartu.parentNode) kartu.remove();
    }, 6000);
  });

  // Admin aturan: kolom "Angka lain" hanya tampil bila penilaian "Angka lain" dipilih.
  var penilaian = document.getElementById("penilaian");
  var angkaLain = document.querySelector(".kolom--angka-lain");
  if (penilaian && angkaLain) {
    var aturTampil = function () { angkaLain.hidden = penilaian.value !== "lain"; };
    penilaian.addEventListener("change", aturTampil);
    aturTampil();
  }

  // Admin: pengalih tema terang/gelap.
  var tombolTema = document.querySelector("[data-ganti-tema]");
  if (tombolTema) {
    tombolTema.hidden = false;
    tombolTema.addEventListener("click", function () {
      var gelap = document.documentElement.getAttribute("data-tema") === "gelap";
      if (gelap) {
        document.documentElement.removeAttribute("data-tema");
        try { localStorage.removeItem("asksoteria_admin_tema"); } catch (e) {}
      } else {
        document.documentElement.setAttribute("data-tema", "gelap");
        try { localStorage.setItem("asksoteria_admin_tema", "gelap"); } catch (e) {}
      }
    });
  }

  // Admin: modal form Tambah / Ubah.
  document.querySelectorAll("[data-modal-admin]").forEach(function (modal) {
    var id = modal.getAttribute("id");
    var pembuka = document.querySelectorAll('[data-buka-modal="' + id + '"]');
    var penutup = modal.querySelectorAll("[data-tutup-modal]");
    var terbukaAwal = modal.getAttribute("data-modal-terbuka") === "ya";

    var atur = function (buka) {
      modal.classList.toggle("modal-admin--terbuka", buka);
      modal.setAttribute("aria-hidden", String(!buka));
    };
    atur(terbukaAwal);

    pembuka.forEach(function (btn) {
      btn.addEventListener("click", function (e) {
        e.preventDefault();
        atur(true);
        var fokus = modal.querySelector("input:not([type=hidden]), select, textarea");
        if (fokus) fokus.focus();
      });
    });

    penutup.forEach(function (btn) {
      btn.addEventListener("click", function (e) {
        if (btn.tagName === "A") return;
        e.preventDefault();
        atur(false);
      });
    });
  });

  // Konfirmasi sebelum menghapus: pakai dialog bergaya Figma bila tersedia.
  var dialogHapus = document.getElementById("dialog-hapus");
  var formTertunda = null;
  if (dialogHapus) {
    var teksDialog = document.getElementById("dialog-hapus-teks");
    var tombolSetuju = dialogHapus.querySelector("[data-setuju-hapus]");
    var tombolBatal = dialogHapus.querySelectorAll("[data-batal-hapus]");
    var tutupDialog = function () {
      dialogHapus.hidden = true;
      formTertunda = null;
    };
    tombolBatal.forEach(function (b) { b.addEventListener("click", tutupDialog); });
    if (tombolSetuju) {
      tombolSetuju.addEventListener("click", function () {
        if (formTertunda) {
          var f = formTertunda;
          formTertunda = null;
          dialogHapus.hidden = true;
          f.submit();
        }
      });
    }
    document.querySelectorAll("form[data-konfirmasi]").forEach(function (f) {
      f.addEventListener("submit", function (e) {
        e.preventDefault();
        formTertunda = f;
        if (teksDialog) teksDialog.textContent = f.getAttribute("data-konfirmasi") || "Tindakan ini tidak bisa dibatalkan.";
        dialogHapus.hidden = false;
      });
    });
  } else {
    document.querySelectorAll("form[data-konfirmasi]").forEach(function (f) {
      f.addEventListener("submit", function (e) {
        if (!window.confirm(f.getAttribute("data-konfirmasi"))) e.preventDefault();
      });
    });
  }
})();
