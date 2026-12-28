# Informe del TP: agente de trivias deportivas

Seminario · Opción 4 (agente propio con DeepAgents), con MCP, skill y un clasificador propio. Estado al 2026-12-28.

## Resumen

- El agente genera trivias verificables desde Wikipedia y las guarda todas, también las rechazadas y su motivo.
- Con la posición de la correcta decidida por código, se distribuye de forma uniforme (**H1 se sostiene**).
- Sobre los mismos artículos, la aprobación humana fue **menor** que la del baseline (79 % contra 93 %), con un intervalo
  que incluye el cero: **H2 no es concluyente y el signo va en contra**.
- **H3 (clasificador) todavía no tiene resultados.**

## 1. Objetivo

El punto de partida eran scripts que llamaban a la API de Wikipedia y a un LLM, sin control de calidad medible (el
baseline). El objetivo fue convertirlos en un agente que genere preguntas comprobables, para una app dirigida a
deportistas y personas afines al deporte, con foco en Argentina, y evaluarlo con datos.

## 2. Arquitectura

```
datos/temas.csv ──► Agente (DeepAgents, create_deep_agent)
                      ├─ MCP propio: buscar_articulo, obtener_articulo   (solo lectura)
                      ├─ skill trivia-quality: reglas y validadores      (solo lectura)
                      ├─ registrar_trivia   (control por código y guardado; pausa con interrupt_on)
                      ├─ revisar_trivia     (LLM revisor de otro proveedor)
                      └─ informar_tema_agotado
                             │
                             ▼
                      SQLite ──► panel de revisión (Publicar / No publicar) ──► juego
                        └──────► evaluación y clasificador
```

- **Modelos:** genera Gemini (`gemini-3.5-flash-lite`), con Groq y OpenRouter de respaldo. Revisa un proveedor distinto
  del que genera.
- **MCP propio.** Expone solo dos tools, más resources y un prompt. El servidor consulta la API de Wikipedia; el agente
  solo habla con el MCP. Se descartó `wikipedia-mcp` 2.0.1 porque no devuelve `revision_id`, que hace falta para
  reproducir con la misma versión del artículo, y porque trae muchas más tools de las necesarias.
- **Skill.** `SKILL.md` describe el procedimiento y carga el detalle a demanda (`references/reglas.md`, y
  `references/uso_mcp.md` solo si están las tools MCP). Lo comprobable lo hace código: estructura, evidencia textual,
  duplicados, "mismo hecho" y mezcla de opciones.
- **Revisor.** Juzga lo que el código no puede: que la evidencia sustente la respuesta y que haya una sola correcta. Como
  alternativa a la tool, el mismo juicio puede hacerlo el middleware de reflexión de DeepAgents (§4).
- **Aprobación humana.** El agente pausa antes de guardar (`interrupt_on`), pero en el uso real esa pausa **se aprueba
  automáticamente** (en los lotes y en el botón de generar del panel). La decisión humana efectiva es posterior: el
  etiquetado Publicar / No publicar, y solo lo publicado llega al juego.

### Desvíos respecto de la especificación

| Planificado | Lo que hay | Comentario |
|---|---|---|
| Subagente `revisor` | Una tool (`revisar_trivia`) y un proceso aparte (`agente.revisar`) que llaman al LLM con salida estructurada | Cada trivia queda con su veredicto, proveedor y modelo |
| Aprobación humana al guardar | Pausa aprobada automáticamente y decisión en el panel | Para juntar volumen sin aprobar de a una |
| Revisor solo OpenRouter | También Groq y, para parte de las trivias, Claude Code | Cuotas gratuitas (ver §8) |
| 20 % de prueba final y random forest | Validación cruzada agrupada, regresión logística y árbol chico | Pocos negativos ([preregistro](preregistro.md), §8) |

## 3. Para qué sirve la base de datos

No es solo una bitácora. Mientras el agente opera, la base:

1. **Evita repetir.** Busca las preguntas más parecidas con texto completo (FTS5) y rechaza las duplicadas o las que
   preguntan el mismo hecho con otras palabras.
