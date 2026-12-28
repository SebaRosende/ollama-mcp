# Agente de trivias deportivas desde Wikipedia

TP de Seminario (opción 4: agente propio con DeepAgents, más MCP y skill). El agente lee artículos de Wikipedia en
español por un servidor MCP propio, genera preguntas de opción múltiple con evidencia textual, las controla por código y
con un LLM revisor, y deja la decisión de publicar a una persona.

- **Informe del TP:** [`docs/informe.md`](docs/informe.md) (arquitectura, resultados y límites).
- **Especificación:** [`docs/SPEC_tp_seminario.md`](docs/SPEC_tp_seminario.md).
- **Tablas generadas:** [`reportes/`](reportes/).

## Antes de correr nada en un clon

La base `datos/trivias.db` no se versiona. El repo trae su export completo, `datos/trivias.jsonl` (trivias y etiquetas),
pero **todavía no hay un comando que lo vuelva a cargar**. En un clon recién bajado:

| Se puede | No se puede |
|---|---|
| Instalar y correr las pruebas | Regenerar los reportes con los datos del trabajo |
| Probar el servidor MCP | Ver las trivias en el panel o jugarlas |
| Leer los datos y los reportes versionados | |

**No correr en un clon** `python -m evaluacion.evaluar` ni `python evaluacion/migrar_baseline.py`: el primero reemplaza
los reportes por tablas vacías y el segundo reescribe `datos/trivias.jsonl` dejando solo las trivias del baseline.

## Instalación

Probado en Windows 11 con Python 3.11.9 (en Linux no se probó).

```
python -m venv venv
venv\Scripts\activate          # Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env         # Linux: cp .env.example .env
```

En `.env` van las claves. Las pruebas, el servidor MCP, el panel (sin generar ni revisar) y el juego no las necesitan.

| Variable | Para qué |
|---|---|
| `GEMINI_API_KEY` | Generador |
| `OPENROUTER_API_KEY` | Revisor |
| `GROQ_API_KEY` | Respaldo de generador y revisor |

El resto de las opciones (modelos, reintentos, pausas) está comentado en [`.env.example`](.env.example).

## Uso

Todo se ejecuta desde la raíz del proyecto.

```
pytest                                          # pruebas, con modelos falsos: no gasta cuota
python mcp_wikipedia/probar_cliente.py "Loma Negra Olavarría"   # MCP de punta a punta (usa internet)

python -m agente.lotes --cantidad 10            # genera y guarda (gasta cuota)
python -m agente.revisar --limite 10            # el revisor LLM sobre las pendientes (gasta cuota)
python scripts/revisar_trivias.py               # panel de revisión: http://127.0.0.1:8000
python -m juego                                 # juego con ranking local: http://127.0.0.1:8010
python -m evaluacion.evaluar                    # regenera reportes/ (necesita datos/trivias.db)
python -m clasificador.entrenar                 # clasificador (ver docs/preregistro.md antes)
```

- `agente.lotes` aprueba solo la pausa previa al guardado. La decisión de publicar se toma después, en el panel.
- `python -m agente.generar --n 5` corre un lote y lo deja pausado antes de guardar; se reanuda desde el panel
  («Lote pausado»).
- `python -m agente.comparacion` genera sobre los mismos artículos del baseline (hipótesis H2).

## Estructura

```
agente/          agente DeepAgents, tools, revisor y corridas por lotes
mcp_wikipedia/   servidor MCP (FastMCP) de Wikipedia en español, solo lectura
skills/          trivia-quality: reglas y validadores (validar, mezclar, duplicados)
almacen/         base SQLite y export
evaluacion/      evaluación de filtros e hipótesis
clasificador/    rasgos y entrenamiento del clasificador "¿publicable?"
web/             panel de revisión (lo sirve scripts/revisar_trivias.py)
juego/           juego de trivia con las preguntas publicadas
datos/           temas, export de trivias y copias de los artículos usados
reportes/        tablas generadas por evaluacion/evaluar.py
docs/            especificación, informe, preregistro y auditorías
tests/           pytest
```

## Qué se ejecutó y qué no

**Ejecutado:** generación y revisión con modelos reales (959 trivias en la base, 892 del agente), etiquetado humano de 523,
evaluación de filtros y de H1 y H2, 196 pruebas en una instalación limpia y el servidor MCP contra Wikipedia.

**No ejecutado:** el clasificador con datos reales (H3), la ronda de consistencia del etiquetado, la revisión con
`REVISION_MODO=rubrica` con un modelo real, y las pruebas de accesibilidad y de uso desde un celular.

## Baseline

`scripts/recolector.py`, `generar_lote.py`, `ejecutar_objetivo.py` y `streamlit_app.py` son la versión anterior, sin
agente. Se conservan como punto de comparación junto con `datos/resultados_trivia.json`. **No correrlos:** escriben sobre
ese archivo y cambiarían los datos contra los que se compara. Las carpetas `ollama/` y `experimentos/` son pruebas
descartadas.

## Fuente y licencia de los textos

Los artículos guardados en `datos/articulos/` son texto de [Wikipedia en español](https://es.wikipedia.org), publicado
por sus autores bajo licencia [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.es). Cada archivo conserva
el título, la dirección y el número de revisión (`revision_id`) usados. Las preguntas, evidencias y explicaciones de
`datos/` derivan de esos textos.
