const POR_HOJA = 10;
const state = { vista: "cola", estado: "", lote: "", q: "", pagina: 1, trivias: [], total_filtrado: 0, motivos: [], resumen: null };
const list = document.querySelector("#list");
const summary = document.querySelector("#summary");
const stats = document.querySelector("#stats");
const paginationTop = document.querySelector("#pagination");
const paginationBottom = document.querySelector("#pagination-bottom");
const notice = document.querySelector("#notice");

function avisar(texto, tipo = "ok") {
  notice.textContent = texto;
  notice.className = `notice ${tipo}`;
  notice.hidden = false;
}
const panelConsistencia = document.querySelector("#consistencia");
const filtroLote = document.querySelector("#filtro-lote");

const motivoTexto = {
  evidencia_no_sustenta: "La evidencia no respalda la respuesta",
  ambigua: "Puede tener más de una respuesta",
  obvia: "Es demasiado obvia",
  desactualizada: "El dato puede estar desactualizado",
  poco_interesante: "Poco interesante",
  redaccion: "Mal redactada o poco clara",
  fuera_de_alcance: "Fuera del alcance del proyecto",
  otro: "Otro problema",
};

function etiquetaEstado(estado) {
  if (estado === "pendiente") return "Pendiente IA";
  if (estado === "a_revision") return "A revisión humana";
  if (estado === "aprobada") return "Aprobada";
  if (estado === "rechazada") return "Rechazada";
  return estado || "Sin estado";
}

function formatearFecha(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso).slice(0, 16);
  const dd = String(d.getDate()).padStart(2, "0");
  const mm = String(d.getMonth() + 1).padStart(2, "0");
  const yy = String(d.getFullYear()).slice(-2);
  const hh = String(d.getHours()).padStart(2, "0");
  const mi = String(d.getMinutes()).padStart(2, "0");
  return `${dd}/${mm}/${yy} ${hh}:${mi}`;
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>'"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;","'":"&#39;",'"':"&quot;"}[c]));
}

let ultimoPedido = 0;

async function cargar() {
  const pedido = ++ultimoPedido;
  list.innerHTML = "<p class='empty'>Cargando…</p>";
  const params = new URLSearchParams({ vista: state.vista, limite: "500" });
  if (state.estado) params.set("estado", state.estado);
  if (state.lote) params.set("lote", state.lote);
  if (state.q) params.set("q", state.q);
  const r = await fetch(`/api/trivias?${params.toString()}`);
  if (!r.ok) throw new Error("No se pudieron cargar las trivias");
  const datos = await r.json();
  if (pedido !== ultimoPedido) return; // llegó tarde: ya hay una búsqueda más nueva
  state.trivias = datos.trivias;
  state.total_filtrado = datos.total_filtrado ?? datos.trivias.length;
  state.motivos = datos.motivos;
  state.resumen = datos.resumen || null;
  render();
}

function syncSelect(select, items, current) {
  const opts = ['<option value="">Todos</option>', ...items.map(i => `<option value="${escapeHtml(i)}">${escapeHtml(i)}</option>`)];
  select.innerHTML = opts.join("");
  select.value = items.includes(current) ? current : "";
}

function renderStats() {
  const r = state.resumen;
  if (!r) { stats.innerHTML = ""; return; }
  stats.innerHTML = `
    <div class="stat"><div class="stat-value">${r.etiquetas_total}</div><div class="stat-label">Etiquetas (${r.etiquetas_si} sí · ${r.etiquetas_no} no)</div></div>
    <div class="stat"><div class="stat-value">${r.total_trivias}</div><div class="stat-label">Total trivias</div></div>
    <div class="stat"><div class="stat-value">${(r.por_estado || {}).pendiente || 0}</div><div class="stat-label">Pendiente IA</div></div>
    <div class="stat"><div class="stat-value">${r.a_revision_pendiente || 0}</div><div class="stat-label">Pendiente revisión humana</div></div>
  `;
  document.querySelector("#vista-comparacion").textContent = `Comparación H2 (${r.comparacion_pendiente ?? 0})`;
  syncSelect(filtroLote, r.lotes || [], state.lote);
}

