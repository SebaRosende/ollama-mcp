const state = { vista: "cola", trivias: [], motivos: [] };
const list = document.querySelector("#list");
const summary = document.querySelector("#summary");
const motivoTexto = {
  evidencia_no_sustenta: "La evidencia no sustenta la respuesta", ambigua: "Ambigua",
  obvia: "Obvia", desactualizada: "Desactualizada", poco_interesante: "Poco interesante",
  redaccion: "Redacción", fuera_de_alcance: "Fuera de alcance", otro: "Otro",
};
function escapeHtml(value) { return String(value ?? "").replace(/[&<>'"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;","'":"&#39;",'"':"&quot;"}[c])); }
async function cargar() {
  list.innerHTML = "<p class='empty'>Cargando…</p>";
  const r = await fetch(`/api/trivias?vista=${state.vista}&limite=10`);
  if (!r.ok) throw new Error("No se pudieron cargar las trivias");
  const datos = await r.json(); state.trivias = datos.trivias; state.motivos = datos.motivos; render();
}
function render() {
  summary.textContent = `${state.trivias.length} trivia(s) · lote máximo de 10`;
  document.querySelectorAll(".filter").forEach(b => b.classList.toggle("active", b.dataset.vista === state.vista));
  list.innerHTML = state.trivias.length ? state.trivias.map(t => card(t)).join("") : "<p class='empty'>No hay trivias en esta vista.</p>";
}
function card(t) {
  const opciones = (t.opciones || []).map(o => `<li class="option">${escapeHtml(o.texto)}</li>`).join("");
  const decidido = Boolean(t.etiqueta_humana);
  const veredicto = decidido && t.veredicto_revisor ? `<div class="after"><b>Veredicto del revisor:</b> ${escapeHtml(t.veredicto_revisor.motivo || "Aprobada por el revisor")}</div>` : "";
  const prediccion = decidido && t.prediccion_clasificador ? `<div class="after"><b>Predicción:</b> ${escapeHtml(t.prediccion_clasificador)}</div>` : "";
  return `<article class="card" data-id="${escapeHtml(t.id)}"><p class="title">${escapeHtml(t.titulo || t.archivo)}</p><h2>${escapeHtml(t.pregunta || "Sin pregunta")}</h2><ol class="options">${opciones}</ol><p><b>Evidencia:</b> ${escapeHtml(t.evidencia)}</p><p><b>Explicación:</b> ${escapeHtml(t.explicacion)}</p><div class="decision"><button class="publish" data-publicable="true">Publicar</button><button class="no-publish" data-publicable="false">No publicar</button></div><div class="motivos" hidden>${state.motivos.map(m => `<button class="motivo" data-motivo="${m}">${motivoTexto[m] || m}</button>`).join("")}<textarea class="comentario" placeholder="Comentario opcional"></textarea></div>${veredicto}${prediccion}</article>`;
}
async function etiquetar(cardElement, publicable, motivo = null) {
  const comentario = cardElement.querySelector(".comentario")?.value || "";
  if (!publicable && !motivo) { cardElement.querySelector(".motivos").hidden = false; return; }
  if (!publicable && motivo === "otro" && !comentario.trim()) { alert("Agregá un comentario para 'Otro'."); return; }
  const r = await fetch(`/api/trivias/${encodeURIComponent(cardElement.dataset.id)}`, { method: "PATCH", headers: {"Content-Type":"application/json"}, body: JSON.stringify({publicable, motivo, comentario}) });
  if (!r.ok) throw new Error("No se pudo guardar la etiqueta");
  state.trivias = state.trivias.filter(t => t.id !== cardElement.dataset.id); render();
}
document.querySelectorAll(".filter").forEach(b => b.addEventListener("click", () => { state.vista = b.dataset.vista; cargar().catch(error); }));
document.querySelector("#refresh").addEventListener("click", () => cargar().catch(error));
document.querySelector("#resume-lote").addEventListener("click", async () => {
  const lote = document.querySelector("#lote-id").value.trim();
  if (!lote) return error(new Error("Indicá el lote pausado"));
  const r = await fetch(`/api/lotes/${encodeURIComponent(lote)}/reanudar`, { method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify({decision: "approve", cantidad: 10}) });
  if (!r.ok) { const dato = await r.json().catch(() => ({})); throw new Error(dato.error || "No se pudo reanudar"); }
  cargar().catch(error);
});
list.addEventListener("click", e => { const c = e.target.closest(".card"); if (!c) return; if (e.target.matches("[data-publicable='true']")) etiquetar(c, true).catch(error); if (e.target.matches("[data-publicable='false']")) etiquetar(c, false).catch(error); if (e.target.matches(".motivo")) etiquetar(c, false, e.target.dataset.motivo).catch(error); });
function error(e) { list.innerHTML = `<p class="empty">${escapeHtml(e.message)}</p>`; }
cargar().catch(error);
