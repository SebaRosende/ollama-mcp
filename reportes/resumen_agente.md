# Resumen de evaluación del agente

Generado por `evaluacion/evaluar.py` a partir de `datos/trivias.db`. No editar a mano.

## Comparación por brazo

| Brazo | Registros | Rechazo automático | Publicables (humano) | Mismo proveedor | χ² posición (p) |
|---|---|---|---|---|---|
| agente | 825 | 117/825 = 14% [12%–17%] | 365/399 = 91% [88%–94%] | 0/382 = 0% [0%–1%] | 1.7 (p=0.63) |
| baseline | 67 | 2/67 = 3% [1%–10%] | 56/67 = 84% [73%–91%] | n/a | 106.6 (p=6.1e-23) |

- **Rechazo automático:** falló un validador de código o el revisor IA, según el veredicto guardado. No incluye decisiones humanas.
- **Mismo proveedor:** poco confiable en trivias anteriores al 2026-12-22 (se guardaba el proveedor que reanudó el lote, no el que generó).

## Detalle: agente

### Motivos de rechazo automático (código y revisor IA)

| Motivo | Cantidad |
|---|---|
| codigo:evidencia_no_textual | 67 |
| codigo:duplicada | 20 |
| codigo:mismo_hecho | 19 |
| codigo:estructura | 7 |
| revisor_ia | 4 |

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

- Sin datos: la ronda de consistencia todavía no se hizo.
