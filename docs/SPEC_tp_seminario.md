# SPEC — Agente de trivias con MCP Wikipedia, Skill y DeepAgents

> Documento para el agente del IDE. Leelo entero antes de tocar código. Si algo es ambiguo, preguntá; no inventes.

## 1. Objetivo
Evolucionar el proyecto `trivia-wikipedia` (hoy: scripts que llaman a la API de Wikipedia y a Gemini/Groq) hacia un **agente** que genera trivias verificables, para el TP de aprobación del seminario (opción 4: agente propio con DeepAgents, más MCP y skill). El TP debe incluir una **evaluación reproducible con datos**.

## 2. Restricciones (obligatorias)
- **LLM:** generador **Gemini** (`GEMINI_API_KEY`), revisor **OpenRouter** (`OPENROUTER_API_KEY`, con fallback de modelos) y respaldo **Groq** (`GROQ_API_KEY`). Se descartaron OpenAI directo y Bedrock (2026-12-14). **Nada de Ollama** (ignorar `ollama/` y `experimentos/probar_trivia.py`).
- **Wikipedia:** solo a través de un **servidor MCP**. El agente no usa `requests` ni la API REST directamente (`scripts/recolector.py` queda como baseline legado, no se toca).
- **Framework:** DeepAgents (`create_deep_agent`) con subagentes y skills.
- **Seguridad:** nunca imprimir, loguear ni commitear claves. Claves solo en `.env` (ya ignorado). El MCP es de solo lectura. Revisar cualquier skill/servidor de terceros antes de usarlo.
- **No borrar ni modificar** `scripts/` ni `datos/resultados_trivia.json`. El código nuevo va en carpetas nuevas. **Excepción autorizada:** `web/` y `scripts/revisar_trivias.py` se adaptan como UI de revisión (ver 4.6).
- Idioma de código/comentarios/docs: español, igual que el repo.

## 3. Arquitectura
```
Usuario ──► Agente principal (DeepAgents, orquestador)
              ├─ tools MCP Wikipedia  (buscar_articulo, obtener_articulo)   [solo lectura]
              ├─ tools locales        (validar_trivia, guardar_trivia, listar_trivias)
              ├─ skill  trivia-quality (reglas + validadores)
              ├─ subagente `revisor`   (otro proveedor LLM que el generador)
              └─ interrupt_on=guardar_trivia  → aprobación humana (HITL)
```
**Alcance temático:** todos los deportes, con foco en Argentina, e incluye a los referentes argentinos que compiten afuera (por ejemplo, Messi). El público es deportistas y personas afines al deporte, no hinchas. El destino final es una app deportiva.

**Selección de artículos:** una lista semilla curada en `datos/temas.csv` (100 a 150 temas: deportistas, clubes, torneos y selecciones argentinas de todos los deportes, más los referentes que compiten afuera). La arma el agente de código y la corrige el usuario. El agente recibe un tema de la lista y busca el artículo por MCP; no busca libremente. Columnas: `tema, deporte, tipo (deportista|club|torneo|seleccion), ambito (local|exterior), prioridad`. Los lotes se balancean por deporte.

**Tono:** español **neutro e impersonal** ("¿Quién…?", sin voseo).

Flujo por trivia: elegir tema → buscar y leer artículo (MCP) → generar una o varias candidatas según la longitud y diversidad informativa del artículo → validar por código → el revisor las critica → si pasan, pedir aprobación y guardar; si no, guardar como **rechazada con motivo**.

- Generador y revisor usan **proveedores distintos** (generador Gemini, revisor OpenRouter) para evitar que un modelo avale sus propios errores. Configurable por variables de entorno.
- El orquestador usa el planificador (`write_todos`) de DeepAgents; el contexto del artículo se pasa por archivo, no por el chat.

## 4. Componentes

