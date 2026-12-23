# Tabla de filtros

Generado por `evaluacion/evaluar.py` a partir de `datos/trivias.db`. Porcentajes con IC de Wilson al 95 %. No editar a mano.

## Brazo: agente

Registros: 892 (892 con trivia, 0 errores de generación sin trivia).

| Filtro | Pasa |
|---|---|
| Estructura (4 opciones, 1 correcta, campos) | 883/892 = 99% [98%–99%] |
| Evidencia literal (regla del baseline) | 807/892 = 90% [88%–92%] |
| Evidencia normalizada (espacios/comillas/guiones) | 819/892 = 92% [90%–93%] |
| No duplicada (similitud < 0,90) | 862/892 = 97% [95%–98%] |
| Hecho nuevo (no repite otra trivia) | 527/569 = 93% [90%–94%] |
| Revisor LLM | 737/748 = 99% [97%–99%] |
| Pasa todos los filtros de código | 763/892 = 86% [83%–88%] |

**Posición de la respuesta correcta** (solo las 763 mezcladas por código)

| 1.ª | 2.ª | 3.ª | 4.ª | χ² (gl=3) | p |
|---|---|---|---|---|---|
| 184 | 194 | 206 | 179 | 2.2 | 0.52 |

Sin mezclar (rechazadas por código, orden del modelo): 111 · 10 · 6 · 2.

**Estados:** a_revision: 736, aprobada: 21, rechazada: 135
**Mismo proveedor (gen == rev):** 0/748 = 0% [0%–1%]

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
