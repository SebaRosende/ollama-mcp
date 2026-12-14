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

## Preguntas abiertas
- Motivos de "no": ¿categorías fijas o texto libre?
- ¿Cómo revisa el usuario? ¿Aprovechamos el paso de aprobación humana (`interrupt_on`, Fase 4) o hacemos un script aparte? El SPEC deja fuera las UI nuevas.
- ¿Cuántas trivias puede etiquetar el usuario? Eso define si el modelo da resultados creíbles.
- ¿Comparamos contra AutoGluon?
- Alcance deportivo: qué deportes, países y artículos.
- Proveedor del agente principal y del revisor (Gemini / Groq).
- Confirmar con el profesor el formato y la fecha de entrega.