### 4.1 Servidor MCP de Wikipedia
- Preferir un servidor existente de Wikipedia en español (buscar uno mantenido; **verificar** licencia, tools que expone y que sea solo lectura). Si no hay uno adecuado, escribir uno propio con FastMCP en `mcp_wikipedia/server.py`.
- Tools mínimas: `buscar_articulo(consulta, limite)` → títulos; `obtener_articulo(titulo)` → `{titulo, url, texto, revision_id, fecha_consulta}`.
- Idioma fijo `es`. Timeouts y errores claros (no excepciones sin capturar).
- El agente se conecta con `langchain-mcp-adapters` (cliente MCP). Transporte stdio.
- Cada artículo obtenido se guarda en `datos/articulos/` para poder reproducir.

### 4.2 Skill `trivia-quality`
Ubicación: `skills/trivia-quality/`.
```
SKILL.md              # frontmatter (name, description) + reglas; progressive disclosure
scripts/validar.py    # evidencia, estructura, opciones únicas, 1 sola correcta
scripts/mezclar.py    # baraja opciones con semilla
scripts/duplicados.py # similitud contra trivias ya guardadas
references/reglas.md  # reglas del prompt actual de generar_lote.py
```
- `SKILL.md` describe cuándo usarla y el procedimiento; el detalle va en `references/` (se carga bajo demanda).
- Reglas a codificar (tomadas de `generar_lote.py`): 4 opciones, 1 correcta, evidencia textual exacta del artículo, sin hechos "actuales", distractores creíbles, explicación coherente con la evidencia.
- Los validadores son **código puro**, sin LLM, con tests (`tests/`). Se exponen también como tools locales para que el agente los llame sin shell.
- Corregir el sesgo conocido: la correcta está en 2.ª posición en 54 de 68 trivias. `mezclar.py` debe aleatorizar tras validar (semilla guardada en el registro).
- Normalizar la comparación de evidencia (espacios, comillas, guiones) pero **sin** admitir paráfrasis.

### 4.3 Subagente `revisor`
Define `system_prompt` propio y no ve el razonamiento del generador, solo: artículo, pregunta, opciones, evidencia, explicación. Devuelve JSON:
`{"sustenta_respuesta": bool, "unica_correcta": bool, "ambiguedad": str|null, "dificultad_sugerida": "facil|media|dificil", "motivo": str}`.
Cubre lo que el código no puede: que la evidencia **respalde de verdad** la opción marcada y que los distractores no sean también correctos.

### 4.4 Persistencia
**Fuente de verdad: SQLite** en `datos/trivias.db` (trivias, etiquetas humanas, lotes y estados). La UI y el agente escriben a la vez, así que se usan transacciones. El esquema usa SQL portable (tipos estándar, fechas ISO 8601, JSON como texto) para migrar después a **Postgres**, la base de la app.
- `datos/temas.csv` sigue en CSV porque se edita a mano, y se importa a la base.
- `datos/articulos/*.json` siguen como archivos: son copias fijas para reproducir.
- `datos/trivias.jsonl` pasa a ser un **export** generado desde la base, para versionar en git (el `.db` no se commitea). El código de la Fase 1 que lee el `.jsonl` se adapta a la base.

Campos, una fila por intento, **incluyendo rechazadas**:
`id, titulo, url, revision_id, pregunta, opciones, correcta_idx, evidencia, explicacion, proveedor_gen, modelo_gen, proveedor_rev, veredicto_codigo{...}, veredicto_revisor{...}, estado(aprobada|rechazada|a_revision), motivo_rechazo, dificultad_llm, dificultad_revisor, semilla, timestamps`.
Script único de migración que importe las 70 trivias actuales a este formato (marcando `origen: "baseline"`).
Revisión humana (ver 4.5): tabla aparte **`etiquetas`** (`trivia_id`, `ronda` principal|consistencia, `publicable`, `motivo`, `comentario`, `revisado_por`, `revisado_en`), porque una trivia se etiqueta dos veces si cae en la re-etiqueta de consistencia. Código: `almacen/db.py`.

