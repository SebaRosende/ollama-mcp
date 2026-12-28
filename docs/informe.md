# Informe del TP: agente de trivias deportivas

Seminario · Opción 4 (agente propio con DeepAgents, más MCP, skill y clasificador). Pre-entrega, 2026-12-28.

## Resumen

El proyecto parte de scripts que pedían preguntas a un LLM sin control medible (el *baseline*) y los convierte en un agente
que genera trivias verificables desde Wikipedia, para una app deportiva con foco en Argentina.

| Hipótesis | Resultado |
|---|---|
| H1: la respuesta correcta queda en una posición uniforme | **Se sostiene** (p = 0,52) |
| H2: la persona aprueba al menos tanto como en el baseline | **No concluyente, con signo en contra** (79 % contra 93 %) |
| H3: un clasificador predice qué es publicable | **Sin resultados todavía** |

## 1. Arquitectura

```
temas.csv ──► Agente (DeepAgents) ── MCP propio: buscar_articulo, obtener_articulo
                     │            ── skill trivia-quality: reglas y validadores
                     ▼
        registrar_trivia (control por código) ──► revisor LLM de otro proveedor
                     │
                     ▼
        SQLite ──► panel (Publicar / No publicar) ──► juego
          └──────► evaluación y clasificador
```

- **Modelos:** genera Gemini (`gemini-3.5-flash-lite`); revisa OpenRouter, con Groq de respaldo.
- **MCP propio:** dos tools de solo lectura. Se descartó `wikipedia-mcp` porque no devuelve la versión del artículo
  (`revision_id`) y trae muchas tools de más.
- **Skill:** carga las reglas a demanda, y el uso del MCP solo si está conectado (`references/uso_mcp.md`). Lo que se puede
  comprobar lo hace código: estructura, evidencia textual, enunciado, repetidas y mezcla de opciones.
- **Revisor:** juzga si la evidencia sustenta la respuesta y si hay una sola correcta. Es una tool que el generador **no
  siempre llama**; las que quedan pendientes se revisan con `agente.revisar`.
- **Aprobación humana:** la pausa previa al guardado se aprueba sola. La decisión real es posterior, en el panel, y solo lo
  publicado llega al juego.

## 2. Observaciones del profesor

| Observación | Estado |
|---|---|
| Conjunto mínimo de tools MCP | Cumplida |
| La skill referencia el uso del MCP aparte | Cumplida |
| Middleware de reflexión de DeepAgents como juez | **Parcial:** solo corridas de una trivia |
| Para qué sirve la base de datos | §3 |
| Clasificador como señal para el LLM | **Parcial:** código y preregistro; sin entrenar ni conectar |
| *Feature engineering* | §5 |

**Middleware.** Con `REVISION_MODO=rubrica`, `RubricMiddleware` juzga con dos criterios y guarda veredicto, proveedor y
modelo. Evalúa la corrida entera al terminar, por eso hoy sirve de a una trivia. Se probó con modelos simulados y con una
trivia real, después de dos intentos fallidos. Los datos de este informe usan el modo por defecto (tool).

## 3. Para qué sirve la base de datos

No es solo una bitácora. Mientras el agente opera:

1. **Evita repetir**, buscando preguntas parecidas con texto completo (FTS5).
2. **Orienta el pedido:** cada lote incluye lo ya preguntado y los últimos rechazos con su motivo.
3. **Administra los temas:** saca de la rotación los artículos sin hechos nuevos.

Además guarda las etiquetas y alimenta el panel, el juego, la evaluación y el clasificador.

## 4. Resultados

### Datos

| | Agente | Baseline |
|---|---|---|
| Trivias | 892 | 67 |
| Con etiqueta humana (una sola persona) | 457 | 67 |
| «Publicar» | 410 (90 %) | 56 (84 %) |

Motivos de «No publicar»: poco interesante 29, redacción 14, fuera de alcance 7, otro 7, obvia 1.

### Filtros automáticos (agente)

| Estructura | Evidencia textual | No duplicada | Hecho nuevo | Revisor LLM |
|---|---|---|---|---|
| 99 % | 92 % | 97 % | 93 % | 99 % |

