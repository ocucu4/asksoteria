/* =====================================================================
   Anillo · Moxen
   Un anillo de progreso con el porcentaje en el centro, que rueda como
   un contador a la par que el arco. El arco se dibuja en un lienzo con
   un degradado que va de la cola, tenue, a la cabeza, encendida, con una
   chispa en la punta, y las marcas de alrededor se encienden a su paso.
   Al llegar a 100 la cifra se va, se dibuja un ✓, el anillo late y sale
   una onda. Para vaciarlo, la cola persigue a la cabeza y el arco se
   cierra sobre sí mismo. Sin dependencias.

     const a = Anillo(document.querySelector('[data-anillo]'));
     a.fija(.6);            // hasta el 60 %, en un tiempo que depende del tramo
     a.fija(1, 3400);       // hasta el final, en 3,4 s
     a.vacia();             // se vacía (a.vacia(0): de golpe)
   ===================================================================== */
(function () {
  'use strict';

  const MARCAS = 60;
  const TAU = Math.PI * 2;
  // acelera y frena: se lee como un trabajo que arranca y remata
  const suave = t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  const acota = (v, a, b) => Math.max(a, Math.min(b, v));
  const paso01 = (a, b, x) => { const t = acota((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
  /* Los dígitos tienen «muescas»: se quedan quietos en cada entero y
     ruedan rápido al pasar por la mitad, como en un contador mecánico. */
  const muesca = v => { const u = v - .35, f = u - Math.floor(u), s = acota(f / .3, 0, 1); return Math.floor(u) + s * s * (3 - 2 * s); };

  function Anillo(el) {
    const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const lienzo = el.querySelector('.an-lienzo'), g = lienzo.getContext('2d');
    const numero = el.querySelector('[data-anillo-numero]'), cifra = el.querySelector('.an-cifra');
    const columnas = [0, 1, 2].map(() => {
      const c = document.createElement('span');
      c.className = 'an-columna';
      for (let d = 0; d <= 10; d++) { const s = document.createElement('span'); s.textContent = d % 10; c.appendChild(s); }
      numero.appendChild(c);
      return c;
    });

    // el arco va de la cola a la cabeza, las dos entre 0 y 1
    let cola = 0, cabeza = 0, raf = 0, S = 0, dpr = 1, tinta = '244,244,244', carril = .07, halo = .45;

    function mide() {
      const css = getComputedStyle(el);
      tinta = css.getPropertyValue('--an-tinta').trim() || tinta;
      carril = parseFloat(css.getPropertyValue('--an-carril')) || carril;
      halo = parseFloat(css.getPropertyValue('--an-brillo')) || halo;
      S = el.clientWidth; dpr = Math.min(2, devicePixelRatio || 1);
      lienzo.width = lienzo.height = Math.round(S * dpr);
    }
    const color = a => 'rgba(' + tinta + ',' + a.toFixed(3) + ')';

    function dibuja() {
      const c = S / 2, R = S * .4, ancho = S * .032, largo = Math.max(0, cabeza - cola);
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.clearRect(0, 0, S, S);
      g.lineCap = 'round';
      // el carril
      g.lineWidth = ancho; g.strokeStyle = color(carril);
      g.beginPath(); g.arc(c, c, R, 0, TAU); g.stroke();

      /* Las marcas de fuera: encendidas entre la cola y la cabeza, con un
         borde blando, y apenas visibles en el resto. */
      const r0 = R + ancho * 1.5, r1 = r0 + S * .022;
      g.lineWidth = Math.max(1, S * .0045);
      for (let i = 0; i < MARCAS; i++) {
        const f = i / MARCAS, a = -Math.PI / 2 + f * TAU;
        const dentro = largo > .002 ? paso01(cola - .012, cola + .004, f) * (1 - paso01(cabeza - .004, cabeza + .012, f)) : 0;
        const larga = i % 5 === 0 ? 1.6 : 1;
        g.strokeStyle = color(.1 + .78 * dentro);
        g.beginPath();
        g.moveTo(c + Math.cos(a) * r0, c + Math.sin(a) * r0);
        g.lineTo(c + Math.cos(a) * (r0 + (r1 - r0) * larga), c + Math.sin(a) * (r0 + (r1 - r0) * larga));
        g.stroke();
      }
      if (largo < .0005) return;

      // el arco: de tenue en la cola a encendido en la cabeza
      const a0 = -Math.PI / 2 + cola * TAU, a1 = -Math.PI / 2 + cabeza * TAU;
      let trazo = color(1);
      if (g.createConicGradient && largo < .999) {
        const cg = g.createConicGradient(a0, c, c);
        cg.addColorStop(0, color(.18)); cg.addColorStop(Math.min(1, largo), color(1)); cg.addColorStop(1, color(1));
        trazo = cg;
      }
      g.lineWidth = ancho; g.strokeStyle = trazo;
      g.beginPath(); g.arc(c, c, R, a0, a1); g.stroke();

      // la chispa en la cabeza: un halo suave mientras avanza, se apaga al cerrar
      const brillo = 1 - paso01(.96, 1, largo);
      if (brillo > .01) {
        const x = c + Math.cos(a1) * R, y = c + Math.sin(a1) * R, rh = ancho * 3.2;
        const h = g.createRadialGradient(x, y, 0, x, y, rh);
        h.addColorStop(0, color(halo * brillo)); h.addColorStop(1, color(0));
        g.fillStyle = h; g.fillRect(x - rh, y - rh, 2 * rh, 2 * rh);
        g.fillStyle = color(brillo);
        g.beginPath(); g.arc(x, y, ancho * .34, 0, TAU); g.fill();
      }
    }

    function pinta() {
      dibuja();
      const largo = Math.max(0, cabeza - cola), v = muesca(largo * 100), u = v % 10;
      const pos = [Math.floor(v / 100) + Math.max(0, v % 100 - 99), Math.floor(v / 10) % 10 + Math.max(0, u - 9), u];
      // los ceros de la izquierda no se ven
      const luz = [acota(v - 99, 0, 1), acota(v - 9, 0, 1), 1];
      columnas.forEach((col, k) => { col.style.transform = 'translateY(' + (-pos[k]).toFixed(3) + 'em)'; col.style.opacity = luz[k].toFixed(3); });
      /* Las columnas apagadas siguen ocupando su sitio: se corre la cifra
         media columna por cada una, para que lo que se ve quede centrado. */
      cifra.style.translate = (-(2 - luz[0] - luz[1]) * columnas[2].offsetWidth / 2).toFixed(2) + 'px 0';
      el.setAttribute('aria-valuenow', Math.round(largo * 100));
    }

    /* Lleva la cabeza (o la cola) de donde está a donde va, con una curva
       suave y en el tiempo dado. */
    function lleva(cual, hasta, ms, alFinal) {
      cancelAnimationFrame(raf);
      const desde = cual === 'cabeza' ? cabeza : cola;
      if (reduce || !ms) { if (cual === 'cabeza') cabeza = hasta; else cola = hasta; pinta(); if (alFinal) alFinal(); return; }
      let t0 = null;
      const paso = t => {
        if (t0 === null) t0 = t;
        const u = Math.min(1, (t - t0) / ms), v = desde + (hasta - desde) * suave(u);
        if (cual === 'cabeza') cabeza = v; else cola = v;
        pinta();
        if (u < 1) raf = requestAnimationFrame(paso);
        else if (alFinal) alFinal();
      };
      raf = requestAnimationFrame(paso);
    }

    function fija(p, ms) {
      p = acota(p, 0, 1);
      el.classList.remove('is-listo');
      const dura = ms != null ? ms : 500 + Math.abs(p - cabeza) * 2400;
      lleva('cabeza', p, dura, () => { if (p >= 1) el.classList.add('is-listo'); });
    }
    /* La cola alcanza a la cabeza (el ✓ se queda mientras tanto); luego
       las dos vuelven a cero, sin verse, y vuelve la cifra. */
    function vacia(ms) {
      lleva('cola', cabeza, ms != null ? ms : 800, () => { cola = cabeza = 0; el.classList.remove('is-listo'); pinta(); });
    }

    addEventListener('resize', () => { mide(); pinta(); });
    mide(); pinta();
    return { fija, vacia };
  }

  window.Anillo = Anillo;
})();
