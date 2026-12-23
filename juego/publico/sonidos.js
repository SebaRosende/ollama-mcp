"use strict";
// Sonidos hechos con el navegador, imitando instrumentos: sin archivos, sin licencias. Cada uno dice una cosa distinta.
const Sonidos = (() => {
  const CLAVE = "trivia-sonido";
  const ESTILO = "marimba";
  let activo = true, ctx = null;
  const mesas = new WeakMap();
  try { activo = localStorage.getItem(CLAVE) !== "no"; } catch { /* sin almacenamiento */ }

  // Salida común: un poco de sala (eco corto) y un limitador para que nada salte.
  function mesa(c) {
    if (mesas.has(c)) return mesas.get(c);
    const entrada = c.createGain(), sala = c.createConvolver(), eco = c.createGain(), tope = c.createDynamicsCompressor();
    const largo = Math.floor(c.sampleRate * 0.9), golpe = c.createBuffer(2, largo, c.sampleRate);
    for (let canal = 0; canal < 2; canal += 1) {
      const d = golpe.getChannelData(canal);
      let previo = 0;
      for (let i = 0; i < largo; i += 1) { previo += 0.35 * (Math.random() * 2 - 1 - previo); d[i] = previo * (1 - i / largo) ** 3; }
    }
    sala.buffer = golpe;
    eco.gain.value = 0.22;
    tope.threshold.value = -14;
    entrada.connect(tope);
    entrada.connect(sala).connect(eco).connect(tope);
    tope.connect(c.destination);
    mesas.set(c, entrada);
    return entrada;
  }
  function envolvente(c, t, ataque, dura, volumen) {
    const g = c.createGain();
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(volumen, t + ataque);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dura);
    g.connect(mesa(c));
    return g;
  }
  function parcial(c, f, t, dura, volumen, hasta) {
    const o = c.createOscillator();
    o.frequency.setValueAtTime(f, t);
    if (hasta) o.frequency.exponentialRampToValueAtTime(hasta, t + dura * 0.5);
    o.connect(envolvente(c, t, 0.004, dura, volumen));
    o.start(t);
    o.stop(t + dura + 0.02);
  }
  // Lo que hace reconocible a cada instrumento son sus parciales y cuánto dura cada uno.
  const marimba = (c, f, t, v = 0.3) => { parcial(c, f, t, 0.55, v); parcial(c, f * 3.93, t, 0.14, v * 0.22); parcial(c, f * 9.2, t, 0.05, v * 0.07); };
  const campana = (c, f, t, v = 0.2) => { parcial(c, f, t, 1.3, v); parcial(c, f * 2, t, 0.8, v * 0.3); parcial(c, f * 2.76, t, 0.4, v * 0.16); };
  const madera = (c, t, v = 0.12) => { parcial(c, 780, t, 0.07, v); parcial(c, 1290, t, 0.04, v * 0.4); };
  const bombo = (c, t, v = 0.5) => { parcial(c, 150, t, 0.34, v, 52); parcial(c, 320, t, 0.05, v * 0.25); };
  function ruido(c, t, dura, ataque, volumen, desde, hasta) {
    const n = c.createBufferSource(), b = c.createBuffer(1, Math.ceil(c.sampleRate * dura), c.sampleRate), d = b.getChannelData(0);
    for (let i = 0; i < d.length; i += 1) d[i] = Math.random() * 2 - 1;
    const filtro = c.createBiquadFilter();
    filtro.type = "bandpass";
    filtro.Q.value = 0.8;
    filtro.frequency.setValueAtTime(desde, t);
    filtro.frequency.linearRampToValueAtTime(hasta, t + dura * 0.4);
    n.buffer = b;
    n.connect(filtro).connect(envolvente(c, t, ataque, dura, volumen));
    n.start(t);
  }
  const hinchada = (c, t, dura = 1.3, v = 0.3) => { ruido(c, t, dura, dura * 0.3, v, 550, 950); ruido(c, t, dura, dura * 0.35, v * 0.4, 1300, 1900); };
  function silbato(c, t, dura, v = 0.09) {
    // La bolita del silbato hace temblar el tono.
    const temblor = c.createOscillator(), hondura = c.createGain(), g = c.createGain();
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(v, t + 0.015);
    g.gain.setValueAtTime(v, t + dura - 0.04);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dura);
    g.connect(mesa(c));
    temblor.frequency.value = 32;
    hondura.gain.value = 70;
    temblor.connect(hondura);
    for (const f of [2150, 2390]) {
      const o = c.createOscillator();
      o.frequency.value = f;
      hondura.connect(o.frequency);
      o.connect(g);
      o.start(t);
      o.stop(t + dura + 0.02);
    }
    temblor.start(t);
    temblor.stop(t + dura + 0.02);
    ruido(c, t, dura, 0.02, v * 0.5, 2300, 2300);
  }

  const DO = 523.25, RE = 587.33, MI = 659.25, SOL = 783.99, LA = 880;
  const melodico = (toca) => ({
    marca: (c, t) => toca(c, SOL / 2, t, 0.5),
    largada: (c, t) => { toca(c, DO, t); toca(c, SOL, t + 0.01); toca(c, DO * 2, t + 0.02); },
    bien: (c, t) => [DO, MI, SOL].forEach((f, i) => toca(c, f, t + i * 0.075)),
    mal: (c, t) => { toca(c, MI / 2, t); toca(c, DO / 2, t + 0.13); },
    segundo: (c, t) => madera(c, t),
    tiempo: (c, t) => [SOL, MI, DO].forEach((f, i) => toca(c, f / 2, t + i * 0.17)),
    insignia: (c, t) => [DO, RE, MI, SOL, LA, DO * 2].forEach((f, i) => toca(c, f, t + i * 0.08)),
    final: (c, t) => { [DO, MI, SOL].forEach((f, i) => toca(c, f, t + i * 0.12)); [DO, MI, SOL, DO * 2].forEach((f) => toca(c, f, t + 0.42, 0.13)); },
  });
  const suave = melodico(marimba);
  const estilos = {
    marimba: suave,
    campanitas: melodico(campana),
    cancha: {
      marca: (c, t) => bombo(c, t),
      largada: (c, t) => silbato(c, t, 0.45),
      bien: (c, t) => { suave.bien(c, t); hinchada(c, t, 1.1, 0.22); },
      mal: (c, t) => { bombo(c, t, 0.4); bombo(c, t + 0.16, 0.28); },
      segundo: (c, t) => madera(c, t),
      tiempo: (c, t) => { silbato(c, t, 0.16); silbato(c, t + 0.24, 0.42); },
      insignia: (c, t) => { suave.insignia(c, t); hinchada(c, t + 0.2, 1.8); },
      final: (c, t) => { silbato(c, t, 0.14); silbato(c, t + 0.22, 0.14); silbato(c, t + 0.44, 0.5); hinchada(c, t + 0.6, 2); },
    },
  };
  return {
    estilos,
    tocar(nombre, estilo = ESTILO) {
      if (!activo) return;
      try {
        ctx = ctx || new (window.AudioContext || window.webkitAudioContext)();
        if (ctx.state === "suspended") ctx.resume();
        estilos[estilo][nombre](ctx, ctx.currentTime + 0.01);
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
