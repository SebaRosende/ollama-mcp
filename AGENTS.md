# AGENTS.md

Proyecto: agente de trivias desde Wikipedia (TP del seminario). **Leé `docs/SPEC_tp_seminario.md` antes de cambiar nada.**

## Reglas
- Responder y comentar en español.
- LLM: solo Gemini o Groq por API key. **No usar Ollama.**
- Wikipedia: solo vía servidor MCP. **No usar `requests` ni la API REST** en el agente.
- Agente: DeepAgents (`create_deep_agent`) con subagentes y skills.
- Claves solo en `.env` (ignorado por git). Nunca imprimirlas, loguearlas ni commitearlas.
- No modificar ni borrar `scripts/`, `web/` ni `datos/resultados_trivia.json`: son el baseline. Código nuevo en carpetas nuevas.
- Verificar versiones y nombres de modelos en la documentación vigente; fijar versiones en `requirements.txt`.
- Antes de usar un servidor MCP o skill de terceros, revisar su código y que sea de solo lectura.

## Comandos
- Instalar: `pip install -r requirements.txt`
- Tests: `pytest`
- Todo se ejecuta desde la raíz del proyecto.

## Convenciones
- Los validadores son código puro (sin LLM) y tienen tests.
- Toda trivia generada se guarda, también las rechazadas, con motivo.
- No afirmar que algo funciona sin haberlo ejecutado; informar qué se corrió y qué no.
- Ante ambigüedad, preguntar.
- Las preguntas al usuario van siempre numeradas (1., 2., 3.…), para que pueda responder por número.
- Mantener `retomar.md` al día con lo que se habla y se decide, por si se corta el chat.