### 4.5 Clasificador "¿publicarías esta trivia?" (ML propio)
- **Qué predice:** si una trivia es publicable (**sí/no**) y, si no, el **motivo** según la lista fija.
- **Etiquetas:** las pone el usuario a mano en la **UI de revisión** (4.6), con botones.
- **Motivos fijos del "no":**
  1. `evidencia_no_sustenta`: la evidencia no respalda la respuesta marcada.
  2. `ambigua`: hay más de una correcta o el enunciado es confuso.
  3. `obvia`: es demasiado fácil o la respuesta se deduce del enunciado.
  4. `desactualizada`: depende de un dato que cambia (récord vigente, club actual).
  5. `poco_interesante`: no le aporta a un deportista ni a alguien afín al deporte.
  6. `redaccion`: errores de redacción u ortografía.
  7. `fuera_de_alcance`: no es deportiva o no tiene relación con Argentina.
  8. `otro`: requiere comentario.
- **Datos:** mínimo aceptable de **200 trivias etiquetadas** (las 68 del baseline más unas 130 nuevas), con objetivo de **300**. Al menos 60 "no" (si faltan, se generan más). Con menos de 300 se aclara en el informe que los IC son más anchos. Una partición estratificada fija con semilla y **agrupada por artículo**, para que las trivias de un mismo artículo no queden repartidas entre train y test: 80 % para entrenar (con validación cruzada de 5 folds repetida, también agrupada por artículo) y 20 % de test, que se evalúa una sola vez al final.
- **Variables:** rasgos calculados por código (longitudes, solapamiento de la pregunta con la evidencia, similitud entre distractores, longitud del artículo, deporte, veredictos de los validadores y del revisor), más TF-IDF de la pregunta.
- **Modelos:** una línea base trivial (la clase mayoritaria), el veredicto del revisor LLM tomado como clasificador, regresión logística y random forest. Si se puede instalar, AutoGluon con la misma partición y la misma métrica (conecta con la opción 1 del TP).
- **Métrica principal:** F1 de la clase "no publicar" y PR-AUC, con IC por bootstrap. El motivo se reporta como matriz de confusión descriptiva, sin conclusiones si hay pocos casos por clase.
- **Consistencia del etiquetador:** hay un solo etiquetador. Para medir cuán estable es su criterio, como mínimo **2 días después** la UI le vuelve a mostrar **40 trivias al azar**, sin indicar su decisión anterior, y se calcula el κ intra-anotador. Que haya un solo etiquetador figura en el informe como límite.
- La UI muestra la predicción del clasificador en cada tarjeta, una vez entrenado.
- **Código:** `clasificador/` (entrenar.py, features.py, evaluar.py), con tests de `features.py`.

