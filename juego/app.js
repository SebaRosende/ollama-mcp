"use strict";
const LARGO = 10;
const LETRAS_POR_SEGUNDO = 17; // lectura cómoda; ese tiempo no descuenta puntos
const PARA_RESPONDER = 10;     // segundos después de leer, en los que baja el bono
const PUNTOS_ACIERTO = 100;
const PUNTOS_BONO = 50;
const SIN_RESPUESTA = -1;
const CLAVE = "trivia-deportiva";
const MOTIVOS = ["La respuesta marcada no es correcta", "Hay más de una respuesta correcta",
  "La pregunta no se entiende", "El dato quedó viejo", "La fuente no lo dice"];
const pantalla = document.getElementById("pantalla");
const anuncio = document.getElementById("anuncio");

let datos = null;
let porId = new Map();
let ticReloj = null;
let guardado = leer();

// --- Lo que se recuerda en este navegador ---
function leer() {
  let g = {};
  try { g = JSON.parse(localStorage.getItem(CLAVE)) || {}; } catch { /* dato roto o sin almacenamiento */ }
  const lista = (v) => (Array.isArray(v) ? v : []);
  const t = g.totales || {}, d = g.diario || {};
  return {
    jugadas: lista(g.jugadas),
    partida: g.partida && g.partida.tipo && Array.isArray(g.partida.ids) && Array.isArray(g.partida.puntos) ? g.partida : null,
    avisos: lista(g.avisos),
    mejor: Number(g.mejor) || 0,
    sinReloj: g.sinReloj === true,
    totales: { puntos: Number(t.puntos) || 0, aciertos: Number(t.aciertos) || 0, rapidas: Number(t.rapidas) || 0,
      deportes: lista(t.deportes), fuentes: lista(t.fuentes), perfectas: Number(t.perfectas) || 0 },
    diario: { fecha: d.fecha || null, racha: Number(d.racha) || 0, mejorRacha: Number(d.mejorRacha) || 0,
      hechos: Number(d.hechos) || 0, puntos: Number(d.puntos) || 0, marcas: lista(d.marcas) },
    insignias: lista(g.insignias),
  };
}
function guardar() {
  try { localStorage.setItem(CLAVE, JSON.stringify(guardado)); } catch { /* sin almacenamiento, se juega igual */ }
}

// --- Construcción de pantallas: todo texto entra como nodo de texto ---
function el(etiqueta, props = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  for (const [k, v] of Object.entries(props)) {
    if (v == null || v === false) continue;
    if (k === "clic") nodo.addEventListener("click", v);
    else nodo.setAttribute(k, v === true ? "" : v);
  }
  nodo.append(...hijos.flat().filter((h) => h != null && h !== false));
  return nodo;
}
function mostrar(...hijos) {
  clearInterval(ticReloj);
  anuncio.textContent = "";
  pantalla.replaceChildren(...hijos.flat().filter(Boolean));
  window.scrollTo(0, 0);
  const foco = pantalla.querySelector("[tabindex='-1']");
  if (foco) foco.focus({ preventScroll: true });
}
const marcaQM = () => el("p", { class: "marca-qm" },
  el("img", { src: "marca/icon-192.png", alt: "", width: 36, height: 36 }), el("span", {}, "Quiero", el("b", {}, "Moverme")));
const boton = (texto, clic, clase = "boton") => el("button", { type: "button", class: clase, clic }, texto);
const conMiles = (n) => n.toLocaleString("es-AR");

