# Agente de trivias deportivas desde Wikipedia

TP de Seminario (opción 4: agente propio con DeepAgents, más MCP y skill). El agente lee Wikipedia en español por un
servidor MCP propio, genera preguntas de opción múltiple con evidencia textual, las controla por código y con un LLM
revisor, y deja la decisión de publicar a una persona.

**Empezar por el [informe](docs/informe.md)** (arquitectura, resultados y límites). Además:
[especificación](docs/SPEC_tp_seminario.md) y [tablas generadas](reportes/).

## Instalación

Probado en Windows 11 con Python 3.11.9.

```
python -m venv venv
venv\Scripts\activate          # Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env         # Linux: cp .env.example .env
python -m almacen.importar     # arma la base: 959 trivias, 524 etiquetas y 40 de consistencia
```

La base no se versiona: se arma desde `datos/trivias.jsonl`.

Las claves van en `.env`: `GEMINI_API_KEY` (generador), `OPENROUTER_API_KEY` (revisor) y `GROQ_API_KEY` (respaldo). Solo
hacen falta para generar y revisar. Las demás opciones están en [`.env.example`](.env.example).

## Uso

Desde la raíz del proyecto:

```
pytest                                   # pruebas con modelos falsos, sin gastar cuota
python scripts/revisar_trivias.py        # panel de revisión: http://127.0.0.1:8000
python -m juego                          # juego: http://127.0.0.1:8010
python -m evaluacion.evaluar             # regenera reportes/

python -m agente.lotes --cantidad 10     # genera y guarda (gasta cuota)
python -m agente.revisar --limite 10     # revisa las pendientes (gasta cuota)
python -m clasificador.entrenar          # leer docs/preregistro.md antes
python mcp_wikipedia/probar_cliente.py "Loma Negra Olavarría"   # prueba el MCP (usa internet)
```

Para revisar con el middleware de reflexión de DeepAgents: `REVISION_MODO=rubrica` en `.env` y
`python -m agente.lotes --cantidad 1 --tam 1` (de a una trivia).

## Estructura

```
agente/          agente DeepAgents, tools, revisor y lotes
mcp_wikipedia/   servidor MCP de Wikipedia, solo lectura
skills/          trivia-quality: reglas y validadores
almacen/         base SQLite, export e importación
evaluacion/      filtros e hipótesis
clasificador/    rasgos y entrenamiento
web/             panel de revisión
juego/           juego con las preguntas publicadas
datos/           temas, export y copias de los artículos
reportes/  docs/  tests/
```

## Qué se ejecutó y qué no

**Ejecutado:** generación y revisión con modelos reales, etiquetado humano, evaluación de filtros, H1 y H2, el MCP contra
Wikipedia, la carga de la base en un clon, el middleware con una trivia real y 216 pruebas.

**Sin terminar:** el clasificador (H3) no tiene resultados. No se probó en Linux ni se hicieron pruebas de accesibilidad o
desde un celular.

## Baseline

`scripts/` (salvo `revisar_trivias.py`) es la versión anterior sin agente, y se conserva para comparar junto con
`datos/resultados_trivia.json`. **No correrla:** escribe sobre ese archivo. `ollama/` y `experimentos/` son pruebas
descartadas.

## Licencia de los textos

Los artículos de `datos/articulos/` son de [Wikipedia en español](https://es.wikipedia.org), bajo
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.es), con título, dirección y revisión usados. Las
preguntas derivan de esos textos.
