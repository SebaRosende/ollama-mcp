"use strict";
const LARGO = 10;
const CLAVE = "trivia-deportiva";
const MOTIVOS = ["La respuesta marcada no es correcta", "Hay más de una respuesta correcta",
  "La pregunta no se entiende", "El dato quedó viejo", "La fuente no lo dice"];
const pantalla = document.getElementById("pantalla");
const panelCancha = document.getElementById("cancha");
const ancha = window.matchMedia("(min-width: 60rem)");

let datos = null;
let porId = new Map();
let superficieActual = null;
let guardado = leer();

// --- Lo que se recuerda en este navegador ---
function leer() {
  const vacio = { jugadas: [], partida: null, avisos: [] };
  try {
    const g = JSON.parse(localStorage.getItem(CLAVE)) || {};
    return {
      jugadas: Array.isArray(g.jugadas) ? g.jugadas : [],
      partida: g.partida && Array.isArray(g.partida.ids) && Array.isArray(g.partida.respuestas) ? g.partida : null,
      avisos: Array.isArray(g.avisos) ? g.avisos : [],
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
function mostrar(modo, ...hijos) {
  document.body.className = modo;
  if (modo !== "partida") superficieActual = null;
  pantalla.replaceChildren(...hijos.flat().filter(Boolean));
  window.scrollTo(0, 0);
  const foco = pantalla.querySelector("[tabindex='-1']");
  if (foco) foco.focus({ preventScroll: true });
}
function ponerCancha(superficie, marcar = true) {
  if (marcar && superficie === superficieActual) return;
  superficieActual = superficie;
  const { svg, color } = Canchas.dibujar(superficie, ancha.matches);
  if (marcar) {
    svg.classList.add("marcar");
    setTimeout(() => svg.classList.remove("marcar"), 700); // terminada, queda el trazo completo
  }
  panelCancha.style.backgroundColor = color;
  panelCancha.replaceChildren(svg);
}
ancha.addEventListener("change", () => { if (superficieActual) ponerCancha(superficieActual, false); });

// --- Partida ---
const delGrupo = (grupo) => datos.preguntas.filter((p) => grupo === "todos" || p.grupo === grupo);
const nombreGrupo = (grupo) => (datos.grupos.find((g) => g.id === grupo) || { nombre: "Todos los deportes" }).nombre;

function mezclar(lista) {
  const r = [...lista];
  for (let i = r.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [r[i], r[j]] = [r[j], r[i]];
  }
  return r;
}
function sortear(grupo) {
  const jugadas = new Set(guardado.jugadas);
  const libres = mezclar(delGrupo(grupo).filter((p) => !jugadas.has(p.id)));
  const titulos = new Set();
  const primero = [], resto = []; // un artículo por partida, salvo que no alcance
  for (const p of libres) {
    (titulos.has(p.fuente.titulo) ? resto : primero).push(p);
    titulos.add(p.fuente.titulo);
  }
  return [...primero, ...resto].slice(0, LARGO);
}
function empezar(grupo) {
  const elegidas = sortear(grupo);
  if (!elegidas.length) return verAgotado(grupo);
  guardado.partida = { grupo, ids: elegidas.map((p) => p.id), respuestas: [], i: 0 };
  guardar();
  verPregunta();
}
function responder(n) {
  const partida = guardado.partida;
  if (partida.respuestas[partida.i] != null) return;
  const p = porId.get(partida.ids[partida.i]);
  partida.respuestas[partida.i] = n;
  if (!guardado.jugadas.includes(p.id)) guardado.jugadas.push(p.id);
  guardar();
  marcarRespuesta(p, n);
}
function siguiente() {
  const partida = guardado.partida;
  if (partida.i + 1 >= partida.ids.length) return verFinal();
  partida.i += 1;
  guardar();
  verPregunta();
}

// --- Pantallas ---
function botonGrupo(id, nombre, total, ...superficies) {
  const dibujo = el("span", { class: "dibujo" }, superficies.map((s) => {
    const { svg, color } = Canchas.dibujar(s, superficies.length > 1);
    svg.style.backgroundColor = color;
    return svg;
  }));
  return el("li", {}, el("button", { type: "button", class: "grupo", "data-grupo": id, clic: () => empezar(id) },
    dibujo, el("strong", {}, nombre), el("span", { class: "cuantas" }, `${total} preguntas`)));
}
const SUPERFICIE_GRUPO = { futbol: "futbol", basquet: "basquet", rugby: "rugby", raquetas: "tenis", hockey: "hockey",
  voley: "voley", motor: "asfalto", combate: "ring", agua: "pileta", pista: "pista" };

function verInicio() {
  const partida = guardado.partida;
  mostrar("inicio",
    el("h1", { class: "titulo", tabindex: "-1" }, "Elige tu cancha"),
    el("p", { class: "bajada" }, `Son ${LARGO} preguntas, sin reloj. Después de cada respuesta puedes ver de dónde sale.`),
    partida && el("section", { class: "seguir", "aria-label": "Partida sin terminar" },
      el("p", {}, `Tienes una partida sin terminar: ${nombreGrupo(partida.grupo)}, pregunta ${partida.i + 1} de ${partida.ids.length}.`),
      el("button", { type: "button", class: "boton", clic: verPregunta }, "Seguir la partida")),
    el("ul", { class: "grupos" },
      botonGrupo("todos", "Todos los deportes", datos.preguntas.length,
        "futbol", "basquet", "tenis", "pileta", "pista", "asfalto"),
      datos.grupos.map((g) => botonGrupo(g.id, g.nombre, g.total, SUPERFICIE_GRUPO[g.id]))),
    el("p", { class: "pie" }, el("button", { type: "button", class: "enlace", clic: verSobre }, "Sobre las preguntas")));
}

function verPregunta() {
  const partida = guardado.partida;
  const p = porId.get(partida.ids[partida.i]);
  mostrar("partida",
    el("div", { class: "encabezado" },
      el("p", { class: "deporte" }, p.deporte),
      el("p", { class: "avance" }, `${partida.i + 1} de ${partida.ids.length}`)),
    p.tipo_tema && el("p", { class: "tipo" }, p.tipo_tema),
    el("h1", { class: "pregunta", tabindex: "-1" }, p.pregunta),
    el("ol", { class: "opciones" }, p.opciones.map((texto, n) =>
      el("li", {}, el("button", { type: "button", class: "opcion", clic: () => responder(n) }, el("span", {}, texto))))),
    el("div", { id: "despues" }),
    el("div", { class: "barra" },
      el("button", { type: "button", class: "enlace", clic: verInicio }, "Salir"),
      el("button", { type: "button", class: "boton", id: "siguiente", hidden: true, clic: siguiente },
        partida.i + 1 === partida.ids.length ? "Ver el resultado" : "Siguiente")));
  ponerCancha(p.superficie);
  if (partida.respuestas[partida.i] != null) marcarRespuesta(p, partida.respuestas[partida.i]);
}

function enlaceFuente(p) {
  return el("a", { href: p.fuente.url_version, target: "_blank", rel: "noopener noreferrer" },
    `Ver la fuente: ${p.fuente.titulo}`);
}
function marcarRespuesta(p, n) {
  document.querySelectorAll(".opcion").forEach((b, k) => {
    b.setAttribute("aria-disabled", "true");
    if (k === p.correcta) { b.classList.add("bien"); b.append(el("span", { class: "marca" }, k === n ? "✓ Tu respuesta" : "✓ Correcta")); }
    else if (k === n) { b.classList.add("mal"); b.append(el("span", { class: "marca" }, "✗ Tu respuesta")); }
  });
  const cita = el("blockquote", {}, `«${p.evidencia}»`);
  const titulo = el("h2", { tabindex: "-1" }, n === p.correcta ? "Correcto" : `Era ${p.opciones[p.correcta]}`);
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
        const listo = el("p", { tabindex: "-1" }, "Aviso guardado en este navegador. Puedes copiarlo desde «Sobre las preguntas».");
        caja.replaceChildren(listo);
        listo.focus();
      } }, "Guardar el aviso"));
    select.focus();
  } }, "Avisar de un error");
  caja.append(abrir);
  return caja;
}

