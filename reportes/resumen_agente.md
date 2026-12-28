# Resumen de evaluación del agente

Generado por `evaluacion/evaluar.py` a partir de `datos/trivias.db`. No editar a mano.

## Comparación por brazo

| Brazo | Registros | Rechazo automático | Publicables (humano) | Mismo proveedor | χ² posición (p) |
|---|---|---|---|---|---|
| agente | 892 | 140/892 = 16% [13%–18%] | 410/457 = 90% [87%–92%] | 0/748 = 0% [0%–1%] | 2.2 (p=0.52) |
| baseline | 67 | 2/67 = 3% [1%–10%] | 56/67 = 84% [73%–91%] | n/a | 106.6 (p=6.1e-23) |

- **Rechazo automático:** falló un validador de código o el revisor IA, según el veredicto guardado. No incluye decisiones humanas.
- **Mismo proveedor:** poco confiable en trivias anteriores al 2026-12-22 (se guardaba el proveedor que reanudó el lote, no el que generó).

## Detalle: agente

### Motivos de rechazo automático (código y revisor IA)

| Motivo | Cantidad |
|---|---|
| codigo:evidencia_no_textual | 71 |
| codigo:mismo_hecho | 26 |
| codigo:duplicada | 23 |
| revisor_ia | 11 |
| codigo:estructura | 9 |

### Motivos humanos de 'No publicar'

| Motivo | Cantidad |
|---|---|
| poco_interesante | 26 |
| redaccion | 12 |
| otro | 7 |
| fuera_de_alcance | 1 |
| obvia | 1 |

### Acuerdo revisor LLM vs. humano

Evaluadas por ambos: **439** · **κ de Cohen = -0.009**

| Revisor \ Humano | Publicar | No publicar |
|---|---|---|
| Aprueba (`a_revision`) | 392 | 45 |
| Rechaza | 2 | 0 |

Por revisor (`anthropic` es Claude Code, a pedido del usuario):

| Revisor | n | Aprueba y publica | Aprueba y no publica | Rechaza y publica | Rechaza y no publica |
|---|---|---|---|---|---|
| anthropic | 59 | 47 | 12 | 0 | 0 |
| groq | 235 | 216 | 19 | 0 | 0 |
| openrouter | 145 | 129 | 14 | 2 | 0 |

## Detalle: baseline

### Motivos de rechazo automático (código y revisor IA)

| Motivo | Cantidad |
|---|---|
| codigo:estructura | 2 |

### Motivos humanos de 'No publicar'

| Motivo | Cantidad |
|---|---|
| fuera_de_alcance | 6 |
| poco_interesante | 3 |
| redaccion | 2 |

### Acuerdo revisor LLM vs. humano
- Sin pares evaluados por ambos.

## Consistencia del etiquetador (dos rondas)

Misma decisión: **35/40 = 88% [74%–95%]** · **κ intra-anotador = 0.231**

| 1.ª ronda \ 2.ª ronda | Publicar | No publicar |
|---|---|---|
| Publicar | 34 | 4 |
| No publicar | 1 | 1 |

Con pocos «No publicar» en la muestra, κ es inestable: leerlo junto con la matriz.