// --- Partida ---
function mezclar(lista) {
  const r = [...lista];
  for (let i = r.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [r[i], r[j]] = [r[j], r[i]];
  }
  return r;
}
// Un deporte distinto por pregunta, salvo que no alcance.
function deportesDistintos(lista) {
  const deportes = new Set();
  const primero = [], resto = [];
  for (const p of lista) {
    (deportes.has(p.deporte) ? resto : primero).push(p);
    deportes.add(p.deporte);
  }
  return [...primero, ...resto].slice(0, LARGO);
}
// El desafío sale solo de la fecha de Argentina: con las mismas preguntas publicadas, es igual para todos.
const fechaHoy = (cuando = new Date()) => new Intl.DateTimeFormat("en-CA", { timeZone: "America/Argentina/Buenos_Aires" }).format(cuando);
const correrDia = (fecha, n) => new Date(Date.parse(`${fecha}T12:00:00Z`) + n * 864e5).toISOString().slice(0, 10);
const diaAnterior = (fecha) => correrDia(fecha, -1);
const diaSiguiente = (fecha) => correrDia(fecha, 1);
function revuelto(texto) { // FNV-1a con mezcla final: un orden fijo por fecha
  let h = 2166136261;
  for (let i = 0; i < texto.length; i++) h = Math.imul(h ^ texto.charCodeAt(i), 16777619);
  h = Math.imul(h ^ (h >>> 16), 2246822507);
  h = Math.imul(h ^ (h >>> 13), 3266489909);
  return (h ^ (h >>> 16)) >>> 0;
}
// Repasa los días desde el primero para preferir siempre las preguntas menos usadas.
const PRIMER_DIA = "2026-12-22";
const desafios = new Map();
function delDia(fecha) {
  if (!desafios.size) {
    const usos = new Map(datos.preguntas.map((p) => [p.id, 0]));
    const ultimo = fecha > PRIMER_DIA ? fecha : PRIMER_DIA;
    for (let dia = PRIMER_DIA; dia <= ultimo; dia = diaSiguiente(dia)) {
      const orden = datos.preguntas.map((p) => ({ p, usos: usos.get(p.id), h: revuelto(`${dia} ${p.id}`) }))
        .sort((a, b) => a.usos - b.usos || a.h - b.h || (a.p.id < b.p.id ? -1 : 1));
      const elegidas = deportesDistintos(orden.map((o) => o.p));
      elegidas.forEach((p) => usos.set(p.id, usos.get(p.id) + 1));
      desafios.set(dia, elegidas);
    }
  }
  if (!desafios.has(fecha)) { desafios.clear(); return delDia(fecha < PRIMER_DIA ? PRIMER_DIA : fecha); }
  return desafios.get(fecha);
}
function sortear() {
  const fuera = new Set([...guardado.jugadas, ...delDia(fechaHoy()).map((p) => p.id)]); // sin adelantar el desafío
  return deportesDistintos(mezclar(datos.preguntas.filter((p) => !fuera.has(p.id))));
}
function empezar(tipo) {
  const fecha = fechaHoy();
  if (tipo === "diario" && guardado.diario.fecha === fecha) return verInicio();
  const elegidas = tipo === "diario" ? delDia(fecha) : sortear();
  if (!elegidas.length) return verAgotado();
  guardado.partida = { tipo, fecha, ids: elegidas.map((p) => p.id), respuestas: [], puntos: [], i: 0,
    conReloj: !guardado.sinReloj, vence: null };
  guardar();
  verPregunta();
}
const enCurso = () => porId.get(guardado.partida.ids[guardado.partida.i]);
const segundosDe = (p) => Math.ceil((p.pregunta.length + p.opciones.join(" ").length) / LETRAS_POR_SEGUNDO) + PARA_RESPONDER;
const restan = () => Math.max(0, (guardado.partida.vence - Date.now()) / 1000);
const totalPuntos = (partida) => partida.puntos.reduce((a, b) => a + b, 0);

