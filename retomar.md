# Retomar: estado de la conversación

Este archivo resume lo que vamos hablando con Claude Code, para poder retomar si se corta el chat. Se actualiza en cada paso. La fuente de verdad sigue siendo `docs/SPEC_tp_seminario.md`.

## Estado al 2026-12-14

### Hecho
- **Fase 1, datos y validadores.** Skill `skills/trivia-quality`, 42 tests, baseline migrado a `datos/trivias.jsonl` (70 registros: 50 aprobadas, 18 a revisión, 2 rechazadas) y `reportes/tabla_filtros.md`. Un hallazgo: la respuesta correcta queda en la 2.ª posición en 54 de 68 casos (χ² p≈1e-23).
- **Fase 2, MCP.** `mcp_wikipedia/server.py` (FastMCP 3.4.15, solo lectura) con las tools `buscar_articulo` y `obtener_articulo`, que devuelven el `revision_id`. También tiene resources y el prompt `generar_trivia`. Se descartó `wikipedia-mcp` 2.0.1 porque no expone `revision_id`.

### Pendiente según el SPEC
3. Agente mínimo con `create_deep_agent`, un solo proveedor, que genere 5 trivias válidas.
4. Revisor con otro proveedor y `interrupt_on` (aprobación humana) al guardar.
5. Evaluación e informe en `docs/informe.md`.
6. Entrega: README, `.env.example`, comandos.

### Contexto del TP
- Notas privadas en `info.md` (está en `.gitignore`). Ahí está el resumen del deck `seminario2-deck.pdf`.
- Opción elegida: la **4**, un agente propio (harness) con DeepAgents. El plan B es Neumonía vs. AutoML (opción 1).
- DeepAgents ya es el harness (bucle, tools, planificador, subagentes, `interrupt_on`). Nosotros configuramos el modelo, las tools MCP, la skill y el revisor.

## Decisiones y pedidos del usuario
- 2026-12-14: llevar este `retomar.md` con lo que hablamos.
- 2026-12-14: **sumar ML al TP con un clasificador propio.** Ya lo había pedido antes, pero no quedó en el SPEC (la sección 9 todavía dice "opción 4 sin modelo de ML propio").
- 2026-12-14: **qué predice el clasificador:** "¿Publicarías esta trivia?", con respuesta **sí/no** y un **motivo**.
- 2026-12-14: **las etiquetas las pone el usuario** revisando las trivias a mano. Con esas etiquetas se entrena el modelo.
- 2026-12-14: **destino:** el sistema va a una **app deportiva**, no solo de Olavarría. Hay que ampliar los temas y artículos más allá de Olavarría.
- Descartado: el clasificador de dificultad (opción B).
- 2026-12-14: las preguntas al usuario van siempre numeradas (quedó anotado en `AGENTS.md`).

- 2026-12-14, respuestas del usuario:
  1. Motivos con **lista fija**, elegibles "con un botón" (en la aprobación humana: opciones numeradas).
  2. Las etiquetas se cargan en la **aprobación humana** (`interrupt_on`, Fase 4).
  3. Cantidad: la defino yo. Quedó en **≥300 etiquetas, con ≥80 "no"**, partición 80/20 estratificada.
  4. Alcance: **todos los deportes, foco en Argentina**, incluidos los referentes argentinos afuera (Messi, por ejemplo). El público son **deportistas y personas afines al deporte, no hinchas**.
- Todo esto quedó en el SPEC: sección 4.5 (clasificador), alcance temático en la 3 y nueva Fase 5 "Clasificador" (las fases siguientes se corrieron a 6 y 7).

- 2026-12-14, otra tanda de respuestas:
  1. El usuario quiere etiquetar con los **botones de la UI que ya tiene** (`web/` + `scripts/revisar_trivias.py`: Aprobada / A revisión / Eliminar) y sumarle el clasificador. Choca con dos reglas: no modificar `web/` ni `scripts/` (son baseline) y "sin UI nueva". Le propuse opciones y está pendiente que elija.
  2. **Gemini genera, Groq revisa.**
  3. Las claves ya están en `.env`.
  4. **Todavía no codear.**

- 2026-12-14, decisión sobre la UI:
  1. **Se modifica `web/` y `scripts/revisar_trivias.py`** (autorizado; quedó en `AGENTS.md`). `datos/resultados_trivia.json` sigue intocable.
  2. **Toda la revisión humana va por la UI**, nada en consola.
  3. Se **reemplazan** los botones viejos por **Publicar / No publicar + motivo**.
  - En el SPEC quedó la nueva sección 4.6 (UI de revisión) y se ajustaron la 4.5 y la Fase 4.

- 2026-12-14: **opción A para `interrupt_on`.** El agente pausa antes de `guardar_trivia` y la UI lo reanuda con la decisión humana. El usuario pidió **resolver definiciones antes de codear**.
- Aclaración: `interrupt_on` no impide que la trivia se guarde. **Toda trivia se guarda** (regla de AGENTS.md). Lo que impide es que quede **publicable** sin el visto bueno humano, y registra cada decisión (sí/no + motivo) para medir la tasa de aprobación humana y entrenar el clasificador.

- 2026-12-14, definiciones respondidas:
  1. A la UI llegan también las **rechazadas por el revisor**, en una **sección aparte**. Las que rechaza el código solo se registran. Resuelto: la sección queda como **registro**, con botones opcionales, y el usuario revisa una **muestra al azar de ~30** para estimar cuánto falla el revisor.
  2. El veredicto del revisor y la predicción del clasificador se muestran **después** de que el humano decide.
  3. Lotes de **10**.
  4. **No se edita** en la UI. Un arreglo menor se marca como "No publicar" con motivo `redaccion` y un comentario.
  - Pasado al SPEC 4.6.

## Revisión general de definiciones (en curso, 2026-12-14)
El usuario pidió revisar las definiciones del proyecto en general antes de codear. Le pasé estas preguntas:
1. Selección de artículos: ¿lista semilla curada o búsqueda libre del agente?
2. Comparación con el baseline: el baseline es casi todo de Olavarría y el alcance nuevo es nacional.
3. ¿Re-etiquetar las 68 trivias del baseline en la UI nueva?
4. Fuga entre train y test: partir por artículo (GroupKFold).
5. Dificultad: ¿se mantienen las métricas de Spearman y κ o se sacan?
6. ¿Una segunda persona etiqueta una muestra (κ entre anotadores)?
7. Hipótesis del pre-registro.

## Pendiente con el profesor
- Formato y fecha de entrega.

## Próximo paso
Cerrar la revisión general, pasarla al SPEC y recién ahí pasar a la Fase 3.
