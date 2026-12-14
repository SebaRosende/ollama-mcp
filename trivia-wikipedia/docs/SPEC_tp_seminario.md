# SPEC — Agente de trivias con MCP Wikipedia, Skill y DeepAgents

> Documento para el agente del IDE. Leelo entero antes de tocar código. Si algo es ambiguo, preguntá; no inventes.

## 1. Objetivo
Evolucionar el proyecto `trivia-wikipedia` (hoy: scripts que llaman a la API de Wikipedia y a Gemini/Groq) hacia un **agente** que genera trivias verificables, para el TP de aprobación del seminario (opción 4: agente propio con DeepAgents, más MCP y skill). El TP debe incluir una **evaluación reproducible con datos**.

## 2. Restricciones (obligatorias)
- **LLM:** Gemini (`GEMINI_API_KEY`) y/o Groq (`GROQ_API_KEY`) por API. **Nada de Ollama** (ignorar `ollama/` y `experimentos/probar_trivia.py`).
- **Wikipedia:** solo a través de un **servidor MCP**. El agente no usa `requests` ni la API REST directamente (`scripts/recolector.py` queda como baseline legado, no se toca).
- **Framework:** DeepAgents (`create_deep_agent`) con subagentes y skills.
- **Seguridad:** nunca imprimir, loguear ni commitear claves. Claves solo en `.env` (ya ignorado). El MCP es de solo lectura. Revisar cualquier skill/servidor de terceros antes de usarlo.
- **No borrar ni modificar** `scripts/`, `datos/resultados_trivia.json` ni `web/`. El código nuevo va en carpetas nuevas.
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
Flujo por trivia: elegir tema → buscar y leer artículo (MCP) → generar candidata → validar por código → revisor la critica → si pasa, pedir aprobación y guardar; si no, guardar como **rechazada con motivo**.

- Generador y revisor usan **proveedores distintos** (p. ej. generador Gemini, revisor Groq) para evitar que un modelo avale sus propios errores. Configurable por variables de entorno.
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
`datos/trivias.jsonl`, una línea por intento, **incluyendo rechazadas**:
`id, titulo, url, revision_id, pregunta, opciones, correcta_idx, evidencia, explicacion, proveedor_gen, modelo_gen, proveedor_rev, veredicto_codigo{...}, veredicto_revisor{...}, estado(aprobada|rechazada|a_revision), motivo_rechazo, dificultad_llm, dificultad_revisor, semilla, timestamps`.
Script único de migración que importe las 70 trivias actuales a este formato (marcando `origen: "baseline"`).

## 5. Evaluación (parte de datos del TP)
Definir **hipótesis y métricas antes de correr** (pre-registro en `docs/preregistro.md`).

| Métrica | Baseline (70 trivias actuales) | Agente |
|---|---|---|
| % que pasa cada filtro (estructura, evidencia, duplicado, revisor) | calcular con los validadores nuevos | idem |
| Distribución de posición de la correcta (χ² contra uniforme) | 79 % en 2.ª posición | esperado ≈ 25 % cada una |
| % con evidencia que sustenta la respuesta (muestra revisada a mano, n≥30) | medir | medir |
| Tasa de rechazo y motivos | n/a | medir |
| Dificultad vs proxy (Spearman: dificultad LLM vs longitud del artículo y/o vistas) | medir | medir |
| Acuerdo generador–revisor en dificultad (κ) | n/a | medir |
| Costo/latencia/429 por trivia aprobada | n/a | medir |
| % aprobación humana en el panel | 50/70 revisadas | medir |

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
4. **Revisor + HITL:** subagente con otro proveedor, `interrupt_on` en guardar. *Hecho cuando:* rechazos quedan guardados con motivo y el flujo pausa para aprobación.
5. **Evaluación y reporte:** correr ambos brazos, `evaluar.py`, informe (`docs/informe.md`) con límites y amenazas a la validez.
6. **Entrega:** README con instalación, `.env.example`, comandos, y qué se ejecutó y qué no.

## 8. Fuera de alcance
Ollama/modelos locales, nuevas UI, fine-tuning, uso de la API REST de Wikipedia desde el agente, despliegue.

## 9. Riesgos y preguntas abiertas
- Límites gratuitos de Gemini/Groq (429): reintentos con backoff y reanudación; guardar progreso.
- Nombres de modelo y versiones de `deepagents`/`langchain-mcp-adapters` cambian: **verificar en la documentación vigente** antes de fijar `requirements.txt`; pinear versiones.
- Confirmar con el profesor (Andrés Díaz Pace) que la opción 4 sin modelo de ML propio es aceptable y cuánta evaluación esperan.
- ¿Qué proxy de dificultad usamos si no hay acceso a vistas de Wikipedia? (por defecto: longitud del artículo).