### 4.6 UI de revisión (adaptación de `web/` + `scripts/revisar_trivias.py`)
- Toda la revisión humana se hace en la UI, no en consola.
- Lee y escribe `datos/trivias.jsonl` (ya no `datos/resultados_trivia.json`).
- Los botones Aprobada / A revisión / Eliminar se **reemplazan** por **Publicar** / **No publicar**. "No publicar" despliega los 8 motivos de 4.5 como botones, más un comentario opcional.
- Guarda `publicable_humano`, `motivo_humano`, `comentario_humano` y `revisado_en`.
- Una trivia ya etiquetada muestra su decisión humana como estado visible (`Publicar (humano)` o `No publicar (humano)`), sin cambiar el estado del flujo de IA. Para modificarla, se debe reabrir la decisión humana.
- El filtro `Pendiente revisión humana` muestra solo trivias sin etiqueta humana, aunque su estado del flujo de IA sea `a_revision`.
- Muestra la predicción del clasificador (sí/no, motivo, probabilidad) cuando exista, **recién después** de que el humano decide. Lo mismo con el veredicto del revisor, para no sesgar la etiqueta.
- **Ronda de consistencia:** la vista «Consistencia» sortea una sola vez 40 trivias etiquetadas hace 2 días o más y las muestra sin la decisión previa, el estado ni el veredicto. Se guarda como `ronda = consistencia`, sin tocar la etiqueta principal; `evaluar.py` calcula el κ.
- **No se edita** la trivia en la UI: solo Publicar / No publicar. Para un arreglo menor se marca "No publicar" con motivo `redaccion` y un comentario.
- Las trivias marcadas "No publicar" que fueron generadas por el agente ofrecen **Generar otra versión**. El motivo seleccionado guía la corrección sin requerir un comentario, excepto para `otro`; la versión original y su etiqueta se conservan, y la nueva queda vinculada a ella y vuelve a validación/revisión IA sin publicarse automáticamente.
- **Lotes de 10 trivias.** El agente pausa con `interrupt_on` antes de `guardar_trivia` y la UI reanuda con la decisión (checkpointer de LangGraph en SQLite, para poder cerrar la UI y retomar el lote).
- **Qué llega a la UI:** las que pasan el código y el revisor van a la cola principal. Las que **rechaza el revisor** van a una sección aparte, "Rechazadas por el revisor". Las que el usuario marca como no publicables quedan en "No publicar (humano)", separadas de los rechazos IA. Las que **rechaza el código** solo se guardan (estado `rechazada` + motivo) y no se muestran.

## 5. Evaluación (parte de datos del TP)
Definir **hipótesis y métricas antes de correr** (pre-registro en `docs/preregistro.md`). Hipótesis acordadas:
- **H1:** con el agente, la posición de la respuesta correcta es uniforme (χ² no significativo). En el baseline, el 79 % caía en la 2.ª opción.
- **H2:** la tasa de aprobación humana del agente es igual o mayor que la del baseline, sobre los mismos artículos.
- **H3:** el clasificador supera a la clase mayoritaria y al revisor LLM en F1 de la clase "no publicar".

**Brazos:** el agente también genera sobre **los mismos artículos del baseline** (Olavarría), solo para la comparación baseline contra agente. El resto del trabajo usa el alcance nacional. Las 68 trivias del baseline se **re-etiquetan** en la UI con Publicar / No publicar, con el mismo criterio que las del agente, y esas etiquetas también cuentan para el clasificador.


| Métrica | Baseline (70 trivias actuales) | Agente |
|---|---|---|
| % que pasa cada filtro (estructura, evidencia, duplicado, revisor) | calcular con los validadores nuevos | idem |
| Distribución de posición de la correcta (χ² contra uniforme) | 79 % en 2.ª posición | esperado ≈ 25 % cada una |
| % con evidencia que sustenta la respuesta (muestra revisada a mano, n≥30) | medir | medir |
| Tasa de rechazo y motivos | n/a | medir |
| Costo/latencia/429 por trivia aprobada | n/a | medir |
| % aprobación humana en la UI (re-etiquetado) | medir | medir |

Reglas: mismas semillas y mismos artículos para ambos brazos; reportar incertidumbre (IC) y n; no inferir de muestras chicas. Guardar resultados en `reportes/` con un script `evaluar.py` que regenere todas las tablas.

## 6. Estructura de repo propuesta
```
trivia-wikipedia/
  agente/            agente.py (create_deep_agent), config.py, tools.py, subagentes.py
  mcp_wikipedia/     server.py (solo si no se usa uno existente)
  skills/trivia-quality/
  evaluacion/        evaluar.py, migrar_baseline.py
  tests/
  reportes/  docs/  datos/
  AGENTS.md          instrucciones cortas para agentes de código
```

