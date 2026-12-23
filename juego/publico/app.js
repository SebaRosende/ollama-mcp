"use strict";
const SIN_RESPUESTA = -1;
const MOTIVOS = ["La respuesta marcada no es correcta", "Hay más de una respuesta correcta",
  "La pregunta no se entiende", "El dato quedó viejo", "La fuente no lo dice"];
const pantalla = document.getElementById("pantalla");
const anuncio = document.getElementById("anuncio");
const quieto = window.matchMedia("(prefers-reduced-motion: reduce)");

let vista = 0;        // cambia con cada pantalla: lo que llega tarde de la anterior se descarta
let relojes = [];
let ronda = null;     // pregunta en pantalla: { q, vence, r }

// --- Memoria del navegador: solo la clave del jugador y los avisos ---
function leer(clave, porDefecto) {
  try { return JSON.parse(localStorage.getItem(clave)) ?? porDefecto; } catch { return porDefecto; }
}
function guardar(clave, valor) {
  try { localStorage.setItem(clave, JSON.stringify(valor)); } catch { /* se sigue jugando */ }
}
let clave = leer("trivia-clave", null);
let avisos = leer("trivia-avisos", []);

// --- Servidor ---
class Rechazo extends Error {}
async function api(ruta, cuerpo) {
  const r = await fetch(`/api/${ruta}`, {
    method: cuerpo ? "POST" : "GET",
    headers: { ...(cuerpo && { "Content-Type": "application/json" }), ...(clave && { "X-Jugador": clave }) },
    body: cuerpo && JSON.stringify(cuerpo),
  });
  const datos = await r.json();
  if (!r.ok) throw new Rechazo(datos.error);
  return datos;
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
function svg(etiqueta, props, ...hijos) {
  const nodo = document.createElementNS("http://www.w3.org/2000/svg", etiqueta);
  for (const [k, v] of Object.entries(props)) nodo.setAttribute(k, v);
  nodo.append(...hijos);
  return nodo;
}
function cadaTanto(ms, f) { relojes.push(setInterval(f, ms)); f(); }
function mostrar(...hijos) {
  vista += 1;
  relojes.forEach(clearInterval);
  relojes = [];
  ronda = null;
  anuncio.textContent = "";
  pantalla.replaceChildren(...hijos.flat().filter(Boolean));
  window.scrollTo(0, 0);
  const foco = pantalla.querySelector("[tabindex='-1']");
  if (foco) foco.focus({ preventScroll: true });
}
const boton = (texto, clic, clase = "boton") => el("button", { type: "button", class: clase, clic }, texto);
const conMiles = (n) => n.toLocaleString("es-AR");
const cuantos = (n, uno, varios) => `${conMiles(n)} ${n === 1 ? uno : varios}`;
const portada = (...hijos) => el("div", { class: "portada" }, el("header", { class: "centro cabecera" }, marcaQM(), botonSonido()), el("main", { class: "centro" }, hijos));
const marcaQM = () => el("p", { class: "marca-qm" },
  el("img", { src: "marca/icon-192.png", alt: "", width: 36, height: 36 }), el("span", {}, "Quiero", el("b", {}, "Moverme")));

function botonSonido() {
  const dibujo = () => svg("svg", { viewBox: "0 0 24 24", "aria-hidden": "true" },
    svg("path", { d: "M4 9.5v5h3.5L12 18.5v-13L7.5 9.5z", class: "lleno" }),
    svg("path", { d: Sonidos.activo ? "M15 9a4 4 0 0 1 0 6M17.5 6.5a8 8 0 0 1 0 11" : "M15.5 9.5l5 5M20.5 9.5l-5 5" }));
  const b = el("button", { type: "button", class: "sonido", "aria-label": "Sonido", "aria-pressed": String(Sonidos.activo), clic: () => {
    b.setAttribute("aria-pressed", String(Sonidos.alternar()));
    b.replaceChildren(dibujo());
    Sonidos.tocar("marca");
  } }, dibujo());
  return b;
}

// --- Animaciones: todas responden a algo que hizo la persona; con «reducir movimiento» no corren ---
function contar(nodo, desde, hasta, texto) {
  if (quieto.matches || desde === hasta) { nodo.textContent = texto(hasta); return; }
  const inicio = performance.now();
  const paso = (t) => {
    const k = Math.min(1, (t - inicio) / 600);
    nodo.textContent = texto(Math.round(desde + (hasta - desde) * (1 - (1 - k) ** 3)));
    if (k < 1 && nodo.isConnected) requestAnimationFrame(paso);
  };
  requestAnimationFrame(paso);
}
function festejar() {
  if (quieto.matches) return;
  const lienzo = el("canvas", { class: "festejo", "aria-hidden": "true" });
  lienzo.width = innerWidth;
  lienzo.height = innerHeight;
  document.body.append(lienzo);
  const c = lienzo.getContext("2d");
  const colores = ["#38bdf8", "#7dd3fc", "#0369a1", "#fbbf24"];
  const piezas = Array.from({ length: 70 }, (_, i) => ({ x: innerWidth * Math.random(), y: -20 - 160 * Math.random(),
    vx: 60 * (Math.random() - 0.5), vy: 190 + 200 * Math.random(), r: 5 + 6 * Math.random(), giro: 6 * Math.random(), color: colores[i % 4], aro: i % 2 }));
  const inicio = performance.now();
  let previo = inicio;
  const paso = (t) => {
    const dt = Math.min(0.05, (t - previo) / 1000), vida = (t - inicio) / 2400;
    previo = t;
    c.clearRect(0, 0, lienzo.width, lienzo.height);
    c.globalAlpha = Math.max(0, Math.min(1, 3 * (1 - vida)));
    for (const p of piezas) {
      p.x += p.vx * dt; p.y += p.vy * dt; p.giro += 4 * dt;
      c.strokeStyle = p.color; c.lineWidth = 3; c.beginPath();
      if (p.aro) c.arc(p.x, p.y, p.r, 0, 7);
      else { c.moveTo(p.x - p.r * Math.cos(p.giro), p.y - p.r * Math.sin(p.giro)); c.lineTo(p.x + p.r * Math.cos(p.giro), p.y + p.r * Math.sin(p.giro)); }
      c.stroke();
    }
    if (vida < 1) requestAnimationFrame(paso); else lienzo.remove();
  };
  requestAnimationFrame(paso);
}

// --- Inicio ---
async function verInicio() {
  const esta = vista;
  let e;
  try { e = await api("estado"); } catch { return verFalla(); }
  if (esta !== vista) return;
  if (!e.apodo) clave = null;
  const hoy = e.hoy, hecho = hoy && hoy.terminado, empezado = hoy && !hecho && hoy.marcas.length < e.largo;
  const ganadas = e.insignias.filter((i) => i.ganada).length;
  const falta = el("strong", {});
  const llegada = performance.now();
  mostrar(portada(
    el("h1", { tabindex: "-1" }, "¿Cuánto sabés de deporte?"),
    el("p", { class: "bajada" }, hecho
      ? `Hoy hiciste ${conMiles(hoy.puntos)} puntos, con ${hoy.aciertos} de ${e.largo}. `
      : `Un desafío por día: ${e.largo} preguntas de varios deportes, distintas para cada persona. Cuanto antes acertás, más puntos sumás.`),
    hecho && el("p", { class: "falta" }, "El próximo desafío sale en ", falta),
    el("div", { class: "fila" }, hecho ? [boton("Ver mis respuestas", verFinal), botonCompartir(hoy)]
      : boton(empezado ? `Seguir el desafío, pregunta ${hoy.marcas.length + 1} de ${e.largo}` : "Empezá el desafío del día",
        () => (e.apodo ? (empezado ? pedirPregunta() : largada()) : verApodo()))),
    hecho && e.prueba && el("p", { class: "prueba" }, boton("Jugar de nuevo", async () => {
      try { await api("reiniciar", {}); } catch { return verFalla(); }
      largada();
    }, "enlace"), " Modo de prueba: borra tu resultado de hoy."),
    e.apodo && el("ul", { class: "datos" }, [[e.avance.puntos, "puntos en total"], [e.avance.racha, e.avance.racha === 1 ? "día seguido" : "días seguidos"],
      [ganadas, ganadas === 1 ? "insignia" : "insignias"]].map(([n, t]) => el("li", {}, el("strong", {}, conMiles(n)), el("span", {}, t))))),
  el("div", { class: "centro tablero" }, seccionRanking(),
    el("section", { "aria-labelledby": "vitrina" }, el("h2", { class: "seccion", id: "vitrina" }, "Tus insignias"),
      el("ul", { class: "insignias" }, e.insignias.map(aro)))),
  el("footer", { class: "centro pie" }, e.apodo && el("p", {}, `Jugás como ${e.apodo}${e.visible ? "" : ", sin aparecer en la tabla"}`), boton("Sobre las preguntas", verSobre, "enlace")));
  if (hecho) cadaTanto(15000, () => {
    const s = e.falta - (performance.now() - llegada) / 1000;
    if (s <= 0) return verInicio();
    const h = Math.floor(s / 3600), m = Math.ceil((s % 3600) / 60);
    falta.textContent = h ? `${h} h ${m} min` : `${m} min`;
  });
}

function aro(i) {
  const avance = i.ganada ? 100 : (100 * i.van) / i.meta;
  const circulo = (clase, mas) => svg("circle", { class: clase, cx: 32, cy: 32, r: 27, pathLength: 100, ...mas });
  return el("li", { class: `insignia${i.ganada ? " ganada" : ""}` },
    el("span", { class: "aro" }, svg("svg", { viewBox: "0 0 64 64", "aria-hidden": "true" }, circulo("aro-fondo"),
      ...(avance ? [circulo("aro-avance", { "stroke-dasharray": `${avance} 100` })] : [])),
    el("span", { class: "aro-centro", "aria-hidden": "true" }, i.ganada ? "✓" : String(i.meta))),
    el("span", {}, el("strong", {}, i.nombre), el("span", { class: "como" }, i.como),
      i.ganada ? el("span", { class: "como lograda" }, "Ganada") : i.meta > 1 && el("span", { class: "como" }, `Vas ${i.van} de ${i.meta}`)));
}

function seccionRanking() {
  const lista = el("div", { class: "tabla", "aria-live": "polite" });
  let pedida = "dia";
  const cargar = async (tabla) => {
    pedida = tabla;
    pestanas.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.tabla === tabla)));
    let r;
    try { r = await api(`ranking?tabla=${tabla}`); } catch { lista.textContent = "No se pudo cargar la tabla."; return; }
    if (pedida !== tabla) return;
    const fila = (p) => el("li", { class: p.propio ? "propio" : null },
      el("span", { class: `puesto p${p.puesto}` }, p.puesto),
      el("span", { class: "quien" }, p.apodo, p.propio && el("span", { class: "vos" }, p.oculto ? "vos, solo vos lo ves" : "vos")),
      el("span", { class: "suma" }, conMiles(p.puntos), el("span", {}, tabla === "dia" ? `${p.aciertos} de 10` : cuantos(p.dias, "día", "días"))));
    lista.replaceChildren(r.total ? el("ol", {}, r.puestos.map(fila))
      : el("p", { class: "vacia" }, tabla === "dia" ? "Todavía nadie completó el desafío de hoy. El primer puesto está libre." : "La semana recién empieza. El primer puesto está libre."));
    if (r.propio && !r.puestos.some((p) => p.propio)) lista.append(el("ol", { class: "aparte" }, fila(r.propio)));
  };
  const pestanas = [["dia", "Hoy"], ["semana", "Esta semana"]].map(([t, texto]) =>
    el("button", { type: "button", "data-tabla": t, "aria-pressed": "false", clic: () => cargar(t) }, texto));
  cargar("dia");
  return el("section", { "aria-labelledby": "ranking" }, el("div", { class: "tabla-titulo" }, el("h2", { class: "seccion", id: "ranking" }, "Tabla de posiciones"),
    el("div", { class: "pestanas" }, pestanas)), lista);
}