2. **Orienta el pedido.** Cada lote incluye lo ya preguntado de cada tema y los últimos rechazos con su motivo, para que
   el generador no repita el error. Usa los rechazos del código y del revisor; **no** las etiquetas humanas.
3. **Administra los temas.** Los artículos sin hechos nuevos quedan agotados y salen de la rotación.

Además es la fuente de verdad de las etiquetas, del panel, del juego, de la evaluación y del clasificador.

## 4. Observaciones recibidas y cómo se trataron

| Observación | Estado |
|---|---|
| Exponer un conjunto mínimo de tools MCP | **Cumplida** (2 tools) |
| La skill puede referenciar el uso del MCP en un archivo aparte | **Cumplida** (`references/uso_mcp.md`, condicional) |
| Usar el middleware de reflexión de DeepAgents como juez | **Cumplida** para corridas de una trivia. Ver abajo |
| Explicar para qué sirve la base | §3 |
| Clasificador como señal para el LLM; AutoML opcional; pocos ejemplos | **Parcial.** Código y preregistro listos; sin entrenar ni conectar como señal. No se usó AutoML |
| Explicar el *feature engineering* | §7 |

**Sobre el middleware.** `RubricMiddleware` corre con `REVISION_MODO=rubrica`, con una rúbrica de dos criterios y un
evaluador de otro proveedor. Guarda en la base el veredicto, el proveedor y el modelo que respondió, y si pide revisión, el
agente vuelve a intentar.

- El middleware juzga al terminar el agente, sobre la corrida entera. Por eso el veredicto se guarda solo en corridas de
  una trivia, y el juez recibe esa trivia y su tramo del artículo en lugar de la conversación.
- Se probó con modelos simulados y con **una trivia real** (2026-12-28, sobre una copia de la base): el juez la aprobó y
  quedó guardada. Antes hubo dos corridas fallidas: en una el generador no llamó a la herramienta de guardado, y en la otra
  el juez, que todavía veía toda la conversación, rechazó trivias por los errores de otros intentos.
- El modelo configurado en OpenRouter no respondió y contestó uno de respaldo (`nvidia/nemotron-3.5-super-vl`).
- Los datos de este informe se generaron con la tool del revisor, que sigue siendo el modo por defecto.

## 5. Datos y etiquetado

| | Agente | Baseline |
|---|---|---|
| Trivias en la base | 892 | 67 |
| Con etiqueta humana | 457 | 67 |
| «Publicar» | 410 (90 %) | 56 (84 %) |
| «No publicar» | 47 | 11 |

- El baseline tiene 70 registros; en la base quedan 67 porque se eliminaron desde el panel dos errores de proveedor y una
  pregunta.
- Las trivias salen de una lista curada de 398 temas, más 53 artículos reservados para la comparación.
- **Motivos de «No publicar» (agente y baseline):** poco interesante 29, redacción 14, fuera de alcance 7, otro 7,
  obvia 1. Nunca se usaron «la evidencia no sustenta», «ambigua» ni «desactualizada».
- Etiquetó **una sola persona**.

## 6. Resultados

### Filtros automáticos (agente)

| Filtro | Pasa |
|---|---|
| Estructura | 883/892 = 99 % |
| Evidencia textual (normalizada) | 819/892 = 92 % |
| No duplicada | 862/892 = 97 % |
| Hecho nuevo | 527/569 = 93 % |
| Revisor LLM | 737/748 = 99 % |

Rechazo automático total: 140/892 = 16 % [13–18]. Motivos: evidencia no textual 71, mismo hecho 26, duplicada 23,
revisor 11, estructura 9. Los intervalos y el detalle están en [`reportes/tabla_filtros.md`](../reportes/tabla_filtros.md).

### H1: la posición de la correcta es uniforme

| | 1.ª | 2.ª | 3.ª | 4.ª | χ² | p |
|---|---|---|---|---|---|---|
| Agente (763 mezcladas) | 184 | 194 | 206 | 179 | 2,2 | 0,52 |
| Baseline | 7 | 53 | 7 | 0 | 106,6 | 6·10⁻²³ |

**Se sostiene.** El resultado se debe a que la posición la decide el código, no el modelo.