## 7. Fases y criterios de aceptación
1. **Datos y validadores:** migrar baseline + `validar.py`/`mezclar.py`/`duplicados.py` con tests → medir baseline. *Hecho cuando:* `pytest` pasa y hay tabla de filtros del baseline.
2. **MCP:** conectar servidor Wikipedia, `buscar` y `obtener` desde un script mínimo. *Hecho cuando:* se obtiene un artículo en español y queda guardado con `revision_id`.
3. **Agente mínimo:** `create_deep_agent` con tools MCP + locales y la skill, un solo proveedor. *Hecho cuando:* genera 5 trivias válidas de punta a punta.
4. **Revisor + HITL:** subagente con otro proveedor, `interrupt_on` en guardar. *Hecho cuando:* rechazos quedan guardados con motivo y la aprobación humana se hace desde la UI (4.6) y queda guardada como etiqueta.
5. **Clasificador:** con ≥200 etiquetas humanas (objetivo 300), entrenar y evaluar según 4.5. *Hecho cuando:* hay una tabla de modelos con IC en `reportes/`.
6. **Evaluación y reporte:** correr ambos brazos, `evaluar.py`, informe (`docs/informe.md`) **simple**, con resultados, límites y amenazas a la validez, sin revisión de literatura.
7. **Entrega:** **reescribir el README** al terminar el TP, con instalación, `.env.example`, comandos, y qué se ejecutó y qué no.

## 7 bis. Calendario
**Entrega: postergada, fecha a definir** (decisión del usuario, 2026-12-22; antes, 24/12/2026). Las fechas de la tabla son las del plan original. Lo más lento es juntar las etiquetas humanas, así que se prioriza tener el agente y la UI andando cuanto antes.

| Días | Qué |
|---|---|
| 15–16/12 | Fase 3: SQLite, `temas.csv`, agente mínimo |
| 17–18/12 | Fase 4: revisor, UI Publicar / No publicar, `interrupt_on` |
| 18–21/12 | Generar y etiquetar (~60–80 por día; las 68 del baseline primero) |
| 21/12 | Re-etiqueta de consistencia (40 al azar) |
| 22/12 | Clasificador y evaluación |
| 23/12 | Informe simple y README |
| 24/12 | Entrega |

Si hay atraso, se recorta en este orden: primero AutoGluon y después la comparación sobre los artículos de Olavarría.

## 8. Fuera de alcance
Ollama/modelos locales, UI nuevas aparte de la adaptación de `web/` (4.6) y del juego `juego/` (aprobado el 2026-12-22, `docs/SPEC_front_trivia.md`), fine-tuning, uso de la API REST de Wikipedia desde el agente, despliegue.

### Notas para la app (después del TP, no se implementan ahora)
- **Objetivo de la app:** automatizar lo más posible (búsqueda de datos, pregunta, respuestas, dificultad), con una revisión humana final. El clasificador funcionaría como prefiltro antes de esa revisión. La dificultad se sigue guardando (`dificultad_llm`, `dificultad_revisor`) aunque el TP no la evalúe.
- **Licencia:** el texto de Wikipedia es CC BY-SA. La app debe atribuir la fuente (link al artículo y a la revisión, que ya se guardan) y revisar en sus políticas el "compartir igual" de las trivias derivadas.
- **Plan de Gemini:** en el plan gratuito Google puede usar los datos enviados y la cuota es baja. Para producción conviene el plan pago.

## 9. Riesgos y preguntas abiertas
- Límites gratuitos de Gemini/Groq (429): reintentos con backoff y reanudación; guardar progreso.
- Nombres de modelo y versiones de `deepagents`/`langchain-mcp-adapters` cambian: **verificar en la documentación vigente** antes de fijar `requirements.txt`; pinear versiones.
- Confirmar con el profesor (Andrés Díaz Pace) la opción 4 con el clasificador propio (4.5) y cuánta evaluación esperan.
- Llegar a 300 etiquetas humanas lleva tiempo y cuota de API: se generan en tandas y se guarda el progreso.
- Las métricas de dificultad (Spearman, κ) se sacaron del alcance (2026-12-14).