function renderPagination(totalHojas) {
  if (totalHojas <= 1) {
    paginationTop.innerHTML = "";
    paginationBottom.innerHTML = "";
    return;
  }
  const html = `
    <button class="button page-first" ${state.pagina <= 1 ? "disabled" : ""}>Primera</button>
    <button class="button page-prev" ${state.pagina <= 1 ? "disabled" : ""}>Anterior</button>
    <span class="page-info">Hoja ${state.pagina} de ${totalHojas}</span>
    <button class="button page-next" ${state.pagina >= totalHojas ? "disabled" : ""}>Siguiente</button>
    <button class="button page-last" ${state.pagina >= totalHojas ? "disabled" : ""}>Última</button>
  `;
  paginationTop.innerHTML = html;
  paginationBottom.innerHTML = html;
}

function textoConsistencia(c) {
  if (!c.total) {
    const faltan = c.etiquetadas - c.elegibles;
    return `<p><b>Ronda de consistencia.</b> Se sortean ${c.necesarias} trivias que ya etiquetaste hace ${c.dias} días o más y las decides de nuevo, sin ver tu respuesta anterior. El sorteo se hace una sola vez.</p>
      <p>Hoy entran en el sorteo ${c.elegibles} de ${c.etiquetadas} etiquetadas.${faltan > 0 ? ` Las otras ${faltan} son muy recientes: conviene esperar para que la muestra las incluya.` : ""}</p>
      <button type="button" class="button" id="iniciar-consistencia" ${c.elegibles < c.necesarias ? "disabled" : ""}>Sortear ${c.necesarias} y empezar</button>`;
  }
  return c.hechas >= c.total
    ? `<p><b>Ronda de consistencia terminada:</b> ${c.total} de ${c.total}. El resultado sale con <code>python -m evaluacion.evaluar</code>.</p>`
    : `<p><b>Ronda de consistencia:</b> ${c.hechas} de ${c.total}. Decide como si fuera la primera vez; no consultes tu respuesta anterior.</p>`;
}

function renderConsistencia() {
  const c = state.resumen && state.resumen.consistencia;
  panelConsistencia.hidden = state.vista !== "consistencia" || !c;
  if (!panelConsistencia.hidden) panelConsistencia.innerHTML = textoConsistencia(c);
}

function render() {
  renderStats();
  renderConsistencia();
  const totalHojas = Math.max(1, Math.ceil(state.trivias.length / POR_HOJA));
  if (state.pagina > totalHojas) state.pagina = totalHojas;
  const inicio = (state.pagina - 1) * POR_HOJA;
  const visibles = state.trivias.slice(inicio, inicio + POR_HOJA);
  summary.textContent = `Mostrando ${visibles.length} de ${state.total_filtrado} trivia(s) · 10 por hoja`;
  document.querySelectorAll(".filter[data-vista]").forEach(
    b => b.classList.toggle("active", b.dataset.vista === state.vista),
  );
  document.querySelectorAll(".filter[data-estado]").forEach(
    b => b.classList.toggle("active", b.dataset.estado === state.estado),
  );
  renderPagination(totalHojas);
  list.innerHTML = visibles.length ? visibles.map(t => card(t)).join("") : "<p class='empty'>No hay trivias en esta vista.</p>";
}

function cardCiega(t, opciones) {
  return `<article class="card" data-id="${escapeHtml(t.id)}" data-ronda="consistencia">
    <p class="title">${escapeHtml(t.titulo || t.id)}</p>
    <h2 class="question">${escapeHtml(t.pregunta || "Sin pregunta")}</h2>
    <ol class="options">${opciones}</ol>
    <div class="details">
      <div><span class="label">Evidencia</span><p class="evidence">${escapeHtml(t.evidencia || "-")}</p></div>
      <div><span class="label">Explicación</span><p>${escapeHtml(t.explicacion || "-")}</p></div>
    </div>
    <div class="decision"><button class="publish" data-publicable="true">Publicar</button><button class="no-publish" data-publicable="false">No publicar</button></div>
  </article>`;
}