Rechazo automático: 140/892 = 16 % [13–18]. Detalle en [`reportes/`](../reportes/tabla_filtros.md).

### H1: posición de la correcta

| | 1.ª | 2.ª | 3.ª | 4.ª | p |
|---|---|---|---|---|---|
| Agente (763) | 184 | 194 | 206 | 179 | 0,52 |
| Baseline (67) | 7 | 53 | 7 | 0 | 6·10⁻²³ |

La posición la decide el código, no el modelo.

### H2: aprobación humana, sobre los mismos 42 artículos

Agente 38/48 = 79 % [66–88]; baseline 39/42 = 93 % [81–98]. Diferencia −13,7 puntos [−28,2 a +0,3]. Límites: las del
agente las revisó Claude Code, el método se fijó con las etiquetas ya puestas y quien etiquetó podía ver el brazo.

### Revisor contra persona, y persona contra sí misma

- **Revisor:** κ = −0,009 sobre 439 trivias. Aprueba casi todo; la persona rechaza por interés y redacción, que él no mira.
- **Consistencia:** al repetir 40 decisiones sin ver la anterior coincidió en 35 (88 %), pero κ = 0,23. Los cinco cambios
  son por «poco interesante». Esto pone un techo a lo que el clasificador puede aprender.

### Control de calidad posterior

La persona encontró preguntas mal hechas entre las publicadas. Claude Code leyó las 710 activas y sacó **174** (109 ya
publicadas): sobre todo redacción (58), repetidas (37) y mal planteadas (18), además de 5 datos falsos. El juego quedó con
**301 preguntas**.

Ni los validadores, ni el revisor, ni el etiquetado humano las habían frenado. Se agregaron dos reglas de código para las
nuevas, que de las repetidas solo habrían detectado unas 8 de 37. Dos de los errores falsos venían del propio artículo, y
contra eso el sistema no tiene defensa. Las cifras anteriores no incluyen este control. Lista en
[`revision_claude.md`](revision_claude.md).

## 5. Clasificador «¿publicable?»

**Sin resultados.** Está [preregistrado](preregistro.md) y falta decidir cuándo entrenar; el código se corrió una vez, sin
cambios posteriores al método.

- **Rasgos** (por código): largos de pregunta, evidencia, explicación y artículo; forma de la respuesta frente a los
  distractores; palabras compartidas entre pregunta y evidencia; resultados de los controles; TF-IDF de la pregunta.
- **Fugas:** se excluyen `estado` y `origen`. Aun así los rasgos delatan el brazo (AUC 1,00), por lo que las conclusiones se
  sacan solo con trivias del agente.
- **Modelos:** clase mayoritaria, revisor, regresión logística y árbol chico, con validación cruzada agrupada por artículo.
  Con 47 negativos, el resultado será exploratorio. No se usó AutoML.

## 6. Límites

- Un solo etiquetador, poco estable en los rechazos; 58 «No publicar», menos que los 60 previstos.
- 391 de las 524 etiquetas se pusieron mientras el panel, por un error ya corregido, no marcaba la opción correcta.
- Claude Code revisó 366 de 748 trivias (registradas como `anthropic`) e hizo el control de calidad. El sistema no
  reproduce esos pasos.
- Tras ese control, las etiquetas nuevas salen de una muestra ya filtrada.
- El proveedor generador quedó mal registrado en 825 trivias: no se comparan modelos.
- Dos trivias publicadas habían sido rechazadas por código y se reactivaron a mano; una no tiene evidencia textual.
- No se midieron costo, latencia ni una muestra manual de evidencia.

**Reproducir:** `python -m almacen.importar` y `python -m evaluacion.evaluar` regeneran los reportes. La generación no es
determinista. Más detalle en la [auditoría](auditorias/2026-12-27-informe.md).

## 7. Próximos pasos

- Entrenar el clasificador y conectarlo como señal.
- Llevar el middleware a los lotes, para que la revisión no dependa del generador.
- Para una app: Postgres, paginado y API de LLM paga. El diseño actual no aguanta 100 000 trivias (puntos de control,
  export en git y etiquetado humano).