### H2: aprobación humana igual o mayor que la del baseline

Sobre los 42 artículos con etiqueta en los dos brazos:

| Brazo | Publicables |
|---|---|
| Agente | 38/48 = 79 % [66–88] |
| Baseline | 39/42 = 93 % [81–98] |

Diferencia: **−13,7 puntos** [−28,2 a +0,3], con *bootstrap* por artículo. **No se puede afirmar H2, y el signo va en
contra.** Los «No publicar» del agente fueron por poco interesante (5) y redacción (5). Este resultado no dice lo mismo
que la tabla de §5, donde el agente queda por encima (90 % contra 84 %): aquella mezcla artículos y temas distintos.

Límites propios de esta comparación:

- Las 48 trivias del agente las revisó **Claude Code**, no el revisor del sistema.
- El método se fijó después de tener las etiquetas.
- Quien etiquetó podía ver el brazo, y lo hizo en fechas distintas (baseline 15 y 16/12; agente, sobre todo 23/12).
- El agente usa en este brazo solo lo generado con Gemini.

### Acuerdo entre el revisor y la persona

439 trivias evaluadas por ambos: **κ = −0,009**, es decir, sin acuerdo más allá del azar. El revisor aprueba casi todo
(rechaza el 1 %), y la persona rechaza sobre todo por interés y redacción, que el revisor no evalúa. Este número no mide
si el revisor detecta bien los errores de evidencia: de sus 11 rechazos, solo 2 tienen etiqueta humana.

### Consistencia del etiquetador

La misma persona volvió a decidir 40 trivias al azar (33 del agente y 7 del baseline) el 2026-12-28, sin ver su respuesta
anterior:

| 1.ª ronda \ 2.ª ronda | Publicar | No publicar |
|---|---|---|
| Publicar | 34 | 4 |
| No publicar | 1 | 1 |

Misma decisión: **35/40 = 88 %** [74–95]. **κ intra-anotador = 0,23**, bajo. Con tan pocos «No publicar» el κ es inestable
y conviene leerlo junto con la tabla. Los cinco desacuerdos involucran el motivo «poco interesante»: es el criterio menos
estable, y es también el principal motivo de rechazo. Esto pone un techo a lo que el clasificador puede aprender. De las 40
primeras etiquetas, 39 se habían puesto antes de que el panel volviera a marcar la opción correcta.

### Control de calidad posterior (2026-12-28)

La persona encontró preguntas mal hechas entre las publicadas y pidió que Claude Code leyera todas las activas. Leyó 710
(300 sin etiquetar y 410 «Publicar») y sacó **174**: 65 de la cola y 109 publicadas. El juego pasó de 410 a **301
preguntas**. Los motivos más frecuentes: redacción 58, repetida 37 y mal planteada 18; hubo además 5 datos falsos. Después se agregaron reglas de código (la respuesta no puede estar en la
pregunta ni la pregunta remitir al artículo; misma respuesta del mismo artículo cuenta como repetida) que rigen para las
trivias nuevas. De las 37 repetidas, el código habría detectado solo unas 8. La
lista completa y sus límites están en [`revision_claude.md`](revision_claude.md).

Esto dice algo del sistema: ni los validadores, ni el revisor IA, ni el etiquetado humano habían detenido esas preguntas.
El revisor juzga si la evidencia sustenta la respuesta, no si la pregunta está bien escrita, y la comparación de repetidas
no detectó el mismo dato preguntado de otra forma. Las cifras de arriba no incluyen este control (se calculan con las
etiquetas y los veredictos originales), salvo el recuento de estados de `reportes/`.

## 7. Clasificador «¿publicable?»

**Sin resultados publicados.** Se preregistró antes de entrenar ([`preregistro.md`](preregistro.md)). Con la ronda de
consistencia ya hecha, queda pendiente decidir cuándo entrenar. El código se ejecutó una vez el 2026-12-28, antes de esa
decisión; el método no se modificó. Con 47 negativos del agente, el resultado se va a leer con cautela.

**Variables** (`clasificador/features.py`, calculadas por código):