function verFinal() {
  const partida = guardado.partida;
  const jugadas = partida.ids.map((id, k) => ({ p: porId.get(id), n: partida.respuestas[k] }));
  const aciertos = jugadas.filter(({ p, n }) => n === p.correcta).length;
  const grupo = partida.grupo;
  guardado.partida = null;
  guardar();
  const item = ({ p, n }) => el("li", {},
    el("p", { class: "enunciado" }, p.pregunta),
    n !== p.correcta && el("p", { class: "falla" }, `✗ Respondiste ${p.opciones[n]}`),
    el("p", { class: "acierto" }, `✓ ${p.opciones[p.correcta]}`),
    enlaceFuente(p));
  const seccion = (titulo, lista) => lista.length
    ? [el("h2", { class: "seccion" }, titulo), el("ul", { class: "repaso" }, lista.map(item))] : [];
  mostrar("partida",
    el("p", { class: "tipo" }, nombreGrupo(grupo)),
    el("h1", { class: "titulo", tabindex: "-1" }, `${aciertos} de ${jugadas.length}`),
    el("div", { class: "fila" },
      el("button", { type: "button", class: "boton", clic: () => empezar(grupo) }, "Jugar otra vez"),
      el("button", { type: "button", class: "boton claro", clic: verInicio }, "Cambiar de deporte")),
    seccion("Para repasar", jugadas.filter(({ p, n }) => n !== p.correcta)),
    seccion("Las que acertaste", jugadas.filter(({ p, n }) => n === p.correcta)));
}

