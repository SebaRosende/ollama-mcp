const state = { filter: "validacion", tema: "todos", trivias: [] };
const list = document.querySelector("#list");
const summary = document.querySelector("#summary");

const estadoTexto = {
  aprobada: "Aprobada",
  aprobada_automaticamente: "Aprobada automáticamente",
  a_revision: "A revisión",
  eliminada: "Eliminada",
  error: "Error",
};
const dificultadTexto = { facil: "Fácil", media: "Media", dificil: "Difícil" };
const temaTexto = {
  deportes: "Deportes",
  olavarria_zona: "Olavarría y zona",
  argentina: "Argentina",
  argentinos_mundo: "Argentinos del mundo",
  cultura_geografia: "Cultura y geografía",
};

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>'"]/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;",
  }[char]));
}

async function cargar() {
  list.innerHTML = '<p class="empty">Cargando...</p>';
  const respuesta = await fetch(`/api/trivias?estado=${encodeURIComponent(state.filter)}&tema=${encodeURIComponent(state.tema)}`);
  if (!respuesta.ok) throw new Error("No se pudieron cargar las trivias");
  state.trivias = (await respuesta.json()).trivias;
  render();
}

function render() {
  const aprobadas = state.trivias.filter((t) => ["aprobada", "aprobada_automaticamente"].includes(t.estado)).length;
  summary.textContent = `${state.trivias.length} trivia(s) en esta vista · ${aprobadas} aprobada(s)`;
  document.querySelectorAll(".filter").forEach((button) => {
    button.classList.toggle("active", button.dataset.filter === state.filter);
  });

  if (!state.trivias.length) {
    list.innerHTML = '<p class="empty">No hay trivias en este estado.</p>';
    return;
  }
  list.innerHTML = state.trivias.map(renderCard).join("");
}

function renderCard(trivia) {
  const opciones = (trivia.opciones || []).map((opcion) => `
    <li class="option ${opcion.correcta ? "correct" : ""}">
      ${escapeHtml(opcion.texto)}${opcion.correcta ? '<b>RESPUESTA CORRECTA</b>' : ""}
    </li>`).join("");
  const estado = trivia.estado || "sin_estado";
  return `<article class="card">
    <div class="card-head">
      <div><p class="title">${escapeHtml(trivia.archivo)}</p><h2 class="question">${escapeHtml(trivia.pregunta || "Sin pregunta")}</h2></div>
      <span class="status ${escapeHtml(estado)}">${escapeHtml(estadoTexto[estado] || estado)}</span>
    </div>
    <ul class="options">${opciones}</ul>
    <div class="details">
      <div class="meta-grid">
        <div><div class="label">Dificultad</div>
          <select class="difficulty" data-id="${trivia.id}" aria-label="Dificultad">
            <option value="">Sin definir</option>
            ${Object.entries(dificultadTexto).map(([valor, texto]) => `<option value="${valor}" ${trivia.dificultad === valor ? "selected" : ""}>${texto}</option>`).join("")}
          </select>
        </div>
        <div><div class="label">Categoría</div>${escapeHtml(trivia.categoria || "Sin categoría")}</div>
        <div><div class="label">Tema</div>
          <select class="topic" data-id="${trivia.id}" aria-label="Tema">
            <option value="">Sin definir</option>
            ${Object.entries(temaTexto).map(([valor, texto]) => `<option value="${valor}" ${trivia.tema === valor ? "selected" : ""}>${texto}</option>`).join("")}
          </select>
        </div>
        <div><div class="label">Subtema</div>
          <input class="subtopic" data-id="${trivia.id}" value="${escapeHtml(trivia.subtema || "")}" placeholder="Ej.: básquet">
        </div>
        <div><div class="label">Proveedor / modelo</div>${escapeHtml([trivia.proveedor, trivia.modelo].filter(Boolean).join(" · ") || "Sin datos")}</div>
      </div>
      <div><div class="label">Explicación</div>${escapeHtml(trivia.explicacion || "Sin explicación")}</div>
      <div><div class="label">Evidencia</div><blockquote class="evidence">${escapeHtml(trivia.evidencia || "Sin evidencia")}</blockquote></div>
    </div>
    <div class="actions">
      <button class="action approve" data-id="${trivia.id}" data-status="aprobada">Aprobada</button>
      <button class="action review" data-id="${trivia.id}" data-status="a_revision">A revisión</button>
      <button class="action remove" data-id="${trivia.id}" data-status="eliminada">Eliminar de la trivia</button>
    </div>
  </article>`;
}

async function cambiarEstado(id, estado) {
  const respuesta = await fetch(`/api/trivias/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ estado }),
  });
  if (!respuesta.ok) throw new Error("No se pudo guardar el estado");
  // Sacamos la tarjeta de la vista actual para poder avanzar limpiando la cola.
  state.trivias = state.trivias.filter((trivia) => trivia.id !== Number(id));
  render();
}

document.querySelectorAll(".filter").forEach((button) => {
  button.addEventListener("click", () => { state.filter = button.dataset.filter; cargar().catch(mostrarError); });
});
document.querySelector("#refresh").addEventListener("click", () => cargar().catch(mostrarError));
document.querySelector("#topic-filter").addEventListener("change", (event) => {
  state.tema = event.target.value;
  cargar().catch(mostrarError);
});
list.addEventListener("click", (event) => {
  const button = event.target.closest("[data-status]");
  if (!button) return;
  const accion = button.dataset.status === "eliminada" ? "eliminar esta trivia" : `marcarla como ${estadoTexto[button.dataset.status].toLowerCase()}`;
  if (confirm(`¿Querés ${accion}?`)) cambiarEstado(button.dataset.id, button.dataset.status).catch(mostrarError);
});
list.addEventListener("change", (event) => {
  const select = event.target.closest(".difficulty, .topic");
  if (!select || !select.value) return;
  const campo = select.classList.contains("difficulty") ? "dificultad" : "tema";
  fetch(`/api/trivias/${select.dataset.id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ [campo]: select.value }),
  }).catch(mostrarError);
});
list.addEventListener("change", (event) => {
  const input = event.target.closest(".subtopic");
  if (!input) return;
  fetch(`/api/trivias/${input.dataset.id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ subtema: input.value }),
  }).catch(mostrarError);
});
function mostrarError(error) { list.innerHTML = `<p class="empty">${escapeHtml(error.message)}</p>`; }
cargar().catch(mostrarError);
