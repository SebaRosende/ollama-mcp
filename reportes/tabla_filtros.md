# Tabla de filtros

Generado por `evaluacion/evaluar.py` a partir de `datos/trivias.jsonl`. Porcentajes con IC de Wilson al 95 %. No editar a mano.

## Brazo: baseline

Registros: 70 (68 con trivia, 2 errores de generación sin trivia).

| Filtro | Pasa |
|---|---|
| Estructura (4 opciones, 1 correcta, campos) | 66/68 = 97% [90%–99%] |
| Evidencia literal (regla del baseline) | 68/68 = 100% [95%–100%] |
| Evidencia normalizada (espacios/comillas/guiones) | 68/68 = 100% [95%–100%] |
| No duplicada (similitud < 0,90) | 68/68 = 100% [95%–100%] |
| Revisor LLM | n/a (sin datos) |
| Pasa todos los filtros de código | 66/68 = 97% [90%–99%] |

**Posición de la respuesta correcta**

| 1.ª | 2.ª | 3.ª | 4.ª | χ² (gl=3) | p |
|---|---|---|---|---|---|
| 7 | 54 | 7 | 0 | 109.3 | 1.6e-23 |

**Estados:** a_revision: 18, aprobada: 50, rechazada: 2
