# SPEC: juego de trivia deportiva «¿Cuánto sabés de deporte?»

> Fecha: 2026-12-22. Estado: **versión jugable en `juego/`** (`python -m juego`, puerto 8010), sin servidor ni usuarios.
> El **ranking (§6) es una propuesta**: no está construido y espera decisiones del usuario (§9).
> Es un front aparte del panel de revisión (`web/`). El SPEC del TP (§8) lo incluye como excepción.

## 1. Objetivo
Jugar con las trivias que el usuario marcó «Publicar», con el estilo de su app (QuieroMoverme) y para llevarlo ahí más adelante.
Público: deportistas y personas afines al deporte. Celular primero. Lo que lo distingue: cada respuesta se puede comprobar en la
fuente.

## 2. Reglas del juego
- **Desafío del día:** 10 preguntas de 10 deportes distintos, las mismas para todos, un intento por día. Sale de la fecha de
  Argentina y prefiere las preguntas menos usadas (con 378 publicadas, 30 días sin repetir).
- **Partida libre:** 10 preguntas que la persona todavía no respondió. No usa las del desafío de hoy.
- **Reloj:** lo que lleva leer la pregunta y las opciones (17 caracteres por segundo) más 10 segundos. Da entre 15 y 38 s, con
  mediana 21. Un tiempo fijo de 20 s no alcanzaba para leer las más largas. Recargar o salir no lo detiene. Se puede apagar.
- **Puntos:** 100 por acierto, más hasta 50 por rapidez. El bono baja solo en los últimos 10 segundos: leer no descuenta. Un error
  o quedarse sin tiempo suma 0; nunca se resta.
- **Racha:** días seguidos con el desafío hecho. Si se corta, vuelve a cero, sin avisos ni reproches.
- **Insignias (8):** Debut, Buen ritmo (3 días), Constancia (7 días), Partida perfecta, Reflejos, Polideportivo (25 deportes), Cien
  aciertos y Voy a la fuente. Premian variedad, aciertos y revisar la fuente, no la cantidad de partidas.
- **Frase final** según los aciertos, y **compartir** el resultado del día sin revelar las respuestas.

## 3. Qué se tomó de otras apps

| App | Qué hace | Qué se tomó |
|---|---|---|
| [Kahoot](https://support.kahoot.com/hc/articles/115002303908) | Más puntos cuanto antes se acierta | El bono por rapidez, pero sin descontar la lectura |
| [Immaculate Grid](https://en.wikipedia.org/wiki/Immaculate_Grid) | Un juego deportivo por día, igual para todos | El desafío del día |
| [Duolingo](https://blog.duolingo.com/how-duolingo-streak-builds-habit) | Racha diaria; ligas semanales según análisis de terceros | La racha y, para el ranking, la idea semanal |
| [Trivia Crack](https://apps.apple.com/us/app/preguntados/id651510680) | Duelos, colección y ranking | Coleccionar insignias. Los duelos, más adelante |

Advertencia: un [estudio sobre Duolingo](https://arxiv.org/pdf/2203.16175.pdf) describe usos indeseados de puntos y tablas de posiciones. Por eso la
partida libre no va a sumar al ranking.

## 4. Pantallas y contenido
- **Inicio:** invitación, «Empezá el desafío del día», partida libre, puntos, racha e insignias con su avance.
- **Pregunta:** deporte, avance, puntos y reloj siempre a la vista. **El tema y la fuente quedan ocultos hasta responder.**
- **Respuesta:** la correcta, la explicación, la cita textual y el enlace a la versión exacta del artículo (`oldid`).
- **Final:** frase, puntos, insignias ganadas y repaso con las falladas primero.
- La dificultad no se muestra: casi todas son «media».

## 5. Estilo y datos
- **Estilo:** tomado de `depo-app` (solo lectura): colores `qm-*`, Inter, degradé y dibujo de la portada, botones píldora, tarjetas
  redondeadas y voseo. Las insignias usan el aro de la portada, que se completa con el avance.
- **Datos:** `juego/exportar.py` genera `juego/datos/preguntas.json` desde la base, en solo lectura. Entra lo que tiene etiqueta principal
  «Publicar», origen agente, una sola correcta, evidencia y `revision_id`. No salen etiquetas, veredictos, modelos ni lotes.
- **Avance de la persona:** se guarda en el navegador. Se pierde si se borran los datos o se cambia de aparato.

## 6. Ranking (propuesta)
**Por qué necesita un servidor.** Hoy las respuestas correctas viajan al navegador y el puntaje se calcula ahí: cualquiera podría
inventarse uno. Para competir en serio, el servidor tiene que guardar las respuestas, medir el tiempo y calcular los puntos.

**Dónde.** En la app del usuario, que ya tiene ingreso con cuenta y un backend propio (`quieromoverme-club-api`). Hacer otro login acá
sería trabajo repetido.

**Reglas propuestas**
- Cuenta solo el desafío del día, con reloj y un solo intento.
- **Tabla del día** y **tabla de la semana** (lunes a domingo, suma de los días). La semanal vuelve a cero, así quien llega nuevo
  puede competir.
- Empates: gana quien tuvo más aciertos; si siguen iguales, comparten el puesto.
- Se ve el propio puesto aunque no esté entre los primeros.
- Se muestra un **apodo elegido**, nunca el nombre real ni el email, y aparecer es opcional. Los menores requieren una regla propia.
- Sin premios con valor económico. Los puntos no se mezclan con los KM del club, que se ganan al canjear beneficios.

**Qué haría falta**

| Pedido | Qué hace |
|---|---|
| Empezar el desafío | Crea el intento y devuelve la primera pregunta **sin la correcta** |
| Responder | Mide el tiempo, guarda, calcula y devuelve la correcta, la fuente y la pregunta siguiente |
| Ver la tabla | Primeros puestos y el propio, del día o de la semana |

Tablas: preguntas publicadas, desafío por fecha, intento (uno por persona y día), respuestas y apodo.

## 7. Verificación
Probado en Chrome a 320, 390 y 1280 px: desafío completo con teclado, vencimiento del reloj, recarga a mitad de pregunta, puntajes, racha,
insignias, un intento por día, mismo desafío en dos navegadores, sin preguntas nuevas y falla de carga. **No probado:** teléfono real,
Safari, lector de pantalla y compartir desde el celular.

## 8. Riesgos
- **Calidad:** hasta 388 etiquetas del agente se pusieron sin ver la correcta marcada (auditoría, AUD-01). En una competencia, una
  respuesta mal marcada molesta más: conviene hacer antes la ronda de consistencia.
- **Preguntas que envejecen:** se detectaron 4 posibles.
- **Cantidad:** con 10 por día y 378 preguntas, empiezan a repetirse después del primer mes.

## 9. Decisiones
**Tomadas (2026-12-22):** una sola trivia multideporte; tema oculto hasta responder; sin dificultad; proyecto separado; estilo de su
app; tiempo, puntos, desafío del día, insignias y frase final.

**Pendientes:**
1. Ranking: ¿tabla del día y de la semana, como se propone?
2. ¿Se construye dentro de la app con su login, o primero una prueba en esta computadora?