| Grupo | Rasgos |
|---|---|
| Largo | Pregunta, evidencia, explicación y artículo |
| Respuestas | Largo de la correcta frente a los distractores, tipo (número, fecha, nombre, otro), parecido entre distractores, cantidad y posición |
| Relación | Palabras compartidas entre pregunta y evidencia |
| Controles | Estructura y evidencia, duplicado, deporte; en una variante, veredicto del revisor |
| Texto | TF-IDF de la pregunta, ajustado dentro de cada partición |

Para evitar fugas se excluyen `estado` y `origen`. Aun así, algunos rasgos delatan el brazo (una regresión logística
adivinaba el origen con AUC 1,00), así que las conclusiones se sacan **solo con trivias del agente**.

**Modelos:** clase mayoritaria, veredicto del revisor, regresión logística y árbol chico (XGBoost solo si está
instalado). Partición `StratifiedGroupKFold` agrupada por artículo; F1 y PR-AUC de «No publicar» con *bootstrap*.

## 8. Límites y amenazas a la validez

- **Un solo etiquetador**, con un criterio poco estable en los rechazos (κ = 0,23, §6).
- **Cola filtrada desde el 2026-12-28:** las 65 sacadas sin etiquetar ya no se van a etiquetar, así que las etiquetas nuevas
  salen de una muestra que Claude Code ya filtró.
- **391 de las 524 etiquetas** se pusieron mientras el panel, por un error ya corregido, no marcaba la opción correcta.
- **Claude Code como revisor** (autorizado para no depender de cuotas gratuitas) de 366 de 748 trivias. Ese paso no lo
  reproduce el sistema. Queda registrado como `anthropic` en la base.
- **Procedencia del generador no confiable** en 825 de las 892 trivias del agente: se registraba el proveedor que
  reanudaba el lote. No se comparan modelos entre sí.
- **Trivias rechazadas y reactivadas:** tres rechazadas por el control de código volvieron a la cola desde el panel. Dos
  están publicadas y aparecen en el juego, una de ellas sin evidencia textual en el artículo.
- **Menos negativos de los previstos:** 58 «No publicar» en total, contra los 60 que pedía la especificación.
- **No medido:** muestra revisada a mano de evidencia que sustenta (n ≥ 30), y costo, latencia y errores 429 por trivia.

**Reproducibilidad:** en un clon, `python -m almacen.importar` arma la base desde el export y
`python -m evaluacion.evaluar` regenera los mismos reportes. No se reproduce la generación: los modelos no son deterministas.

El detalle está en la [auditoría del 2026-12-27](auditorias/2026-12-27-informe.md).

## 9. Qué usa de las opciones del TP

| Opción | Uso |
|---|---|
| 1. AutoML | No se usó (quedó como opcional) |
| 2. Skills y desarrollo guiado por especificación | Skills propias, especificación y preregistro de hipótesis |
| 3. Automatizar una fase con skill + MCP | La generación y el control de trivias |
| 4. Agente propio con DeepAgents | Es el eje del trabajo |

## 10. Escalabilidad y próximos pasos

**Hecho para escalar:** búsqueda de parecidas con FTS5 en lugar de comparar contra todas (2,3 ms por búsqueda con 390
trivias), consultas SQL e índices en la generación, y temas que se repiten hasta agotarse.

**Lo que no aguantaría 100 000 trivias** (medido el 2026-12-19 con 390):

| Componente | Problema | Salida |
|---|---|---|
| `checkpoints.db` | ~220 KB por trivia | Guardar directo y revisar después |
| Export `.jsonl` en git | Se reescribe entero; superaría el límite de GitHub | Versionar solo el conjunto fijo del TP |
| Panel | Carga toda la base y muestra hasta 500 | Paginar en la base |
| Temas | Lista armada a mano | Descubrirlos por categorías |
| Cuotas gratuitas de LLM | Meses o años de generación | API paga y varios procesos |
| Etiquetado humano | ~555 horas | Etiquetar una muestra y que el clasificador priorice |

**Próximos pasos:** entrenar el clasificador y conectarlo como señal, extender el middleware a lotes
y, para una app, pasar a Postgres.
