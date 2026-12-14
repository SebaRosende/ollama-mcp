# Trivias desde Wikipedia

Genera preguntas de trivia (4 opciones + evidencia textual) a partir de artículos de Wikipedia en español, con Gemini y fallback a Groq, y un panel para revisarlas.

## Estructura
```
scripts/       recolector.py, generar_lote.py, ejecutar_objetivo.py, revisar_trivias.py, streamlit_app.py
web/           panel de revisión (HTML/JS/CSS)
datos/         resultados_trivia.json (trivias) y wikipedia/ (artículos, se regenera)
experimentos/  pruebas sueltas (Gemini, Ollama)
ollama/        Modelfile (qwen3:1.7b)
docs/          SPEC_tp_seminario.md (spec del TP), spec_generacion_trivias.md (desactualizada)
mcp_wikipedia/ servidor MCP (FastMCP) de Wikipedia en español: tools, resources y prompt
skills/        trivia-quality: reglas + validadores (validar, mezclar, duplicados)
evaluacion/    migrar_baseline.py, evaluar.py
tests/         pytest
reportes/      tablas generadas por evaluar.py
```

## Uso (siempre desde la raíz)
```
python -m venv venv && venv\Scripts\activate   # Windows (el .venv viejo es de Linux)
pip install -r requirements.txt
cp .env.example .env            # completar las claves
python scripts/recolector.py    # descarga artículos a datos/wikipedia
python scripts/generar_lote.py  # genera trivias
python scripts/revisar_trivias.py   # panel web en http://127.0.0.1:8000
streamlit run scripts/streamlit_app.py   # panel alternativo
python scripts/ejecutar_objetivo.py      # recolecta + genera hasta TRIVIA_OBJETIVO (200)
```

## Evaluación (fase 1)
```
python evaluacion/migrar_baseline.py   # resultados_trivia.json -> datos/trivias.db + export trivias.jsonl (sin tocar el original)
python evaluacion/evaluar.py           # regenera reportes/tabla_filtros.md
pytest
```

## Servidor MCP de Wikipedia (fase 2)
```
python mcp_wikipedia/probar_cliente.py "Loma Negra Olavarría"
```
Conecta por stdio con `langchain-mcp-adapters`, busca y obtiene un artículo. Cada artículo obtenido queda en `datos/articulos/<titulo>__rev<revision_id>.json`.