function verApodo() {
  const campo = el("input", { id: "apodo", type: "text", maxlength: 16, autocomplete: "off", autocapitalize: "words", spellcheck: "false", "aria-describedby": "ayuda error" });
  const visible = el("input", { type: "checkbox", id: "visible", checked: true });
  const error = el("p", { id: "error", class: "error", role: "alert" });
  const enviar = async (ev) => {
    ev.preventDefault();
    error.textContent = "";
    try { clave = (await api("jugador", { apodo: campo.value, visible: visible.checked })).clave; }
    catch (e) { error.textContent = e instanceof Rechazo ? e.message : "No hay conexión con el juego. Probá de nuevo."; campo.focus(); return; }
    guardar("trivia-clave", clave);
    largada();
  };
  const formulario = el("form", { class: "apodo", novalidate: true }, el("label", { for: "apodo" }, "Tu apodo"), campo,
    el("p", { id: "ayuda" }, "Es lo que ven los demás en la tabla. No uses tu nombre completo."), error,
    el("label", { class: "tilde" }, visible, el("span", {}, "Quiero aparecer en la tabla de posiciones")),
    el("div", { class: "fila" }, el("button", { class: "boton" }, "Empezar"), boton("Volver", verInicio, "boton claro")));
  formulario.addEventListener("submit", enviar);
  mostrar(portada(el("h1", { tabindex: "-1" }, "¿Con qué apodo jugás?"), formulario));
  campo.focus();
}