function puntosDe(acierto, conReloj, segundos) {
  if (!acierto) return 0;
  return PUNTOS_ACIERTO + (conReloj ? Math.round(PUNTOS_BONO * Math.min(1, segundos / PARA_RESPONDER)) : 0);
}
function responder(n) {
  const partida = guardado.partida;
  if (partida.respuestas[partida.i] != null) return;
  const p = enCurso();
  const segundos = partida.conReloj ? restan() : 0;
  if (partida.conReloj && segundos <= 0) n = SIN_RESPUESTA;
  clearInterval(ticReloj);
  partida.respuestas[partida.i] = n;
  partida.puntos[partida.i] = puntosDe(n === p.correcta, partida.conReloj, segundos);
  if (!guardado.jugadas.includes(p.id)) guardado.jugadas.push(p.id);
  const t = guardado.totales;
  t.puntos += partida.puntos[partida.i];
  if (n === p.correcta) {
    t.aciertos += 1;
    if (partida.puntos[partida.i] === PUNTOS_ACIERTO + PUNTOS_BONO) t.rapidas += 1;
    if (!t.deportes.includes(p.deporte)) t.deportes.push(p.deporte);
  }
  guardar();
  marcarRespuesta(p, n);
}
function siguiente() {
  const partida = guardado.partida;
  if (partida.i + 1 >= partida.ids.length) return verFinal();
  partida.i += 1;
  partida.vence = null;
  guardar();
  verPregunta();
}
// El vencimiento se guarda: recargar o salir no regala tiempo.
function andarReloj() {
  const partida = guardado.partida;
  const total = segundosDe(enCurso());
  if (!partida.vence) { partida.vence = Date.now() + total * 1000; guardar(); }
  const reloj = document.querySelector(".reloj");
  const pintar = () => {
    const s = restan();
    reloj.querySelector(".reloj-barra span").style.transform = `scaleX(${Math.min(1, s / total)})`;
    reloj.querySelector(".reloj-numero").textContent = `${Math.ceil(s)} s`;
    reloj.classList.toggle("apurate", s <= 5);
    if (s <= 5 && s > 0 && !anuncio.textContent) anuncio.textContent = "Quedan 5 segundos";
    if (s <= 0) responder(SIN_RESPUESTA);
  };
  ticReloj = setInterval(pintar, 200);
  pintar();
}

// --- Insignias: premian variedad, aciertos y revisar la fuente, no la cantidad de partidas ---
const INSIGNIAS = [
  { id: "debut", nombre: "Debut", como: "Completá un desafío del día", meta: 1, van: () => guardado.diario.hechos },
  { id: "ritmo", nombre: "Buen ritmo", como: "Hacé el desafío 3 días seguidos", meta: 3, van: () => guardado.diario.mejorRacha },
  { id: "constancia", nombre: "Constancia", como: "Hacé el desafío 7 días seguidos", meta: 7, van: () => guardado.diario.mejorRacha },
  { id: "perfecta", nombre: "Partida perfecta", como: `Acertá las ${LARGO} de una partida`, meta: 1, van: () => guardado.totales.perfectas },
  { id: "reflejos", nombre: "Reflejos", como: "Cobrá 20 bonos completos por rapidez", meta: 20, van: () => guardado.totales.rapidas },
  { id: "polideportivo", nombre: "Polideportivo", como: "Acertá en 25 deportes distintos", meta: 25, van: () => guardado.totales.deportes.length },
  { id: "cien", nombre: "Cien aciertos", como: "Llegá a 100 respuestas correctas", meta: 100, van: () => guardado.totales.aciertos },
  { id: "fuente", nombre: "Voy a la fuente", como: "Abrí la fuente de 10 respuestas", meta: 10, van: () => guardado.totales.fuentes.length },
];
function otorgar() {
  const nuevas = INSIGNIAS.filter((i) => !guardado.insignias.includes(i.id) && i.van() >= i.meta);
  guardado.insignias.push(...nuevas.map((i) => i.id));
  return nuevas;
}
// El aro de la marca: se completa con el avance.
function aro(i) {
  const ganada = guardado.insignias.includes(i.id);
  const van = Math.min(i.van(), i.meta);
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 64 64");
  svg.setAttribute("aria-hidden", "true");
  for (const clase of ["aro-fondo", "aro-avance"]) {
    const c = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    for (const [k, v] of Object.entries({ class: clase, cx: 32, cy: 32, r: 27, pathLength: 100 })) c.setAttribute(k, v);
    if (clase === "aro-avance") c.setAttribute("stroke-dasharray", `${ganada ? 100 : (100 * van) / i.meta} 100`);
    if (clase === "aro-fondo" || ganada || van) svg.append(c);
  }
  return el("li", { class: `insignia${ganada ? " ganada" : ""}` },
    el("span", { class: "aro" }, svg, el("span", { class: "aro-centro", "aria-hidden": "true" }, ganada ? "✓" : String(i.meta))),
    el("span", {}, el("strong", {}, i.nombre), el("span", { class: "como" }, ganada ? "Ganada" : i.como),
      !ganada && i.meta > 1 && el("span", { class: "como" }, `Vas ${van} de ${i.meta}`)));
}

