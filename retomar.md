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
- 2026-12-14: **sumar ML al TP con un clasificador propio.** Ya lo había pedido antes, pero no quedó en el SPEC (la sección 9 todavía dice "opción 4 sin modelo de ML propio"). Falta definir qué predice y con qué datos. Ver "Preguntas abiertas".

## Preguntas abiertas
- Clasificador: ¿qué predice, de dónde salen las etiquetas y contra qué se compara (¿AutoGluon?)?
- Proveedor del agente principal y del revisor (Gemini / Groq).
- Confirmar con el profesor el formato y la fecha de entrega.