// --- Partida ---
async function largada() {
  if (quieto.matches) return pedirPregunta();
  mostrar(el("div", { class: "largada" }));
  const esta = vista, caja = pantalla.firstElementChild;
  for (const [texto, sonido, ms] of [["En sus marcas", "marca", 750], ["Listos", "marca", 750], ["¡Ya!", "largada", 500]]) {
    if (esta !== vista) return;
    caja.replaceChildren(el("p", { class: "largada-texto", role: "status" }, texto));
    Sonidos.tocar(sonido);
    await new Promise((r) => setTimeout(r, ms));
  }
  if (esta === vista) pedirPregunta();
}
async function pedirPregunta() {
  let q;
  try { q = await api("pregunta", {}); } catch (e) { return e instanceof Rechazo ? verInicio() : verFalla(); }
  const casilleros = el("ol", { class: "casilleros", "aria-label": `${q.marcas.filter(Boolean).length} correctas hasta ahora` },
    Array.from({ length: q.largo }, (_, k) => el("li", { class: k === q.i ? "actual" : k < q.i ? (q.marcas[k] ? "bien" : "mal") : null })));
  const reloj = el("div", { class: "reloj", role: "timer", "aria-label": "Tiempo para responder" },
    el("div", { class: "reloj-barra" }, el("span")), el("span", { class: "reloj-numero" }));
  mostrar(el("div", { class: "juego" },
    el("header", { class: "franja" }, el("div", { class: "centro" },
      el("div", { class: "franja-datos" },
        el("div", {}, el("p", { class: "deporte" }, q.deporte), el("p", { class: "avance" }, `Pregunta ${q.i + 1} de ${q.largo}`)),
        el("div", { class: "franja-lado" }, el("p", { class: "puntos" }, `${conMiles(q.puntos)} puntos`), botonSonido())),
      casilleros, reloj)),
    el("main", { class: "centro" },
      el("h1", { class: "pregunta", tabindex: "-1" }, q.pregunta),
      el("ol", { class: "opciones" }, q.opciones.map((texto, n) => el("li", {},
        el("button", { type: "button", class: "opcion", clic: () => responder(n) }, el("span", {}, texto))))),
      el("div", { id: "despues" }),
      el("div", { class: "barra" }, boton("Salir", verInicio, "enlace"),
        el("button", { type: "button", class: "boton", id: "siguiente", hidden: true, clic: siguiente }, q.i + 1 === q.largo ? "Ver el resultado" : "Siguiente")))));
  ronda = { q, vence: performance.now() + q.restan * 1000, r: null, enviando: false };
  let ultimo = null;
  const barra = reloj.querySelector(".reloj-barra span"), numero = reloj.querySelector(".reloj-numero");
  cadaTanto(100, () => {
    if (!ronda || ronda.r || ronda.enviando) return;
    const s = Math.max(0, (ronda.vence - performance.now()) / 1000), entero = Math.ceil(s);
    barra.style.transform = `scaleX(${Math.min(1, s / q.segundos)})`;
    if (entero !== ultimo) {
      numero.textContent = `${entero} s`;
      const apuro = entero <= 5;
      if (entero > 0 && ultimo !== null) Sonidos.tocar((entero % 2 ? "tic" : "tac") + (apuro ? "Fuerte" : ""));
      if (entero > 0 && apuro) { reloj.classList.add("apurate"); if (!anuncio.textContent) anuncio.textContent = "Quedan 5 segundos"; }
      ultimo = entero;
    }
    if (s <= 0) responder(SIN_RESPUESTA);
  });
}
async function responder(n) {
  const esta = vista, actual = ronda;
  if (!actual || actual.r || actual.enviando) return;
  actual.enviando = true;
  const elegida = document.querySelectorAll(".opcion")[n];
  if (elegida) elegida.classList.add("elegida");
  const { q } = actual;
  let r;
  try { r = await api("responder", { fecha: q.fecha, i: q.i, opcion: n }); }
  catch (e) {
    if (esta !== vista) return;
    if (e instanceof Rechazo) return verInicio();
    actual.enviando = false;
    if (elegida) elegida.classList.remove("elegida");
    document.getElementById("despues").replaceChildren(el("p", { class: "error", role: "alert" }, "No llegó tu respuesta. Tocala otra vez: el reloj sigue corriendo."));
    if (n === SIN_RESPUESTA) verFalla();
    return;
  }
  if (esta !== vista) return;
  actual.r = r;
  mostrarRespuesta(q, r);
}
function siguiente() {
  if (!ronda || !ronda.r) return;
  if (ronda.q.i + 1 === ronda.q.largo) verFinal(true); else pedirPregunta();
}

