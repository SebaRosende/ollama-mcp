# Trivias desde Wikipedia

Genera preguntas de trivia (4 opciones + evidencia textual) a partir de artículos de Wikipedia en español, con Gemini y fallback a Groq, y un panel para revisarlas.

## Estructura
```
scripts/       recolector.py, generar_lote.py, ejecutar_objetivo.py, revisar_trivias.py, streamlit_app.py
web/           panel de revisión (HTML/JS/CSS)
datos/         resultados_trivia.json (trivias) y wikipedia/ (artículos, se regenera)
experimentos/  pruebas sueltas (Gemini, Ollama)
ollama/        Modelfile (qwen3:1.7b)
docs/          spec_generacion_trivias.md (desactualizada)
```

## Uso (siempre desde la raíz)
```
pip install -r requirements.txt
cp .env.example .env            # completar las claves
python scripts/recolector.py    # descarga artículos a datos/wikipedia
python scripts/generar_lote.py  # genera trivias
python scripts/revisar_trivias.py   # panel web en http://127.0.0.1:8000
streamlit run scripts/streamlit_app.py   # panel alternativo
python scripts/ejecutar_objetivo.py      # recolecta + genera hasta TRIVIA_OBJETIVO (200)
```