// --- Pantallas ---
const portada = (...hijos) => el("div", { class: "portada" }, el("header", { class: "centro" }, marcaQM()), el("main", { class: "centro" }, hijos));

const rachaVigente = () => ([fechaHoy(), diaAnterior(fechaHoy())].includes(guardado.diario.fecha) ? guardado.diario.racha : 0);
const cuantos = (n, uno, varios) => `${conMiles(n)} ${n === 1 ? uno : varios}`;

function verInicio() {
  const hoy = fechaHoy();
  if (guardado.partida && guardado.partida.tipo === "diario" && guardado.partida.fecha !== hoy) { guardado.partida = null; guardar(); }
  const { partida, diario, totales } = guardado;
  const hecho = diario.fecha === hoy;
  const enDiario = partida && partida.tipo === "diario";
  const libre = partida && !enDiario
    ? boton(`Seguir la partida libre, ${partida.i + 1} de ${partida.ids.length}`, verPregunta, "boton claro")
    : boton("Jugar una partida libre", () => empezar("libre"), "boton claro");
  const botones = enDiario ? [boton(`Seguir el desafío, ${partida.i + 1} de ${partida.ids.length}`, verPregunta)]
    : hecho ? [libre, botonCompartir()]
      : [boton("Empezá el desafío del día", () => empezar("diario")), libre];
  const reloj = el("input", { type: "checkbox", id: "con-reloj", checked: !guardado.sinReloj });
  reloj.addEventListener("change", () => { guardado.sinReloj = !reloj.checked; guardar(); });
  const racha = rachaVigente();
  const dato = (n, texto) => el("li", {}, el("strong", {}, conMiles(n)), el("span", {}, texto));
  mostrar(portada(
    el("h1", { tabindex: "-1" }, "¿Cuánto sabés de deporte?"),
    el("p", { class: "bajada" }, hecho
      ? `Ya hiciste el desafío de hoy: ${aciertosDe(diario.marcas)} de ${diario.marcas.length} y ${conMiles(diario.puntos)} puntos. Mañana hay otro.`
      : `Cada día, un desafío de ${LARGO} preguntas de deportes distintos, las mismas para todos.`),
    el("div", { class: "fila" }, botones),
    !enDiario && el("label", { class: "con-reloj" }, reloj, el("span", {}, "Contra reloj: cuanto antes acertás, más puntos sumás")),
    totales.puntos > 0 && el("ul", { class: "datos" },
      dato(totales.puntos, "puntos en total"), dato(racha, racha === 1 ? "día seguido" : "días seguidos"),
      dato(guardado.insignias.length, guardado.insignias.length === 1 ? "insignia" : "insignias"))),
  el("section", { class: "centro vitrina", "aria-labelledby": "vitrina" },
    el("h2", { class: "seccion", id: "vitrina" }, "Tus insignias"),
    el("ul", { class: "insignias" }, INSIGNIAS.map(aro)),
    el("p", {}, boton("Sobre las preguntas", verSobre, "enlace"))));
}

const aciertosDe = (marcas) => marcas.filter(Boolean).length;
function botonCompartir() {
  const b = boton("Compartir el resultado", async () => {
    const { fecha, marcas, puntos } = guardado.diario;
    const [, mes, dia] = fecha.split("-");
    const text = `¿Cuánto sabés de deporte?\nDesafío del ${Number(dia)}/${Number(mes)}: ${aciertosDe(marcas)} de ${marcas.length}, ${conMiles(puntos)} puntos\n${marcas.map((m) => (m ? "🟦" : "⬜")).join("")}`;
    try {
      if (navigator.share) await navigator.share({ text });
      else { await navigator.clipboard.writeText(text); b.textContent = "Resultado copiado"; }
    } catch (e) { if (e.name !== "AbortError") b.textContent = "El navegador no dejó compartir"; }
  }, "boton claro");
  return b;
}

