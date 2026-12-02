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

  // Grafik konsultasi interaktif (dashboard admin): render SVG dari data asli,
  // tooltip saat hover, dan chip untuk menyaring Semua/Member/Tamu.
  var grafikWadah = document.querySelector("[data-grafik]");
  if (grafikWadah) {
    var gKanvas = grafikWadah.querySelector("[data-grafik-kanvas]");
    var gDataEl = grafikWadah.querySelector("[data-grafik-data]");
    var kartu = grafikWadah.closest(".dash-grafik-kartu") || grafikWadah.parentNode;
    var gChips = kartu ? kartu.querySelectorAll("[data-seri]") : [];
    var gTitik = [];
    try { gTitik = JSON.parse(gDataEl.textContent); } catch (e) { gTitik = []; }

    if (gKanvas && gTitik.length) {
      var gSeri = "semua";
      var gPosX = [], gPosY = [];
      var gTip = document.createElement("div");
      gTip.className = "dash-grafik__tip";
      gTip.hidden = true;
      grafikWadah.appendChild(gTip);

      var gambarGrafik = function () {
        var W = Math.max(gKanvas.clientWidth || grafikWadah.clientWidth || 512, 220);
        var H = 150, padX = 12, padT = 16, padB = 26;
        var innerW = W - padX * 2, innerH = H - padT - padB, dasar = padT + innerH;
        var n = gTitik.length, maks = 1, i;
        for (i = 0; i < n; i++) { maks = Math.max(maks, gTitik[i][gSeri] || 0); }
        gPosX = []; gPosY = [];
        for (i = 0; i < n; i++) {
          var x = n === 1 ? W / 2 : padX + innerW * (i / (n - 1));
          var y = dasar - innerH * ((gTitik[i][gSeri] || 0) / maks);
          gPosX.push(x); gPosY.push(y);
        }
        var garis = "", j;
        for (j = 0; j < n; j++) {
          garis += (j ? " L" : "M") + gPosX[j].toFixed(1) + "," + gPosY[j].toFixed(1);
        }
        var area = garis + " L" + gPosX[n - 1].toFixed(1) + "," + dasar +
                   " L" + gPosX[0].toFixed(1) + "," + dasar + " Z";
        var svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="100%" height="' + H + '" preserveAspectRatio="xMidYMid meet" focusable="false" aria-hidden="true">';
        svg += '<defs><linearGradient id="grafik-isi" x1="0" y1="0" x2="0" y2="1">';
        svg += '<stop offset="0%" stop-color="#87C968" stop-opacity="0.5"/>';
        svg += '<stop offset="100%" stop-color="#87C968" stop-opacity="0.06"/></linearGradient></defs>';
        svg += '<path d="' + area + '" fill="url(#grafik-isi)"/>';
        svg += '<line class="dash-grafik__panduan" x1="0" y1="' + padT + '" x2="0" y2="' + dasar + '" stroke="currentColor" stroke-width="1" stroke-dasharray="3 3" opacity="0"/>';
        svg += '<path d="' + garis + '" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>';
        for (j = 0; j < n; j++) {
          svg += '<circle class="dash-grafik__titik" data-i="' + j + '" cx="' + gPosX[j].toFixed(1) + '" cy="' + gPosY[j].toFixed(1) + '" r="3.5" fill="currentColor"/>';
          svg += '<text class="dash-grafik__sumbu" x="' + gPosX[j].toFixed(1) + '" y="' + (H - 8) + '" text-anchor="middle">' + gTitik[j].label.split(" ")[0] + '</text>';
        }
        svg += '</svg>';
        gKanvas.innerHTML = svg;
      };

      var gPanduan, gTitikEls;
      var sembunyiTip = function () {
        gTip.hidden = true;
        if (gPanduan) gPanduan.setAttribute("opacity", "0");
        if (gTitikEls) gTitikEls.forEach(function (c) { c.setAttribute("r", "3.5"); });
      };
      var tampilTip = function (i) {
        var t = gTitik[i];
        gTip.innerHTML = '<span class="dash-grafik__tip-bulan">' + t.label + '</span>' +
                         '<span class="dash-grafik__tip-nilai">' + (t[gSeri] || 0) + ' konsultasi</span>';
        gTip.hidden = false;
        gTip.style.left = gPosX[i] + "px";
        gTip.style.top = Math.max(gPosY[i], 6) + "px";
        if (gPanduan) {
          gPanduan.setAttribute("x1", gPosX[i]);
          gPanduan.setAttribute("x2", gPosX[i]);
          gPanduan.setAttribute("opacity", "0.45");
        }
        if (gTitikEls) gTitikEls.forEach(function (c, idx) { c.setAttribute("r", idx === i ? "5.5" : "3.5"); });
      };
      var terdekat = function (clientX) {
        var rect = gKanvas.getBoundingClientRect();
        var x = clientX - rect.left, best = 0, bd = Infinity, i;
        for (i = 0; i < gPosX.length; i++) {
          var d = Math.abs(gPosX[i] - x);
          if (d < bd) { bd = d; best = i; }
        }
        return best;
      };
      var render = function () {
        gambarGrafik();
        gPanduan = gKanvas.querySelector(".dash-grafik__panduan");
        gTitikEls = gKanvas.querySelectorAll(".dash-grafik__titik");
        sembunyiTip();
      };

      gKanvas.addEventListener("mousemove", function (e) { tampilTip(terdekat(e.clientX)); });
      gKanvas.addEventListener("mouseleave", sembunyiTip);

      gChips.forEach(function (chip) {
        chip.addEventListener("click", function () {
          gSeri = chip.getAttribute("data-seri") || "semua";
          gChips.forEach(function (c) {
            var aktif = c === chip;
            c.classList.toggle("dash-grafik__chip--aktif", aktif);
            c.setAttribute("aria-pressed", String(aktif));
          });
          render();
        });
      });

      var gTimer;
      window.addEventListener("resize", function () {
        clearTimeout(gTimer);
        gTimer = setTimeout(render, 150);
      });

      render();
    }
  }
})();