function card(t) {
  const opciones = (t.opciones || []).map(o => {
    const esCorrecta = o.correcta === true;
    return `<li class="option${esCorrecta ? " correct" : ""}">${escapeHtml(o.texto)}${esCorrecta ? "<b>Correcta</b>" : ""}</li>`;
  }).join("");
  if (t.ronda === "consistencia") return cardCiega(t, opciones);
  const decidido = Boolean(t.etiqueta_humana);
  const puedeRegenerar = t.origen === "agente" && decidido && !t.etiqueta_humana.publicable;
  const estadoVisible = decidido
    ? (t.etiqueta_humana.publicable ? "Publicar (humano)" : "No publicar (humano)")
    : etiquetaEstado(t.estado);
  const claseEstado = decidido
    ? (t.etiqueta_humana.publicable ? "publicable_humano" : "no_publicable_humano")
    : (t.estado || "");
  const calidad = t.revision_calidad;
  const calidadTxt = calidad
    ? `<div class="after"><b>Sacada por el control de calidad de la IA:</b> ${escapeHtml(calidad.categoria)} — ${escapeHtml(calidad.motivo)}</div>`
    : "";
  const etiquetaTxt = decidido
    ? `<div class="after"><b>Tu etiqueta:</b> ${t.etiqueta_humana.publicable ? "Publicar" : `No publicar (${escapeHtml(motivoTexto[t.etiqueta_humana.motivo] || t.etiqueta_humana.motivo || "-")})`}${t.etiqueta_humana.comentario ? ` — ${escapeHtml(t.etiqueta_humana.comentario)}` : ""}</div>`
    : "";
  const veredicto = (decidido || t.estado === "rechazada") && (t.veredicto_revisor || t.motivo_rechazo)
    ? `<div class="after"><b>${t.proveedor_rev ? "Veredicto del revisor IA:" : "Resultado de validación de código:"}</b> ${escapeHtml((t.veredicto_revisor && t.veredicto_revisor.motivo) || t.motivo_rechazo || "Aprobada por el revisor")}</div>`
    : "";
  const prediccion = decidido && t.prediccion_clasificador ? `<div class="after"><b>Predicción:</b> ${escapeHtml(t.prediccion_clasificador)}</div>` : "";
  const badges = [
    t.deporte ? `<span class="badge">${escapeHtml(t.deporte)}</span>` : "",
    t.lote_id ? `<span class="badge">${escapeHtml(t.lote_id)}</span>` : "",
    t.version_de ? `<span class="badge">Versión de ${escapeHtml(t.version_de_titulo || t.version_de)}</span>` : "",
    t.proveedor_gen ? `<span class="badge">gen: ${escapeHtml(t.proveedor_gen)}</span>` : "",
    calidad
      ? `<span class="badge">Rechazada por control de calidad</span>`
      : t.estado === "pendiente"
      ? `<span class="badge">Falta revisión automática (LLM)</span>`
      : t.proveedor_rev
      ? `<span class="badge">${t.estado === "rechazada" ? "Rechazada por revisor IA" : "Revisada por LLM"}</span>`
      : t.estado === "rechazada"
      ? `<span class="badge">Rechazada por validadores de código</span>`
      : `<span class="badge">Sin revisión IA</span>`,
    t.creado_en ? `<span class="badge">${escapeHtml(formatearFecha(t.creado_en))}</span>` : "",
  ].filter(Boolean).join("");
  const botones = calidad
    ? `<div class="decision">${puedeRegenerar ? `<button class="review" data-regenerar="true">Generar otra versión</button>` : ""}<button class="review" data-volver-revision="true">Deshacer el rechazo</button><button class="remove" data-eliminar="true">Eliminar</button></div>`
    : decidido
    ? `<div class="decision">${puedeRegenerar ? `<button class="review" data-regenerar="true">Generar otra versión</button>` : ""}<button class="review" data-volver-revision="true">Reabrir decisión humana</button><button class="remove" data-eliminar="true">Eliminar</button></div>`
    : t.estado === "rechazada"
    ? `<div class="decision"><button class="review" data-volver-revision="true">Volver a revisión humana</button><button class="remove" data-eliminar="true">Eliminar</button></div>`
    : t.estado === "aprobada"
    ? `<div class="decision"><button class="review" data-volver-revision="true">Volver a revisión</button><button class="remove" data-eliminar="true">Eliminar</button></div>`
    : `<div class="decision"><button class="publish" data-publicable="true">Publicar</button><button class="no-publish" data-publicable="false">No publicar</button><button class="remove" data-eliminar="true">Eliminar</button></div>`;
  return `<article class="card" data-id="${escapeHtml(t.id)}">
    <div class="card-head">
      <div>
        <p class="title">${escapeHtml(t.titulo || t.archivo || t.id)}</p>
        <div class="badges">${badges}</div>
      </div>
      <span class="status ${escapeHtml(claseEstado)}">${escapeHtml(estadoVisible)}</span>
    </div>
    <h2 class="question">${escapeHtml(t.pregunta || "Sin pregunta")}</h2>
    <ol class="options">${opciones}</ol>
    <div class="details">
      <div><span class="label">Evidencia</span><p class="evidence">${escapeHtml(t.evidencia || "-")}</p></div>
      <div><span class="label">Explicación</span><p>${escapeHtml(t.explicacion || "-")}</p></div>
    </div>
    ${botones}
    ${calidadTxt}${etiquetaTxt}${veredicto}${prediccion}
  </article>`;
}