function verPregunta() {
  const partida = guardado.partida;
  const p = enCurso();
  const respondida = partida.respuestas[partida.i];
  mostrar(el("div", { class: "juego" },
    el("header", { class: "franja" }, el("div", { class: "centro" },
      el("div", { class: "franja-datos" },
        el("div", {}, el("p", { class: "deporte" }, p.deporte),
          el("p", { class: "avance" }, `${partida.tipo === "diario" ? "Desafío del día, pregunta" : "Pregunta"} ${partida.i + 1} de ${partida.ids.length}`)),
        el("p", { class: "puntos", id: "puntos" }, `${conMiles(totalPuntos(partida))} puntos`)),
      partida.conReloj && el("div", { class: "reloj", role: "timer", "aria-label": "Tiempo para responder" },
        el("div", { class: "reloj-barra" }, el("span")), el("span", { class: "reloj-numero" })))),
    el("main", { class: "centro" },
      el("h1", { class: "pregunta", tabindex: "-1" }, p.pregunta),
      el("ol", { class: "opciones" }, p.opciones.map((texto, n) => el("li", {},
        el("button", { type: "button", class: "opcion", clic: () => responder(n) }, el("span", {}, texto))))),
      el("div", { id: "despues" }),
      el("div", { class: "barra" }, boton("Salir", verInicio, "enlace"),
        el("button", { type: "button", class: "boton", id: "siguiente", hidden: true, clic: siguiente },
          partida.i + 1 === partida.ids.length ? "Ver el resultado" : "Siguiente")))));
  if (respondida != null) marcarRespuesta(p, respondida);
  else if (partida.conReloj) andarReloj();
}

function enlaceFuente(p) {
  const abrir = () => {
    const vistas = guardado.totales.fuentes;
    if (!vistas.includes(p.id)) { vistas.push(p.id); guardar(); }
  };
  return el("a", { href: p.fuente.url_version, target: "_blank", rel: "noopener noreferrer", clic: abrir },
    `Ver la fuente: ${p.fuente.titulo}`);
}
function marcarRespuesta(p, n) {
  const partida = guardado.partida;
  const ganados = partida.puntos[partida.i];
  let seguidas = 0;
  while (partida.puntos[partida.i - seguidas] > 0) seguidas += 1;
  const reloj = document.querySelector(".reloj");
  if (reloj) reloj.hidden = true;
  document.getElementById("puntos").textContent = `${conMiles(totalPuntos(partida))} puntos`;
  document.querySelectorAll(".opcion").forEach((b, k) => {
    b.setAttribute("aria-disabled", "true");
    if (k === p.correcta) { b.classList.add("bien"); b.append(el("span", { class: "marca" }, k === n ? "✓ Tu respuesta" : "✓ Correcta")); }
    else if (k === n) { b.classList.add("mal"); b.append(el("span", { class: "marca" }, "✗ Tu respuesta")); }
  });
  const cita = el("blockquote", {}, `«${p.evidencia}»`);
  const titulo = el("h2", { tabindex: "-1" }, 
    n === p.correcta ? "¡Correcto!" : n === SIN_RESPUESTA ? `Se acabó el tiempo. Era: ${p.opciones[p.correcta]}` : `Era: ${p.opciones[p.correcta]}`,
    ganados > 0 && el("span", { class: "ganados" }, `+${ganados} puntos${seguidas > 1 ? `, ${seguidas} seguidas` : ""}`));
  const resultado = el("section", { class: "resultado" }, titulo,
    p.explicacion && el("p", {}, p.explicacion),
    el("div", { class: "fuente" },
      p.evidencia.length > 320 ? el("details", {}, el("summary", {}, "Lo que dice Wikipedia"), cita)
        : [el("p", {}, "Lo que dice Wikipedia:"), cita],
      enlaceFuente(p)),
    avisoError(p));
  document.getElementById("despues").replaceChildren(resultado);
  document.getElementById("siguiente").hidden = false;
  titulo.focus({ preventScroll: true });
  resultado.scrollIntoView({ block: "nearest" });
}

