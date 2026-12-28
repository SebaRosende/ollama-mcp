---
name: trivia-quality
description: Reglas y validadores para generar y controlar trivias de opción múltiple a partir de artículos de Wikipedia en español. Usar al generar una trivia, antes de guardarla, o al revisar si una trivia cumple las reglas (4 opciones, 1 correcta, evidencia textual del artículo, sin duplicados ni hechos repetidos).
---

# trivia-quality

## Cuándo usarla
- Al generar una trivia desde un artículo.
- Antes de guardar cualquier trivia (aprobada o rechazada).
- Al revisar o medir trivias ya guardadas.

## Procedimiento
1. Si disponés de las tools MCP `buscar_articulo` y `obtener_articulo`, leé `references/uso_mcp.md` para obtener los artículos y pasar el `archivo` devuelto a `registrar_trivia`.
2. Generar una o varias trivias según la cantidad de hechos distintos, confiables y verificables que aporte el artículo. Seguir `references/reglas.md` (cargarlo antes de la primera generación).
3. Validar por código, nunca "a ojo":
   - `scripts/validar.py` → `validar_trivia(trivia, texto_articulo)`: estructura, evidencia y enunciado (la respuesta no está en la pregunta y la pregunta no remite al artículo).
   - `scripts/duplicados.py` → `buscar_duplicado(pregunta, preguntas_guardadas)`.
   - `scripts/duplicados.py` → `buscar_mismo_hecho(trivia, candidatas)`: misma respuesta correcta y mismo artículo, misma evidencia o pregunta equivalente, aunque cambie la redacción. Las candidatas las trae la base (búsqueda FTS5), no hace falta compararla contra todas.
4. Si algún filtro falla, la trivia se guarda como **rechazada** con el motivo (no se descarta en silencio).
5. Si pasa, mezclar con `scripts/mezclar.py` → `mezclar_trivia(trivia)`. La posición de la correcta la decide el código, no el modelo; guardar la `semilla` y el `correcta_idx`.
6. Recién después pasa al revisor y a la aprobación humana.

## Qué no cubre el código
Que la evidencia **respalde de verdad** la opción marcada y que ningún distractor sea también correcto. Eso lo juzga el subagente `revisor`.
