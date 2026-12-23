# H2: aprobación humana sobre los mismos artículos

Generado por `evaluacion/evaluar.py` a partir de `datos/trivias.db`. No editar a mano.

Artículos con etiqueta en los dos brazos: **42 de 53**.

| Brazo | Publicables |
|---|---|
| agente | 38/48 = 79% [66%–88%] |
| baseline | 39/42 = 93% [81%–98%] |

**Diferencia (agente - baseline): -13.7 puntos** [IC 95 %: -28.2 a +0.3; bootstrap por artículo]. Lectura: no concluyente: el intervalo incluye el cero. No se puede afirmar H2, y el signo de la diferencia va en contra.

| Motivo de «No publicar» | agente | baseline |
|---|---|---|
| poco_interesante | 5 | 1 |
| redaccion | 5 | 2 |

- Solo cuenta lo que escribió Gemini en el agente; quedan afuera las trivias de los modelos de respaldo.
- El método se fijó después de tener las etiquetas: el SPEC define la hipótesis, no la prueba ni un margen.
- Una sola persona etiquetó, pudiendo ver el brazo y en fechas distintas (baseline, 15 y 16/12; agente, sobre todo 23/12).
- Los dos brazos llegan filtrados: el agente por los validadores y el revisor, el baseline por su propio control de evidencia.
