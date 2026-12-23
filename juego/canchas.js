"use strict";
// Canchas vistas desde arriba, en metros y con medidas reglamentarias.
// Cada una se dibuja acostada (ancho = largo de la cancha); `vertical` la gira.
const Canchas = (() => {
  const L = (x1, y1, x2, y2) => `<path d="M${x1} ${y1}L${x2} ${y2}"/>`;
  const R = (x, y, w, h) => `<path d="M${x} ${y}h${w}v${h}h${-w}z"/>`;
  const C = (x, y, r) => `<path d="M${x - r} ${y}a${r} ${r} 0 1 1 ${2 * r} 0a${r} ${r} 0 1 1 ${-2 * r} 0"/>`;
  const P = (d) => `<path d="${d}"/>`;
  const punto = (x, y, r) => `<circle class="lleno" cx="${x}" cy="${y}" r="${r}"/>`;
  const cortada = (s, a, b = a) => s.replace("<path ", `<path class="cortada" stroke-dasharray="${a} ${b}" `);
  const espejo = (w, s) => `${s}<g transform="translate(${w} 0) scale(-1 1)">${s}</g>`;
  const serie = (n, f) => Array.from({ length: n }, (_, i) => f(i)).join("");

  const mapa = {
    futbol: { w: 105, h: 68, m: 4, g: 0.55, color: "#2F7D4A", d: () =>
      R(0, 0, 105, 68) + L(52.5, 0, 52.5, 68) + C(52.5, 34, 9.15) + punto(52.5, 34, 0.6) +
      espejo(105, R(0, 13.84, 16.5, 40.32) + R(0, 24.84, 5.5, 18.32) + punto(11, 34, 0.6) +
        P("M16.5 26.69A9.15 9.15 0 0 1 16.5 41.31")) },
    rugby: { w: 120, h: 70, m: 4, g: 0.55, color: "#2F7D4A", d: () =>
      R(0, 0, 120, 70) + L(60, 0, 60, 70) +
      espejo(120, L(10, 0, 10, 70) + L(32, 0, 32, 70) + cortada(L(50, 0, 50, 70), 3) + cortada(L(15, 0, 15, 70), 3)) +
      [5, 15, 55, 65].map((y) => cortada(L(10, y, 110, y), 5, 6)).join("") },
    tenis: { w: 23.77, h: 10.97, m: 2.6, g: 0.13, color: "#B4502D", d: () =>
      R(0, 0, 23.77, 10.97) + L(0, 1.37, 23.77, 1.37) + L(0, 9.6, 23.77, 9.6) + L(11.885, -0.9, 11.885, 11.87) +
      espejo(23.77, L(5.485, 1.37, 5.485, 9.6) + L(5.485, 5.485, 11.885, 5.485) + L(0, 5.485, 0.3, 5.485)) },
    basquet: { w: 28, h: 15, m: 1.4, g: 0.14, color: "#C88A48", d: () =>
      R(0, 0, 28, 15) + L(14, 0, 14, 15) + C(14, 7.5, 1.8) +
      espejo(28, R(0, 5.05, 5.8, 4.9) + P("M5.8 5.7A1.8 1.8 0 0 1 5.8 9.3") + C(1.575, 7.5, 0.23) +
        P("M0 0.9H2.99A6.75 6.75 0 0 1 2.99 14.1H0") + P("M1.2 6.25H1.575A1.25 1.25 0 0 1 1.575 8.75H1.2")) },
    voley: { w: 18, h: 9, m: 2, g: 0.12, color: "#C88A48", d: () =>
      R(0, 0, 18, 9) + L(9, -0.7, 9, 9.7) + L(6, 0, 6, 9) + L(12, 0, 12, 9) },
    futsal: { w: 40, h: 20, m: 1.6, g: 0.17, color: "#C88A48", d: () =>
      R(0, 0, 40, 20) + L(20, 0, 20, 20) +
      espejo(40, P("M0 2.5A6 6 0 0 1 6 8.5V11.5A6 6 0 0 1 0 17.5") + L(7, 9.5, 7, 10.5) +
        cortada(P("M2.96 0A9 9 0 0 1 9 8.5V11.5A9 9 0 0 1 2.96 20"), 0.6)) },
    hockey: { w: 91.4, h: 55, m: 4, g: 0.45, color: "#1B6FA8", d: () =>
      R(0, 0, 91.4, 55) + L(45.7, 0, 45.7, 55) +
      espejo(91.4, L(22.9, 0, 22.9, 55) + P("M0 11.04A14.63 14.63 0 0 1 14.63 25.67V29.33A14.63 14.63 0 0 1 0 43.96") +
        punto(6.475, 27.5, 0.55)) },
    pileta: { w: 50, h: 25, m: 1.2, g: 0.3, color: "#1B6FA8", d: () =>
      R(0, 0, 50, 25) + serie(9, (i) => cortada(L(0, 2.5 * (i + 1), 50, 2.5 * (i + 1)), 0.9, 0.5)) +
      serie(8, (i) => { const y = 3.75 + 2.5 * i; return L(2, y, 48, y) + L(2, y - 0.5, 2, y + 0.5) + L(48, y - 0.5, 48, y + 0.5); }) },
    ring: { w: 6.1, h: 6.1, m: 0.7, g: 0.05, color: "#1B6FA8", d: () =>
      R(0, 0, 6.1, 6.1) + R(-0.15, -0.15, 6.4, 6.4) + R(-0.3, -0.3, 6.7, 6.7) +
      P("M0 1.1L1.1 0") + P("M6.1 5L5 6.1") + C(3.05, 3.05, 0.9) },
    tatami: { w: 14, h: 14, m: 0.4, g: 0.05, color: "#C9B458", d: () =>
      serie(7, (i) => serie(14, (j) => R(2 * i + (j % 2 ? 0 : -1), j, 2, 1))) +
      `<g stroke-width="0.16">${R(2, 2, 10, 10)}</g>` },
    asfalto: { w: 60, h: 14, m: 0.5, g: 0.22, color: "#4B5663", d: () =>
      L(-1, 0, 61, 0) + L(-1, 14, 61, 14) + serie(4, (i) => {
        const x = 6 + 15 * i;
        return P(`M${x + 4} 2.2h-4v3.4h4`) + P(`M${x + 11.5} 8.4h-4v3.4h4`);
      }) },
    pista: { w: 176, h: 92, m: 3, g: 0.45, color: "#A33F36", d: () => serie(9, (i) => {
      const r = 36.5 + 1.22 * i, y = 46 - r;
      return P(`M45.8 ${y}h84.4a${r} ${r} 0 0 1 0 ${2 * r}h-84.4a${r} ${r} 0 0 1 0 ${-2 * r}z`);
    }) },
    neutra: { w: 40, h: 24, m: 2, g: 0.22, color: "#40617F", d: () =>
      R(0, 0, 40, 24) + L(20, 0, 20, 24) + C(20, 12, 4) },
  };

  function dibujar(nombre, vertical = false) {
    const c = mapa[nombre] || mapa.neutra;
    const [w, h] = vertical ? [c.h, c.w] : [c.w, c.h];
    const caja = document.createElement("div");
    caja.innerHTML = // Solo números y constantes de este archivo.
      `<svg viewBox="${-c.m} ${-c.m} ${w + 2 * c.m} ${h + 2 * c.m}" preserveAspectRatio="xMidYMid slice" ` +
      `aria-hidden="true" focusable="false"><g fill="none" stroke="#fff" stroke-width="${c.g}"` +
      `${vertical ? ` transform="translate(${c.h} 0) rotate(90)"` : ""}>${c.d()}</g></svg>`;
    caja.querySelectorAll("path:not(.cortada)").forEach((p) => p.setAttribute("pathLength", "1"));
    return { svg: caja.firstElementChild, color: c.color };
  }
  return { dibujar, nombres: Object.keys(mapa) };
})();