async function etiquetar(cardElement, publicable, motivo = null, comentario = "") {
  const r = await fetch(`/api/trivias/${encodeURIComponent(cardElement.dataset.id)}`, {
    method: "PATCH",
    headers: {"Content-Type":"application/json"},
    body: JSON.stringify({publicable, motivo, comentario, ronda: cardElement.dataset.ronda || "principal"}),
  });
  if (!r.ok) {
    const datos = await r.json().catch(() => ({}));
    throw new Error(datos.error || "No se pudo guardar la etiqueta");
  }
  await cargar();
}

function mostrarMotivos(cardElement) {
  const existente = cardElement.querySelector(".motivos");
  if (existente) {
    existente.remove();
    return;
  }
  const panel = document.createElement("div");
  panel.className = "motivos";
  panel.setAttribute("role", "group");
  panel.setAttribute("aria-label", "Elige el motivo para no publicar");
  panel.innerHTML = `
    <span class="motivos-titulo">Elige un motivo:</span>
    ${state.motivos.map(motivo => `<button type="button" class="motivo" data-motivo="${escapeHtml(motivo)}">${escapeHtml(motivoTexto[motivo] || motivo)}</button>`).join("")}
    <label class="comentario-label">Detalle adicional (opcional; obligatorio para “Otro”)
      <textarea class="comentario" rows="2" placeholder="Añade contexto si hace falta"></textarea>
    </label>
    <p class="motivo-error" role="alert" hidden>Para elegir “Otro”, escribe un comentario.</p>
  `;
  cardElement.querySelector(".decision").after(panel);
}