function avisoError(p) {
  const caja = el("div", { class: "aviso" });
  const abrir = el("button", { type: "button", class: "enlace", clic: () => {
    const select = el("select", { id: "motivo" }, MOTIVOS.map((m) => el("option", {}, m)));
    caja.replaceChildren(el("label", { for: "motivo" }, "¿Qué está mal?"), select,
      el("button", { type: "button", class: "boton claro", clic: () => {
        guardado.avisos = guardado.avisos.filter((a) => a.id !== p.id);
        guardado.avisos.push({ id: p.id, motivo: select.value, pregunta: p.pregunta });
        guardar();
        const listo = el("p", { tabindex: "-1" }, "Aviso guardado en este navegador. Podés copiarlo desde «Sobre las preguntas».");
        caja.replaceChildren(listo);
        listo.focus();
      } }, "Guardar el aviso"));
    select.focus();
  } }, "Avisar de un error");
  caja.append(abrir);
  return caja;
}

function fraseFinal(aciertos, total) {
  const parte = aciertos / total;
  if (parte >= 0.9) return "¡Sabés un montón de deporte!";
  if (parte >= 0.7) return "Sabés bastante de deporte";
  if (parte >= 0.4) return "Vas bien, te falta ritmo";
  return "Recién estás entrando en calor";
}
function verFinal() {
  const partida = guardado.partida;
  const jugadas = partida.ids.map((id, k) => ({ p: porId.get(id), n: partida.respuestas[k] }));
  const aciertos = jugadas.filter(({ p, n }) => n === p.correcta).length;
  const puntos = totalPuntos(partida);
  const anterior = guardado.mejor;
  const esMarca = partida.conReloj && puntos > anterior;
  if (esMarca) guardado.mejor = puntos;
  if (aciertos === LARGO) guardado.totales.perfectas += 1;
  const esDiario = partida.tipo === "diario";
  if (esDiario && guardado.diario.fecha !== partida.fecha) {
    const d = guardado.diario;
    d.racha = d.fecha === diaAnterior(partida.fecha) ? d.racha + 1 : 1;
    d.mejorRacha = Math.max(d.mejorRacha, d.racha);
    d.hechos += 1;
    Object.assign(d, { fecha: partida.fecha, puntos, marcas: jugadas.map(({ p, n }) => n === p.correcta) });
  }
  const nuevas = otorgar();
  guardado.partida = null;
  guardar();
  const item = ({ p, n }) => el("li", {},
    el("p", { class: "enunciado" }, p.pregunta),
    n !== p.correcta && el("p", { class: "falla" }, n === SIN_RESPUESTA ? "✗ Se acabó el tiempo" : `✗ Respondiste ${p.opciones[n]}`),
    el("p", { class: "acierto" }, `✓ ${p.opciones[p.correcta]}`),
    enlaceFuente(p));
  const seccion = (titulo, lista) => lista.length
    ? [el("h2", { class: "seccion" }, titulo), el("ul", { class: "repaso" }, lista.map(item))] : [];
  const nota = esDiario ? `Desafío del día completo. Llevás ${cuantos(guardado.diario.racha, "día seguido", "días seguidos")}.`
    : !partida.conReloj ? "Jugaste sin reloj: no cuenta para tu mejor partida."
    : esMarca ? (anterior ? `Es tu mejor partida. La anterior era de ${conMiles(anterior)}.` : "Es tu primera marca. Tratá de superarla.")
      : `Tu mejor partida: ${conMiles(anterior)} puntos.`;
  mostrar(el("div", { class: "final" },
    el("header", { class: "franja quieta" }, el("div", { class: "centro" }, marcaQM(),
      el("h1", { tabindex: "-1" }, fraseFinal(aciertos, jugadas.length)),
      el("p", { class: "total" }, `${conMiles(puntos)} puntos, ${aciertos} de ${jugadas.length} correctas`),
      el("p", { class: "nota" }, nota))),
    el("main", { class: "centro" },
      nuevas.length > 0 && el("section", { class: "premio" },
        el("h2", {}, nuevas.length === 1 ? "Ganaste una insignia" : `Ganaste ${nuevas.length} insignias`),
        el("ul", { class: "insignias" }, nuevas.map(aro))),
      el("div", { class: "fila" }, esDiario ? [boton("Volver al inicio", verInicio), botonCompartir()]
        : [boton("Jugar otra", () => empezar("libre")), boton("Volver al inicio", verInicio, "boton claro")]),
      seccion("Para repasar", jugadas.filter(({ p, n }) => n !== p.correcta)),
      seccion("Las que acertaste", jugadas.filter(({ p, n }) => n === p.correcta)))));
}

