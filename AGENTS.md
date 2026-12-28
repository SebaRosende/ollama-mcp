# AGENTS.md

Proyecto: agente de trivias desde Wikipedia (TP del seminario). **Leé `docs/SPEC_tp_seminario.md` antes de cambiar nada.**

## Reglas
- Responder y comentar en español.
- LLM: Gemini (generador), OpenRouter (revisor, con fallback de modelos) y Groq (respaldo), por API key. **No usar OpenAI directo, Ollama ni Bedrock.**
- Excepción autorizada por el usuario (2026-12-22): Claude Code puede hacer de revisor de las trivias de la comparación H2 y de las `pendiente` de lotes anteriores (ampliada el mismo día), con los mismos criterios y el artículo a la vista. Se guarda como `proveedor_rev = anthropic` con su modelo real, nunca como OpenRouter o Groq. No etiqueta por el usuario.
- Ampliación autorizada por el usuario (2026-12-28): Claude Code puede hacer control de calidad de todas las trivias y sacar las mal hechas. Se guarda en `revision_calidad` (proveedor y modelo), sin pisar el veredicto del revisor ni las etiquetas, y se puede deshacer desde el panel.
- Wikipedia: solo vía servidor MCP. **No usar `requests` ni la API REST** en el agente.
- Agente: DeepAgents (`create_deep_agent`) con subagentes y skills.
- Claves solo en `.env` (ignorado por git). Nunca imprimirlas, loguearlas ni commitearlas.
- No modificar ni borrar `scripts/` ni `datos/resultados_trivia.json`: son el baseline. Código nuevo en carpetas nuevas.
- Excepción autorizada por el usuario (2026-12-14): se pueden modificar `web/` y `scripts/revisar_trivias.py` para la UI de revisión (Publicar / No publicar + motivo). `datos/resultados_trivia.json` sigue intocable.
- Verificar versiones y nombres de modelos en la documentación vigente; fijar versiones en `requirements.txt`.
- Antes de usar un servidor MCP o skill de terceros, revisar su código y que sea de solo lectura.

## Comandos
- Instalar: `pip install -r requirements.txt`
- Armar la base en un clon: `python -m almacen.importar`
- Panel de revisión: `python scripts/revisar_trivias.py` (puerto 8000)
- Juego: `python -m juego` (puerto 8010; juego con ranking local, base `datos/juego.db`)
- Tests: `pytest`
- Todo se ejecuta desde la raíz del proyecto.

## Convenciones
- Los validadores son código puro (sin LLM) y tienen tests.
- Toda trivia generada se guarda, también las rechazadas, con motivo.
- No afirmar que algo funciona sin haberlo ejecutado; informar qué se corrió y qué no.
- Ante ambigüedad, preguntar.
- Las preguntas al usuario van siempre numeradas (1., 2., 3.…), para que pueda responder por número.
- Git: **commitear todos los cambios del paso al terminarlo**, sin dejar trabajo pendiente, para que no se pierda; no incluir claves ni secretos. Hacer **commit** sin preguntar. El **push** solo cuando el usuario lo autoriza.
- Mantener `retomar.md` al día con lo que se habla y se decide, por si se corta el chat.