function verAgotado(grupo) {
  mostrar("inicio",
    el("h1", { class: "titulo", tabindex: "-1" }, "No quedan preguntas nuevas"),
    el("p", { class: "bajada" }, `Ya respondiste todas las de ${nombreGrupo(grupo)}.`),
    el("div", { class: "fila" },
      el("button", { type: "button", class: "boton", clic: () => {
        const ids = new Set(delGrupo(grupo).map((p) => p.id));
        guardado.jugadas = guardado.jugadas.filter((id) => !ids.has(id));
        empezar(grupo);
      } }, "Volver a empezar"),
      el("button", { type: "button", class: "boton claro", clic: verInicio }, "Elegir otro deporte")));
}

function verSobre() {
  const n = guardado.avisos.length;
  const copiar = el("button", { type: "button", class: "boton claro", clic: async () => {
    try {
      await navigator.clipboard.writeText(guardado.avisos.map((a) => `${a.id}: ${a.motivo}. ${a.pregunta}`).join("\n"));
      copiar.textContent = "Avisos copiados";
    } catch { copiar.textContent = "El navegador no dejó copiar"; }
  } }, n === 1 ? "Copiar 1 aviso" : `Copiar ${n} avisos`);
  mostrar("inicio", el("div", { class: "texto" },
    el("h1", { class: "titulo", tabindex: "-1" }, "Sobre las preguntas"),
    el("p", {}, "Las escribe una inteligencia artificial a partir de artículos de Wikipedia en español, y una persona aprueba cada una antes de que aparezca aquí."),
    el("p", {}, "El enlace de cada respuesta abre la versión exacta del artículo que se usó. Si el artículo cambió después, la versión actual puede decir otra cosa."),
    el("p", {}, "Las citas son de Wikipedia y sus autores, con licencia ",
      el("a", { href: "https://creativecommons.org/licenses/by-sa/4.0/deed.es", target: "_blank", rel: "noopener noreferrer" }, "CC BY-SA 4.0"), "."),
    el("div", { class: "fila" },
      el("button", { type: "button", class: "boton", clic: verInicio }, "Volver a los deportes"), n > 0 && copiar)));
}

function verFalla() {
  mostrar("inicio",
    el("h1", { class: "titulo", tabindex: "-1" }, "No se cargaron las preguntas"),
    el("p", { class: "bajada" }, "Comprueba que el juego siga abierto en la terminal con «python -m juego»."),
    el("div", { class: "fila" }, el("button", { type: "button", class: "boton", clic: cargar }, "Reintentar")));
}

document.addEventListener("keydown", (e) => {
  if (!document.body.classList.contains("partida") || !guardado.partida) return;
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
