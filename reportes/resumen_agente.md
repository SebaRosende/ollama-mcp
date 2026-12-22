# Resumen de evaluación del agente

Generado por `evaluacion/evaluar.py` a partir de `datos/trivias.db`. No editar a mano.

## Comparación por brazo

| Brazo | Registros | Rechazadas | Publicables (humano) | Mismo proveedor | χ² posición (p) |
|---|---|---|---|---|---|
| agente | 825 | 112/825 = 14% [11%–16%] | 365/399 = 91% [88%–94%] | 0/382 = 0% [0%–1%] | 29.1 (p=2.1e-06) |
| baseline | 67 | 10/67 = 15% [8%–25%] | 56/67 = 84% [73%–91%] | n/a | 106.6 (p=6.1e-23) |

## Detalle: agente

### Motivos de rechazo automático (código y revisor IA)

| Motivo | Cantidad |
|---|---|
| codigo:evidencia_no_textual | 66 |
| codigo:duplicada | 20 |
| codigo:mismo_hecho | 19 |
| codigo:estructura | 5 |
| revisor_ia | 2 |

### Motivos humanos de 'No publicar'

| Motivo | Cantidad |
|---|---|
| poco_interesante | 21 |
| otro | 6 |
| redaccion | 6 |
| obvia | 1 |

### Acuerdo revisor LLM vs. humano

Evaluadas por ambos: **380** · **κ de Cohen = -0.010**

| Revisor \ Humano | Publicar | No publicar |
|---|---|---|
| Aprueba (`a_revision`) | 347 | 31 |
| Rechaza | 2 | 0 |

## Detalle: baseline

### Motivos de rechazo automático (código y revisor IA)

| Motivo | Cantidad |
|---|---|
| otro | 10 |

### Motivos humanos de 'No publicar'

| Motivo | Cantidad |
|---|---|
| fuera_de_alcance | 6 |
| poco_interesante | 3 |
| redaccion | 2 |

### Acuerdo revisor LLM vs. humano
- Sin pares evaluados por ambos.