document.querySelectorAll(".filter[data-vista]").forEach(b => b.addEventListener("click", () => { state.vista = b.dataset.vista; if (state.vista === "comparacion") { state.estado = ""; state.lote = ""; } state.pagina = 1; cargar().catch(error); }));
document.querySelectorAll(".filter[data-estado]").forEach(btn => btn.addEventListener("click", () => {
  document.querySelectorAll(".filter[data-estado]").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  state.estado = btn.dataset.estado;
  if (state.estado) {
    state.vista = "todos";
    document.querySelectorAll(".filter[data-vista]").forEach(b => b.classList.toggle("active", b.dataset.vista === "todos"));
  } else {
    state.vista = "todos";
    document.querySelectorAll(".filter[data-vista]").forEach(b => b.classList.toggle("active", b.dataset.vista === "todos"));
  }
  state.pagina = 1;
  cargar().catch(error);
}));
// Buscar mira en todas las trivias; al borrar se vuelve a la vista anterior.
const buscador = document.querySelector("#buscar");
let espera = 0;
let vistaPrevia = "cola";
buscador.addEventListener("input", () => {
  clearTimeout(espera);
  espera = setTimeout(() => {
    const q = buscador.value.trim();
    if (q === state.q) return;
    if (q && !state.q) {
      vistaPrevia = state.vista;
      Object.assign(state, { vista: "todos", estado: "", lote: "" });
      filtroLote.value = "";
    } else if (!q) {
      state.vista = vistaPrevia;
    }
    state.q = q;
    state.pagina = 1;
    cargar().catch(error);
  }, 300);
});
filtroLote.addEventListener("change", () => { state.lote = filtroLote.value; state.pagina = 1; cargar().catch(error); });
[paginationTop, paginationBottom].forEach(el => el.addEventListener("click", e => {
  const totalHojas = Math.max(1, Math.ceil(state.total_filtrado / POR_HOJA));
  if (e.target.matches(".page-first") && state.pagina > 1) { state.pagina = 1; render(); window.scrollTo(0, 0); }
  if (e.target.matches(".page-prev") && state.pagina > 1) { state.pagina -= 1; render(); window.scrollTo(0, 0); }
  if (e.target.matches(".page-next") && state.pagina < totalHojas) { state.pagina += 1; render(); window.scrollTo(0, 0); }
  if (e.target.matches(".page-last") && state.pagina < totalHojas) { state.pagina = totalHojas; render(); window.scrollTo(0, 0); }
}));
const btnRefresh = document.querySelector("#refresh");
btnRefresh.addEventListener("click", async () => {
  btnRefresh.disabled = true;
  const orig = btnRefresh.textContent;
  btnRefresh.textContent = "⏳ Recargando…";
  avisar("Consultando la base de datos…", "ok");
  try {
    await cargar();
    avisar("Datos recargados desde la base.", "ok");
  } catch (e) {
    avisar(e.message || "Error al recargar los datos", "err");
    error(e);
  } finally {
    btnRefresh.disabled = false;
    btnRefresh.textContent = orig;
  }
});
const btnGen = document.querySelector("#generate-one");
btnGen.addEventListener("click", async () => {
  btnGen.disabled = true;
  btnGen.textContent = "⏳ Generando…";
  avisar("⏳ Iniciando generación…", "ok");
  try {
    const r = await fetch("/api/generar", { method: "POST" });
    let generacion = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(generacion.error || "No se pudo iniciar la generación");
    const inicio = Date.now();
    while (generacion.estado === "ejecutando") {
      const segundos = Math.floor((Date.now() - inicio) / 1000);
      const minutos = Math.floor(segundos / 60);
      const resto = String(segundos % 60).padStart(2, "0");
      avisar(`⏳ Generando 1 trivia… ${minutos}:${resto}`, "ok");
      await new Promise(resolve => setTimeout(resolve, 2000));
      const estado = await fetch(`/api/generar/${encodeURIComponent(generacion.job_id)}`, {cache: "no-store"});
      generacion = await estado.json().catch(() => ({}));
      if (!estado.ok) throw new Error(generacion.error || "No se pudo consultar la generación");
    }
    if (generacion.estado !== "terminado") {
      throw new Error(generacion.error || "La generación no terminó correctamente");
    }
    if (generacion.lote_id) {
      btnGen.textContent = "⏳ Guardando…";
      avisar("Generación terminada. Guardando la trivia en la cola…", "ok");
      document.querySelector("#lote-id").value = generacion.lote_id;
      const r2 = await fetch(`/api/lotes/${encodeURIComponent(generacion.lote_id)}/reanudar`, {
        method: "POST",
        headers: {"Content-Type":"application/json"},
        body: JSON.stringify({decision: "approve", cantidad: 1}),
      });
      if (!r2.ok) {
        const d2 = await r2.json().catch(() => ({}));
        throw new Error(d2.error || "Se generó pero no se pudo reanudar");
      }
    }
    state.vista = "cola";
    state.estado = "";
    state.lote = "";
    document.querySelectorAll(".filter[data-estado]").forEach(b => b.classList.toggle("active", b.dataset.estado === ""));
    filtroLote.value = "";
    state.pagina = 1;
    await cargar();
    avisar(
      generacion.lote_id
        ? `Trivia guardada en el lote ${generacion.lote_id}. Queda pendiente de revisión IA.`
        : "Generación terminada.",
      "ok",
    );
  } catch (e) {
    avisar(e.message || "Error al generar", "err");
    error(e);
  } finally {
    btnGen.disabled = false;
    btnGen.textContent = "Generar 1 pregunta";
  }
});
const btnRev = document.querySelector("#review-pending");
btnRev.addEventListener("click", async () => {
  btnRev.disabled = true;
  btnRev.textContent = "⏳ Revisando…";
  avisar("⏳ Revisando trivias pendientes con el LLM…", "ok");
  try {
    const r = await fetch("/api/revisar", { method: "POST" });
    const dato = await r.json().catch(() => ({}));
    if (!r.ok) {
      if (dato.revisadas) await cargar();
      throw new Error(`⚠ ${dato.error || "No se pudo revisar"}`);
    }
    await cargar();
    if (!dato.revisadas) {
      avisar("No hay trivias pendientes para revisar.", "ok");
    } else {
      const d = dato.detalle || {};
      avisar(`Revisadas ${dato.revisadas}: ${d.aprobada || 0} aprobada(s), ${d.rechazada || 0} rechazada(s), ${d.a_revision || 0} a_revision_humano.`, "ok");
    }
  } catch (e) {
    avisar(e.message || "Error al revisar", "err");
    error(e);
  } finally {
    btnRev.disabled = false;
    btnRev.textContent = "Revisar pendientes (IA)";
  }
});
const btnResume = document.querySelector("#resume-lote");
btnResume.addEventListener("click", async () => {
  const lote = document.querySelector("#lote-id").value.trim();
  if (!lote) return avisar("Indicá el lote pausado.", "err");
  btnResume.disabled = true;
  const orig = btnResume.textContent;
  btnResume.textContent = "⏳ Reanudando…";
  avisar(`⏳ Reanudando lote ${lote}…`, "ok");
  try {
    const r = await fetch(`/api/lotes/${encodeURIComponent(lote)}/reanudar`, { method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify({decision: "approve"}) });
    if (!r.ok) { const dato = await r.json().catch(() => ({})); throw new Error(dato.error || "No se pudo reanudar"); }
    state.vista = "cola";
    state.estado = "";
    state.lote = "";
    document.querySelectorAll(".filter[data-estado]").forEach(b => b.classList.toggle("active", b.dataset.estado === ""));
    filtroLote.value = "";
    state.pagina = 1;
    await cargar();
    avisar(`Lote ${lote} reanudado.`, "ok");
  } catch (e) {
    avisar(e.message || "No se pudo reanudar", "err");
    error(e);
  } finally {
    btnResume.disabled = false;
    btnResume.textContent = orig;
  }
});
async function eliminar(cardElement) {
  const r = await fetch(`/api/trivias/${encodeURIComponent(cardElement.dataset.id)}`, { method: "DELETE" });
  if (!r.ok) throw new Error("No se pudo eliminar la trivia");
  await cargar();
}