function mostrarRespuesta(q, r) {
  const acerto = r.opcion === r.correcta;
  Sonidos.tocar(acerto ? "bien" : r.opcion === SIN_RESPUESTA ? "tiempo" : "mal");
  if (acerto && navigator.vibrate && Sonidos.activo) navigator.vibrate(25);
  document.querySelector(".reloj").hidden = true;
  const casillero = document.querySelector(".casilleros .actual");
  casillero.className = acerto ? "bien nueva" : "mal nueva";
  contar(document.querySelector(".puntos"), r.total - r.puntos, r.total, (n) => `${conMiles(n)} puntos`);
  document.querySelectorAll(".opcion").forEach((b, k) => {
    b.classList.remove("elegida");
    b.setAttribute("aria-disabled", "true");
    if (k === r.correcta) { b.classList.add("bien"); b.append(el("span", { class: "marca" }, acerto ? "✓ Tu respuesta" : "✓ Correcta")); }
    else if (k === r.opcion) { b.classList.add("mal"); b.append(el("span", { class: "marca" }, "✗ Tu respuesta")); }
  });
  let seguidas = acerto ? 1 : 0;
  if (acerto) for (let k = q.i - 1; k >= 0 && q.marcas[k]; k--) seguidas += 1;
  // Al errar, la correcta ya se ve en verde: el título queda solo para lectores de pantalla.
  const vencida = r.opcion === SIN_RESPUESTA;
  const titulo = el("h2", { tabindex: "-1", class: acerto || vencida ? null : "solo-lector" },
    acerto ? "¡Correcto!" : vencida ? "Se acabó el tiempo" : "Incorrecto",
    !acerto && el("span", { class: "solo-lector" }, `. La correcta es ${q.opciones[r.correcta]}`),
    r.puntos > 0 && el("span", { class: "ganados" }, `+${r.puntos} puntos${seguidas > 1 ? `, ${seguidas} seguidas` : ""}`));
  const resultado = el("section", { class: "resultado" }, titulo, r.explicacion && el("p", {}, r.explicacion),
    enlaceFuente(r, q.fecha), avisoError(r.id, q.pregunta));
  document.getElementById("despues").replaceChildren(resultado);
  document.getElementById("siguiente").hidden = false;
  titulo.focus({ preventScroll: true });
  resultado.scrollIntoView({ block: "nearest", behavior: quieto.matches ? "auto" : "smooth" });
}
function enlaceFuente(r, fecha) {
  const b = el("button", { type: "button", class: "enlace", "aria-haspopup": "dialog", clic: () => avisarSalida(r, fecha) }, "Fuente");
  b.append(el("span", { class: "solo-lector" }, ` de «${r.titulo}»`));
  return b;
}
function avisarSalida(r, fecha) {
  const aviso = el("dialog", { class: "salida", "aria-labelledby": "salida-titulo" });
  const ir = el("a", { class: "boton", href: r.url, target: "_blank", rel: "noopener noreferrer", clic: () => {
    api("fuente", { fecha, i: r.i }).catch(() => {});
    aviso.close();
  } }, "Ir a Wikipedia");
  aviso.append(el("h2", { id: "salida-titulo" }, `¿Querés ir a ${new URL(r.url).hostname}?`),
    el("p", {}, `Se abre el artículo «${r.titulo}» en otra pestaña. El juego queda acá.`),
    el("div", { class: "fila" }, ir, boton("Quedarme en el juego", () => aviso.close(), "boton claro")));
  aviso.addEventListener("close", () => aviso.remove());
  document.body.append(aviso);
  aviso.showModal();
}
function avisoError(id, pregunta) {
  const caja = el("div", { class: "aviso" });
  caja.append(boton("Avisar de un error", () => {
    const select = el("select", { id: "motivo" }, MOTIVOS.map((m) => el("option", {}, m)));
    caja.replaceChildren(el("label", { for: "motivo" }, "¿Qué está mal?"), select, boton("Guardar el aviso", () => {
      avisos = [...avisos.filter((a) => a.id !== id), { id, motivo: select.value, pregunta }];
      guardar("trivia-avisos", avisos);
      const listo = el("p", { tabindex: "-1" }, "Aviso guardado en este navegador. Podés copiarlo desde «Sobre las preguntas».");
      caja.replaceChildren(listo);
      listo.focus();
    }, "boton claro"));
    select.focus();
  }, "enlace"));
  return caja;
}

