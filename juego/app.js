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
  const vacio = { jugadas: [], partida: null, avisos: [], mejor: 0 };
  try {
    const g = JSON.parse(localStorage.getItem(CLAVE)) || {};
    return {
      jugadas: Array.isArray(g.jugadas) ? g.jugadas : [],
      partida: g.partida && Array.isArray(g.partida.ids) && Array.isArray(g.partida.puntos) ? g.partida : null,
      avisos: Array.isArray(g.avisos) ? g.avisos : [],
      mejor: Number(g.mejor) || 0,
    };
  } catch { return vacio; }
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
function sortear() {
  const jugadas = new Set(guardado.jugadas);
  const libres = mezclar(datos.preguntas.filter((p) => !jugadas.has(p.id)));
  const deportes = new Set();
  const primero = [], resto = []; // un deporte distinto por pregunta, salvo que no alcance
  for (const p of libres) {
    (deportes.has(p.deporte) ? resto : primero).push(p);
    deportes.add(p.deporte);
  }
  return [...primero, ...resto].slice(0, LARGO);
}
function empezar(conReloj = true) {
  const elegidas = sortear();
  if (!elegidas.length) return verAgotado();
  guardado.partida = { ids: elegidas.map((p) => p.id), respuestas: [], puntos: [], i: 0, conReloj, vence: null };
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

// --- Pantallas ---
const portada = (...hijos) => el("div", { class: "portada" }, el("header", { class: "centro" }, marcaQM()), el("main", { class: "centro" }, hijos));

function verInicio() {
  const partida = guardado.partida;
  mostrar(portada(
    el("h1", { tabindex: "-1" }, "¿Cuánto sabés de deporte?"),
    el("p", { class: "bajada" }, `${LARGO} preguntas de deportes distintos, contra reloj. Cuanto antes acertás, más puntos sumás.`),
    guardado.mejor > 0 && el("p", { class: "mejor" }, `Tu mejor partida: ${conMiles(guardado.mejor)} puntos`),
    el("div", { class: "fila" }, partida
      ? [boton(`Seguir en la pregunta ${partida.i + 1} de ${partida.ids.length}`, verPregunta), boton("Empezar otra", () => empezar(), "boton claro")]
      : [boton("Jugar", () => empezar()), boton("Jugar sin reloj", () => empezar(false), "boton claro")]),
    el("p", { class: "fila" }, boton("Sobre las preguntas", verSobre, "enlace"))));
}

function verPregunta() {
  const partida = guardado.partida;
  const p = enCurso();
  const respondida = partida.respuestas[partida.i];
  mostrar(el("div", { class: "juego" },
    el("header", { class: "franja" }, el("div", { class: "centro" },
      el("div", { class: "franja-datos" },
        el("div", {}, el("p", { class: "deporte" }, p.deporte),
          el("p", { class: "avance" }, `Pregunta ${partida.i + 1} de ${partida.ids.length}`)),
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
  return el("a", { href: p.fuente.url_version, target: "_blank", rel: "noopener noreferrer" },
    `Ver la fuente: ${p.fuente.titulo}`);
}
function marcarRespuesta(p, n) {
  const partida = guardado.partida;
  const ganados = partida.puntos[partida.i];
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
    ganados > 0 && el("span", { class: "ganados" }, `+${ganados} puntos`));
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
  guardado.partida = null;
  guardar();
  const item = ({ p, n }) => el("li", {},
    el("p", { class: "enunciado" }, p.pregunta),
    n !== p.correcta && el("p", { class: "falla" }, n === SIN_RESPUESTA ? "✗ Se acabó el tiempo" : `✗ Respondiste ${p.opciones[n]}`),
    el("p", { class: "acierto" }, `✓ ${p.opciones[p.correcta]}`),
    enlaceFuente(p));
  const seccion = (titulo, lista) => lista.length
    ? [el("h2", { class: "seccion" }, titulo), el("ul", { class: "repaso" }, lista.map(item))] : [];
  const nota = !partida.conReloj ? "Jugaste sin reloj: no cuenta para tu mejor partida."
    : esMarca ? (anterior ? `Es tu mejor partida. La anterior era de ${conMiles(anterior)}.` : "Es tu primera marca. Tratá de superarla.")
      : `Tu mejor partida: ${conMiles(anterior)} puntos.`;
  mostrar(el("div", { class: "final" },
    el("header", { class: "franja quieta" }, el("div", { class: "centro" }, marcaQM(),
      el("h1", { tabindex: "-1" }, fraseFinal(aciertos, jugadas.length)),
      el("p", { class: "total" }, `${conMiles(puntos)} puntos, ${aciertos} de ${jugadas.length} correctas`),
      el("p", { class: "nota" }, nota))),
    el("main", { class: "centro" },
      el("div", { class: "fila" }, boton("Jugar otra vez", () => empezar(partida.conReloj)), boton("Volver al inicio", verInicio, "boton claro")),
      seccion("Para repasar", jugadas.filter(({ p, n }) => n !== p.correcta)),
      seccion("Las que acertaste", jugadas.filter(({ p, n }) => n === p.correcta)))));
}

function verAgotado() {
  mostrar(portada(
    el("h1", { tabindex: "-1" }, "Ya respondiste todas"),
    el("p", { class: "bajada" }, `Eran ${conMiles(datos.preguntas.length)}. Podés volver a jugarlas desde el principio.`),
    el("div", { class: "fila" },
      boton("Volver a empezar", () => { guardado.jugadas = []; empezar(); }),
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
