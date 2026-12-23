# SPEC: juego de trivia deportiva (front nuevo)

> Estado: **propuesta, sin código**. Fecha: 2026-12-22. Espera la aprobación del usuario (§12).
> Es un front aparte: el panel de revisión (`web/`) no cambia. El SPEC del TP deja las «UI nuevas» fuera de alcance (§8); al
> aprobar este documento hay que actualizar esa línea.

## 1. Objetivo
Jugar con las trivias que el usuario marcó «Publicar», como si fuera la app final: elegir un deporte, responder, ver por qué
era esa la respuesta y poder comprobarlo en la fuente.

- **Para quién:** deportistas y personas afines al deporte, no hinchas. Celular primero.
- **Qué lo distingue de otra trivia:** cada respuesta se puede verificar. La fuente es parte del juego, no una nota al pie.

## 2. Contenido disponible (medido en la base el 2026-12-22)

| Dato | Valor | Qué implica |
|---|---|---|
| Publicables del agente | 365 | Alcanza para unas 36 partidas de 10 sin repetir |
| Publicables del baseline | 56, sin versión del artículo | Quedan fuera de la primera versión |
| Deportes distintos | 81; solo 8 con 12 o más | No sirve una lista de 81: se agrupan (§3) |
| Dificultad | 333 de 365 son «media» | No se muestra ni se filtra |
| Largo de la pregunta | mediana 113, máximo 187 caracteres | Entra en un celular sin desplazarse |
| Largo de una opción | mediana 13, máximo 97 caracteres | Opciones en una columna, con alto variable |
| Largo de la evidencia | mediana 146, máximo 526 caracteres | Se muestra después de responder; si es larga, se pliega |

## 3. Reglas del juego
- **Partida:** 10 preguntas, sin reloj. Se responde una vez y se pasa a la siguiente cuando el jugador quiere.
- **Puntaje:** aciertos sobre 10. Sin puntos por velocidad, porque premiaría leer mal.
- **Elegir qué jugar:** «Todos los deportes» o un grupo. Un grupo se ofrece si tiene 20 preguntas o más.
- **Grupos propuestos:** fútbol y variantes, básquet, rugby, raquetas, hockey, vóley, motor, combate, agua, y resto. Los totales se
  calculan al exportar; los que no lleguen a 20 se juegan dentro de «Todos los deportes».
- **Sin repetir:** no vuelve a salir una pregunta ya jugada hasta agotar el grupo. Se recuerda en el navegador.
- **Una partida no trae dos preguntas del mismo artículo**, salvo que el grupo no alcance.

## 4. Pantallas

**Inicio.** Grupos de deportes, cada uno con su superficie, y un botón para jugar con todos.

**Pregunta** (390 px):
```
+--------------------------------+
| Básquet               4 de 10  |  deporte y avance
|~~~~~~~~~~ superficie ~~~~~~~~~~|  líneas reales de esa cancha
|                                |
|  ¿A qué altura sobre la pista  |
|  se encuentra el aro?          |
|                                |
| [ 2,90 metros                ] |
| [ 3,05 metros                ] |
| [ 3,15 metros                ] |
| [ 3,30 metros                ] |
|                                |
|  Reglamento                    |  tipo de tema
+--------------------------------+
```

**Respuesta**, en la misma pantalla y sin cambiar de lugar las opciones:
```
| [ 2,90 metros     tu respuesta ] |
| [ 3,05 metros         correcta ] |
|                                  |
|  El aro está a 3,05 metros del   |  explicación
|  suelo.                          |
|                                  |
|  Lo dice Wikipedia:              |
|  «...cita textual...»            |  evidencia
|  Baloncesto (artículo)           |  tema
|  Ver la fuente                   |  enlace a esa versión
|                                  |
|  Avisar de un error  [Siguiente] |
```

**Final.** Aciertos, repaso de las 10 con la respuesta y su fuente, «Jugar otra vez» y «Cambiar de deporte».

### Qué se muestra y cuándo

| Dato | Antes de responder | Después |
|---|---|---|
| Deporte | Sí | Sí |
| Tipo de tema (deportista, club, torneo, selección, reglamento) | Sí | Sí |
| Tema (título del artículo) | **No: puede regalar la respuesta** | Sí |
| Explicación y cita textual | No | Sí |
| Enlace a la fuente | No, por lo mismo | Sí |

El enlace apunta a la versión exacta que leyó el agente:
`https://es.wikipedia.org/w/index.php?oldid=<revision_id>`. Así la cita coincide aunque el artículo cambie.

## 5. Qué agrego a lo pedido
1. **Cita textual** junto al enlace: es lo que diferencia al proyecto y ya está guardada.
2. **Avisar de un error:** el jugador elige un motivo. En la primera versión se guarda en el navegador y se puede copiar.
3. **Repaso final** con las que falló primero.
4. **Teclado:** 1 a 4 para responder, Enter para seguir.
5. **Atribución** a Wikipedia (CC BY-SA) visible y completa en una página «Sobre las preguntas», que además aclara que las genera
   una IA y las aprueba una persona.

**Afuera por ahora:** usuarios, ranking, reloj, sonido, compartir, modo de dos jugadores y publicación en internet.

## 6. Diseño

**Idea: la cancha cambia con el deporte.** Cada pregunta se juega sobre la superficie de ese deporte vista desde arriba, con sus
líneas reglamentarias: césped, polvo de ladrillo, parquet, agua, tatami, asfalto. Quien practica un deporte reconoce su
cancha antes de leer el nombre. Es el único gesto fuerte; todo lo demás queda quieto.