// --- Resultado ---
function fraseFinal(aciertos, total) {
  const parte = aciertos / total;
  if (parte >= 0.9) return "¡Sabés un montón de deporte!";
  if (parte >= 0.7) return "Sabés bastante de deporte";
  if (parte >= 0.4) return "Vas bien, te falta ritmo";
  return "Recién estás entrando en calor";
}
async function verFinal(recien = false) {
  const nuevas = recien === true && ronda && ronda.r ? ronda.r.nuevas : [];
  let r, tabla, e;
  try { [r, tabla, e] = await Promise.all([api("repaso"), api("ranking?tabla=dia"), api("estado")]); }
  catch (x) { return x instanceof Rechazo ? verInicio() : verFalla(); }
  const total = r.respuestas.length, premios = e.insignias.filter((i) => nuevas.includes(i.id));
  const item = (p) => el("li", {}, el("p", { class: "enunciado" }, p.pregunta),
    !p.acierto && el("p", { class: "falla" }, p.opcion === SIN_RESPUESTA ? "✗ Se acabó el tiempo" : `✗ Respondiste ${p.opciones[p.opcion]}`),
    el("p", { class: "acierto" }, `✓ ${p.opciones[p.correcta]}`), enlaceFuente(p, r.fecha));
  const seccion = (titulo, lista) => lista.length ? [el("h2", { class: "seccion" }, titulo), el("ul", { class: "repaso" }, lista.map(item))] : [];
  const puntos = el("span", {}, conMiles(r.puntos));
  const puesto = tabla.propio && r.fecha === tabla.hasta && `Vas en el puesto ${tabla.propio.puesto} de ${tabla.total} de hoy. `;
  mostrar(el("div", { class: "final" },
    el("header", { class: "franja quieta" }, el("div", { class: "centro" }, el("div", { class: "cabecera" }, marcaQM(), botonSonido()),
      el("h1", { tabindex: "-1" }, fraseFinal(r.aciertos, total)),
      el("p", { class: "total" }, puntos, ` puntos, ${r.aciertos} de ${total} correctas`),
      el("p", { class: "nota" }, puesto, `Llevás ${cuantos(r.avance.racha, "día seguido", "días seguidos")}.`))),
    el("main", { class: "centro" },
      premios.length > 0 && el("section", { class: "premio" },
        el("h2", {}, premios.length === 1 ? "Ganaste una insignia" : `Ganaste ${premios.length} insignias`), el("ul", { class: "insignias" }, premios.map(aro))),
      el("div", { class: "fila" }, boton("Ver la tabla", async () => { await verInicio(); const t = document.getElementById("ranking"); if (t) t.scrollIntoView(); }),
        botonCompartir({ fecha: r.fecha, puntos: r.puntos, aciertos: r.aciertos, marcas: r.respuestas.map((p) => p.acierto) })),
      seccion("Para repasar", r.respuestas.filter((p) => !p.acierto)), seccion("Las que acertaste", r.respuestas.filter((p) => p.acierto)))));
  if (recien === true) {
    contar(puntos, 0, r.puntos, conMiles);
    Sonidos.tocar(premios.length ? "insignia" : "final");
    if (r.aciertos / total >= 0.7) festejar();
  }
}
function botonCompartir({ fecha, puntos, aciertos, marcas }) {
  const b = boton("Compartir el resultado", async () => {
    const [, mes, dia] = fecha.split("-");
    const text = `¿Cuánto sabés de deporte?\nDesafío del ${Number(dia)}/${Number(mes)}: ${aciertos} de ${marcas.length}, ${conMiles(puntos)} puntos\n${marcas.map((m) => (m ? "🟦" : "⬜")).join("")}`;
    try {
      if (navigator.share) await navigator.share({ text });
      else { await navigator.clipboard.writeText(text); b.textContent = "Resultado copiado"; }
    } catch (e) { if (e.name !== "AbortError") b.textContent = "El navegador no dejó compartir"; }
  }, "boton claro");
  return b;
}