async function volverARevision(cardElement) {
  const r = await fetch(`/api/trivias/${encodeURIComponent(cardElement.dataset.id)}`, {
    method: "PATCH",
    headers: {"Content-Type":"application/json"},
    body: JSON.stringify({estado: "a_revision"}),
  });
  if (!r.ok) throw new Error("No se pudo volver a revisión");
  await cargar();
}

async function generarOtraVersion(cardElement) {
  const boton = cardElement.querySelector("[data-regenerar='true']");
  const acciones = [...cardElement.querySelectorAll(".decision button")];
  const estadoAcciones = acciones.map(accion => accion.disabled);
  acciones.forEach(accion => { accion.disabled = true; });
  const textoOriginal = boton.textContent;
  boton.textContent = "⏳ Generando…";
  avisar("Preparando otra versión según el motivo humano…", "ok");
  try {
    const r = await fetch(`/api/trivias/${encodeURIComponent(cardElement.dataset.id)}/regenerar`, {
      method: "POST",
    });
    let trabajo = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(trabajo.error || "No se pudo iniciar la nueva versión");
    const inicio = Date.now();
    while (trabajo.estado === "ejecutando") {
      const segundos = Math.floor((Date.now() - inicio) / 1000);
      const minutos = Math.floor(segundos / 60);
      const resto = String(segundos % 60).padStart(2, "0");
      avisar(`⏳ Generando otra versión… ${minutos}:${resto}`, "ok");
      await new Promise(resolve => setTimeout(resolve, 2000));
      const estado = await fetch(`/api/generar/${encodeURIComponent(trabajo.job_id)}`, {cache: "no-store"});
      trabajo = await estado.json().catch(() => ({}));
      if (!estado.ok) throw new Error(trabajo.error || "No se pudo consultar la generación");
    }
    if (trabajo.estado !== "terminado") {
      throw new Error(trabajo.error || "No se pudo generar otra versión");
    }
    state.vista = "todos";
    state.estado = trabajo.estado_trivia;
    state.lote = "";
    state.pagina = 1;
    document.querySelectorAll(".filter[data-vista]").forEach(b => b.classList.toggle("active", b.dataset.vista === "todos"));
    document.querySelectorAll(".filter[data-estado]").forEach(b => b.classList.toggle("active", b.dataset.estado === state.estado));
    filtroLote.value = "";
    await cargar();
    const mensaje = trabajo.estado_trivia === "pendiente"
      ? "Nueva versión guardada. Queda pendiente de revisión IA."
      : "La nueva versión quedó rechazada por los validadores de código; puedes verla en Todas → Rechazada.";
    avisar(
      [mensaje, trabajo.advertencia].filter(Boolean).join(" "),
      trabajo.estado_trivia === "pendiente" ? "ok" : "err",
    );
  } catch (e) {
    avisar(e.message || "No se pudo generar otra versión", "err");
  } finally {
    acciones.forEach((accion, indice) => { accion.disabled = estadoAcciones[indice]; });
    boton.textContent = textoOriginal;
  }
}

