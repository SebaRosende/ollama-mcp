"use strict";
// Sonidos cortos hechos con el navegador: sin archivos, sin licencias. Cada uno dice una cosa distinta.
const Sonidos = (() => {
  const CLAVE = "trivia-sonido";
  let activo = true, ctx = null;
  try { activo = localStorage.getItem(CLAVE) !== "no"; } catch { /* sin almacenamiento */ }

  function nota(frecuencia, inicio, dura, { tipo = "triangle", volumen = 0.16, hasta = null } = {}) {
    const t = ctx.currentTime + inicio;
    const osc = ctx.createOscillator(), vol = ctx.createGain();
    osc.type = tipo;
    osc.frequency.setValueAtTime(frecuencia, t);
    if (hasta) osc.frequency.exponentialRampToValueAtTime(hasta, t + dura);
    vol.gain.setValueAtTime(0.0001, t);
    vol.gain.exponentialRampToValueAtTime(volumen, t + 0.012);
    vol.gain.exponentialRampToValueAtTime(0.0001, t + dura);
    osc.connect(vol).connect(ctx.destination);
    osc.start(t);
    osc.stop(t + dura + 0.02);
  }
  const banco = {
    marca: () => nota(440, 0, 0.14),
    largada: () => { nota(880, 0, 0.32); nota(1320, 0, 0.32, { volumen: 0.07 }); },
    bien: () => { nota(659, 0, 0.12); nota(988, 0.09, 0.24); },
    mal: () => nota(220, 0, 0.3, { hasta: 150, volumen: 0.13 }),
    segundo: () => nota(1200, 0, 0.05, { tipo: "sine", volumen: 0.07 }),
    tiempo: () => { nota(392, 0, 0.16); nota(294, 0.15, 0.32); },
    insignia: () => [784, 988, 1175, 1568].forEach((f, i) => nota(f, i * 0.09, 0.28, { volumen: 0.11 })),
    final: () => [523, 659, 784].forEach((f, i) => nota(f, i * 0.12, 0.3)),
  };
  return {
    tocar(nombre) {
      if (!activo) return;
      try {
        ctx = ctx || new (window.AudioContext || window.webkitAudioContext)();
        if (ctx.state === "suspended") ctx.resume();
        banco[nombre]();
      } catch { /* sin audio se juega igual */ }
    },
    get activo() { return activo; },
    alternar() {
      activo = !activo;
      try { localStorage.setItem(CLAVE, activo ? "si" : "no"); } catch { /* idem */ }
      return activo;
    },
  };
})();