**Color**

| Nombre | Hex | Uso |
|---|---|---|
| Línea | `#FFFFFF` | Líneas de la cancha y fondo de la zona de lectura |
| Tinta | `#14213A` | Texto |
| Césped | `#2F7D4A` | Fútbol, rugby, polo |
| Agua | `#1B6FA8` | Pileta, vela y hockey sobre césped sintético azul |
| Polvo de ladrillo | `#B4502D` | Tenis |
| Parquet | `#C88A48` | Básquet, vóley, handball, futsal |

Tatami (`#C9B458`) y asfalto (`#4B5663`) completan combate y motor. El verde y el rojo de acierto y error se usan **solo** en la
respuesta, siempre con texto e ícono: sobre césped o ladrillo, el color solo no alcanza.

**Tipografía:** una sola familia, **Archivo**, de Omnibus-Type, fundición de Buenos Aires. Su eje de ancho da los dos tonos:
condensada y pesada para el avance y el resultado, normal para leer. Se aloja en el proyecto. Licencia y ejes se verifican al
construir.

**Composición:** alineada a la izquierda. La superficie ocupa la franja superior y asoma en los bordes; la pregunta y las opciones
van siempre sobre blanco, para que la lectura no dependa del deporte. En pantallas anchas, la cancha pasa a un costado.

**Movimiento:** uno solo. Al cambiar de deporte, las líneas se trazan como si se marcara la cancha (menos de medio segundo). Con
«reducir movimiento», aparecen directamente.

**Textos:** español neutro, sin voseo, como las preguntas. Botones con lo que hacen: «Jugar», «Siguiente», «Ver la fuente».

### Revisión de la propuesta
- **Descartado, tablero electrónico negro con números verdes:** es lo primero que sale para «trivia deportiva» y habla de mirar
  un partido, no de jugarlo.
- **Descartado, una tarjeta por opción con sombra y un color por categoría:** serviría igual para cualquier trivia.
- **Corregido:** la cancha era el fondo completo. Con preguntas de hasta 187 caracteres, las líneas estorbaban la lectura.
- **Riesgo:** dibujar bien cada cancha lleva trabajo. Se empieza con 7 superficies; el resto usa una pista neutra.

## 7. Datos y arquitectura
- Carpeta nueva **`juego/`**: HTML, CSS y JavaScript sin framework ni paso de compilación, como el panel actual.
- **`juego/datos/preguntas.json`**, generado por un comando nuevo desde `datos/trivias.db`. El juego no toca la base, no llama a
  ningún LLM y no gasta cuota.
- **Entra solo:** `origen = agente`, última etiqueta principal «Publicar», una sola opción correcta, evidencia y `revision_id`.
- **No se exporta:** etiquetas, motivos, veredictos, modelos ni lotes.

```
{ id, deporte, grupo, superficie, tipo_tema, pregunta,
  opciones: [4 textos], correcta: 0-3, explicacion, evidencia,
  fuente: { titulo, url_version, revision_id } }
```

- **Límite conocido:** la respuesta viaja al navegador y se podría espiar. No importa sin ranking; con ranking haría falta un
  servidor que corrija.
- **Para la app futura:** el mismo formato puede salir de una API sin cambiar las pantallas.

## 8. Estados
- **Cargando:** la estructura de la pantalla, sin saltos al llegar los datos.
- **Sin preguntas nuevas:** «Ya respondiste todas las de rugby» y dos salidas: volver a empezar o elegir otro deporte.
- **No se pudieron cargar las preguntas:** qué pasó y «Reintentar».
- **Partida a medias:** al volver, se ofrece seguirla.

## 9. Accesibilidad y calidad
WCAG 2.2 AA: contraste medido en cada superficie, foco visible, zonas de toque de 44 px, zoom al 200 %, resultado anunciado al
lector de pantalla y orden de foco que lleva a la explicación. Todo el texto se escapa antes de mostrarse.

## 10. Fases

| Fase | Qué | Hecho cuando |
|---|---|---|
| 1. Datos | Exportador, grupos y superficies | Las pruebas confirman que no entra nada sin «Publicar» ni campos internos |
| 2. Partida | Pregunta, respuesta, fuente y final, con estilo mínimo | Se juega una partida completa con teclado y en 390 px |
| 3. Diseño | Superficies, tipografía y movimiento | Capturas aprobadas por el usuario en celular y compu |
| 4. Extras | Sin repetir, seguir partida, avisar de un error | Cada estado de §8 probado |

Cada fase termina con commit y con lo que se verificó. No se empieza la siguiente sin el visto bueno.

## 11. Riesgos
- **Calidad del contenido:** hasta 388 etiquetas del agente se pusieron sin ver la opción correcta marcada (auditoría, AUD-01). El
  juego muestra el error si lo hay; conviene hacer antes la ronda de consistencia.
- **Preguntas que envejecen** («distancia actual», «récord»): se detectaron 4 posibles entre las no rechazadas. Revisarlas antes.
- **Grupos chicos:** pueden repetir artículo o quedar sin partida propia.

## 12. Decisiones pendientes
1. ¿Va la idea de la cancha que cambia con el deporte?
2. ¿Se oculta el tema hasta responder, como se propone, o se muestra siempre?
3. ¿Proyecto separado en `juego/` o pensado para integrarse en una app que ya existe?