panelConsistencia.addEventListener("click", async e => {
  if (!e.target.matches("#iniciar-consistencia")) return;
  e.target.disabled = true;
  try {
    const r = await fetch("/api/consistencia", { method: "POST" });
    const datos = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(datos.error || "No se pudo iniciar la ronda");
    state.pagina = 1;
    await cargar();
  } catch (err) {
    avisar(err.message, "err");
    e.target.disabled = false;
  }
});
list.addEventListener("click", e => {
  const c = e.target.closest(".card");
  if (!c) return;
  if (e.target.matches("[data-publicable='true']")) etiquetar(c, true).catch(error);
  if (e.target.matches("[data-publicable='false']")) mostrarMotivos(c);
  if (e.target.matches(".motivo")) {
    const panel = c.querySelector(".motivos");
    const comentario = panel.querySelector(".comentario").value.trim();
    const motivo = e.target.dataset.motivo;
    if (motivo === "otro" && !comentario) {
      const aviso = panel.querySelector(".motivo-error");
      aviso.hidden = false;
      panel.querySelector(".comentario").focus();
      return;
    }
    etiquetar(c, false, motivo, comentario).catch(error);
  }
  if (e.target.matches("[data-eliminar='true']")) eliminar(c).catch(error);
  if (e.target.matches("[data-regenerar='true']")) generarOtraVersion(c);
  if (e.target.matches("[data-volver-revision='true']")) volverARevision(c).catch(error);
});
function error(e) { list.innerHTML = `<p class="empty">${escapeHtml(e.message)}</p>`; }
cargar().catch(error);
