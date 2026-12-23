# Tabla de filtros

Generado por `evaluacion/evaluar.py` a partir de `datos/trivias.db`. Porcentajes con IC de Wilson al 95 %. No editar a mano.

## Brazo: agente

Registros: 825 (825 con trivia, 0 errores de generación sin trivia).

| Filtro | Pasa |
|---|---|
| Estructura (4 opciones, 1 correcta, campos) | 818/825 = 99% [98%–100%] |
| Evidencia literal (regla del baseline) | 745/825 = 90% [88%–92%] |
| Evidencia normalizada (espacios/comillas/guiones) | 757/825 = 92% [90%–93%] |
| No duplicada (similitud < 0,90) | 799/825 = 97% [95%–98%] |
| Hecho nuevo (no repite otra trivia) | 472/502 = 94% [92%–96%] |
| Revisor LLM | 378/382 = 99% [97%–100%] |
| Pasa todos los filtros de código | 712/825 = 86% [84%–88%] |

**Posición de la respuesta correcta** (solo las 712 mezcladas por código)

| 1.ª | 2.ª | 3.ª | 4.ª | χ² (gl=3) | p |
|---|---|---|---|---|---|
| 174 | 180 | 191 | 167 | 1.7 | 0.63 |

Sin mezclar (rechazadas por código, orden del modelo): 97 · 8 · 6 · 2.

**Estados:** a_revision: 377, aprobada: 21, pendiente: 315, rechazada: 112
**Mismo proveedor (gen == rev):** 0/382 = 0% [0%–1%]

## Brazo: baseline

Registros: 67 (67 con trivia, 0 errores de generación sin trivia).

| Filtro | Pasa |
|---|---|
| Estructura (4 opciones, 1 correcta, campos) | 65/67 = 97% [90%–99%] |
| Evidencia literal (regla del baseline) | 67/67 = 100% [95%–100%] |
| Evidencia normalizada (espacios/comillas/guiones) | 67/67 = 100% [95%–100%] |
| No duplicada (similitud < 0,90) | 67/67 = 100% [95%–100%] |
| Hecho nuevo (no repite otra trivia) | n/a (sin datos) |
| Revisor LLM | n/a (sin datos) |
| Pasa todos los filtros de código | 65/67 = 97% [90%–99%] |

**Posición de la respuesta correcta** (orden original del modelo: este brazo no mezcla)

| 1.ª | 2.ª | 3.ª | 4.ª | χ² (gl=3) | p |
|---|---|---|---|---|---|
| 7 | 53 | 7 | 0 | 106.6 | 6.1e-23 |

**Estados:** a_revision: 1, aprobada: 56, rechazada: 10
**Mismo proveedor (gen == rev):** n/a