function verSobre() {
  const copiar = boton(avisos.length === 1 ? "Copiar 1 aviso" : `Copiar ${avisos.length} avisos`, async () => {
    try {
      await navigator.clipboard.writeText(avisos.map((a) => `${a.id}: ${a.motivo}. ${a.pregunta}`).join("\n"));
      copiar.textContent = "Avisos copiados";
    } catch { copiar.textContent = "El navegador no dejó copiar"; }
  }, "boton claro");
  const p = (...h) => el("p", {}, h);
  mostrar(el("div", { class: "final" },
    el("header", { class: "franja quieta" }, el("div", { class: "centro" }, marcaQM(), el("h1", { tabindex: "-1" }, "Sobre las preguntas"))),
    el("main", { class: "centro texto" },
      p("Las escribe una inteligencia artificial a partir de artículos de Wikipedia en español, y una persona aprueba cada una antes de que aparezca acá."),
      p("El enlace de cada respuesta abre la versión exacta del artículo que se usó. Si el artículo cambió después, la versión actual puede decir otra cosa."),
      p("La información sale de Wikipedia, escrita por sus colaboradores, con licencia ", el("a", { href: "https://creativecommons.org/licenses/by-sa/4.0/deed.es", target: "_blank", rel: "noopener noreferrer" }, "CC BY-SA 4.0"), "."),
      el("h2", { class: "seccion" }, "Cómo se suman los puntos"),
      p("Cada acierto vale 100 puntos, más un bono de hasta 50 por rapidez. El reloj da más tiempo a las preguntas largas: primero cuenta lo que lleva leerla, sin descontar, y después quedan 10 segundos en los que baja el bono."),
      p("Hay un solo intento por día. La tabla de la semana suma de lunes a domingo y después vuelve a empezar."),
      el("div", { class: "fila" }, boton("Volver al inicio", verInicio), avisos.length > 0 && copiar))));
}
function verFalla() {
  mostrar(portada(el("h1", { tabindex: "-1" }, "No hay conexión con el juego"),
    el("p", { class: "bajada" }, "Fijate que siga abierto en la terminal con «python -m juego». Lo que ya respondiste está guardado."),
    el("div", { class: "fila" }, boton("Reintentar", verInicio))));
}

document.addEventListener("keydown", (e) => {
  if (!ronda || document.querySelector("dialog[open]") || e.repeat || e.ctrlKey || e.altKey || e.metaKey || e.target.closest("select, input, textarea")) return;
  if (/^[1-4]$/.test(e.key)) responder(Number(e.key) - 1);
  else if (e.key === "Enter" && ronda.r && !e.target.closest("button, a, summary")) { e.preventDefault(); siguiente(); }
});
verInicio();