function verAgotado() {
  mostrar(portada(
    el("h1", { tabindex: "-1" }, "Ya respondiste todas"),
    el("p", { class: "bajada" }, `Eran ${conMiles(datos.preguntas.length)}. Podés volver a jugarlas desde el principio.`),
    el("div", { class: "fila" },
      boton("Volver a empezar", () => { guardado.jugadas = []; empezar("libre"); }),
      boton("Volver al inicio", verInicio, "boton claro"))));
}

function verSobre() {
  const n = guardado.avisos.length;
  const copiar = el("button", { type: "button", class: "boton claro", clic: async () => {
    try {
      await navigator.clipboard.writeText(guardado.avisos.map((a) => `${a.id}: ${a.motivo}. ${a.pregunta}`).join("\n"));
      copiar.textContent = "Avisos copiados";
    } catch { copiar.textContent = "El navegador no dejó copiar"; }
  } }, n === 1 ? "Copiar 1 aviso" : `Copiar ${n} avisos`);
  mostrar(el("div", { class: "final" },
    el("header", { class: "franja quieta" }, el("div", { class: "centro" }, marcaQM(), el("h1", { tabindex: "-1" }, "Sobre las preguntas"))),
    el("main", { class: "centro texto" },
      el("p", {}, "Las escribe una inteligencia artificial a partir de artículos de Wikipedia en español, y una persona aprueba cada una antes de que aparezca acá."),
      el("p", {}, "El enlace de cada respuesta abre la versión exacta del artículo que se usó. Si el artículo cambió después, la versión actual puede decir otra cosa."),
      el("p", {}, "Las citas son de Wikipedia y sus autores, con licencia ",
        el("a", { href: "https://creativecommons.org/licenses/by-sa/4.0/deed.es", target: "_blank", rel: "noopener noreferrer" }, "CC BY-SA 4.0"), "."),
      el("p", {}, `Cada acierto vale ${PUNTOS_ACIERTO} puntos, más un bono de hasta ${PUNTOS_BONO} según lo rápido que respondas. El reloj da más tiempo a las preguntas más largas: primero cuenta lo que lleva leerla, sin descontar puntos, y después quedan ${PARA_RESPONDER} segundos.`),
      el("div", { class: "fila" }, boton("Volver al inicio", verInicio), n > 0 && copiar))));
}

function verFalla() {
  mostrar(portada(
    el("h1", { tabindex: "-1" }, "No se cargaron las preguntas"),
    el("p", { class: "bajada" }, "Fijate que el juego siga abierto en la terminal con «python -m juego»."),
    el("div", { class: "fila" }, boton("Reintentar", cargar))));
}

document.addEventListener("keydown", (e) => {
  if (!document.querySelector(".juego")) return;
  if (e.repeat || e.ctrlKey || e.altKey || e.metaKey || e.target.closest("select, input, textarea")) return;
  if (/^[1-4]$/.test(e.key)) responder(Number(e.key) - 1);
  else if (e.key === "Enter" && !e.target.closest("button, a, summary")
    && guardado.partida.respuestas[guardado.partida.i] != null) { e.preventDefault(); siguiente(); }
});

async function cargar() {
  try {
    const r = await fetch("datos/preguntas.json");
    if (!r.ok) throw new Error(r.status);
    datos = await r.json();
  } catch { return verFalla(); }
  porId = new Map(datos.preguntas.map((p) => [p.id, p]));
  // Una partida vieja puede incluir preguntas que ya no están publicadas.
  if (guardado.partida && !guardado.partida.ids.every((id) => porId.has(id))) { guardado.partida = null; guardar(); }
  verInicio();
}
cargar();
