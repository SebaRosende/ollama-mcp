# SPEC: juego de trivia deportiva «¿Cuánto sabés de deporte?»

> Fecha: 2026-12-22. Estado: **versión jugable en `juego/`** (`python -m juego`, puerto 8010), con ranking local.
> Es un front aparte del panel de revisión (`web/`). El SPEC del TP (§8) lo incluye como excepción.

## 1. Objetivo
Jugar con las trivias que el usuario marcó «Publicar», con el estilo de su app (QuieroMoverme) y para llevarlo ahí más adelante.
Público: deportistas y personas afines al deporte. Celular primero. Lo que lo distingue: cada respuesta se puede comprobar en la
fuente.

## 2. Reglas del juego
- **Desafío del día:** 10 preguntas de 7 a 10 deportes, **distintas para cada persona** para que no se junten a responder (pedido del usuario), un intento por día. Sale de la fecha de
  Argentina y no repite ninguna hasta haber usado todas (con 378 publicadas, 36 días en la simulación); después vuelven, con al menos 19 días de separación.
- **Reloj:** lo que lleva leer la pregunta y las opciones (17 caracteres por segundo) más 10 segundos. Da entre 15 y 38 s, con
  mediana 21. Un tiempo fijo de 20 s no alcanzaba para leer las más largas. Recargar o salir no lo detiene: lo mide el servidor.
- **Puntos:** 100 por acierto, más hasta 50 por rapidez. El bono baja solo en los últimos 10 segundos: leer no descuenta. Un error
  o quedarse sin tiempo suma 0; nunca se resta.
- **Racha:** días seguidos con el desafío hecho. Si se corta, vuelve a cero, sin avisos ni reproches.
- **Insignias (8):** Debut, Buen ritmo (3 días), Constancia (7 días), Partida perfecta, Reflejos, Polideportivo (25 deportes), Cien
  aciertos y Voy a la fuente. Premian variedad, aciertos y revisar la fuente, no la cantidad de partidas.
- **Un solo juego por día.** No hay partida libre ni sin puntaje (decisión del usuario): al terminar se ve cuánto falta para el próximo.
- **Botón «Jugar de nuevo» (prueba, pedido del usuario):** borra el resultado propio de hoy y trae otras preguntas.
  Solo existe en esta computadora; con `--red` no.
- **Frase final** según los aciertos, y **compartir** el resultado del día sin revelar las respuestas.

## 3. Qué se tomó de otras apps

| App | Qué hace | Qué se tomó |
|---|---|---|
| [Kahoot](https://support.kahoot.com/hc/articles/115002303908) | Más puntos cuanto antes se acierta | El bono por rapidez, pero sin descontar la lectura |
| [Immaculate Grid](https://en.wikipedia.org/wiki/Immaculate_Grid) | Un juego deportivo por día, igual para todos | El desafío del día |
| [Duolingo](https://blog.duolingo.com/how-duolingo-streak-builds-habit) | Racha diaria; ligas semanales según análisis de terceros | La racha y, para el ranking, la idea semanal |
| [Wordle](https://www.npr.org/2022/01/12/1071840091) | Una sola partida por día, la misma para todos, y resultado en cuadraditos | El único intento diario, la cuenta para el próximo y compartir sin revelar respuestas |
| [Trivia Crack](https://apps.apple.com/us/app/preguntados/id651510680) | Duelos, colección y ranking | Coleccionar insignias. Los duelos, más adelante |

Advertencia: un [estudio sobre Duolingo](https://arxiv.org/pdf/2203.16175.pdf) describe usos indeseados de puntos y tablas de posiciones. Por eso
la tabla cuenta un solo desafío por día y aparecer es opcional.

## 4. Pantallas y contenido
- **Inicio:** invitación, «Empezá el desafío del día», puntos, racha, tabla de posiciones e insignias con su avance.
- **Pregunta:** deporte, avance, puntos y reloj siempre a la vista. **El tema y la fuente quedan ocultos hasta responder.**
- **Respuesta:** la correcta, la explicación y el enlace «Fuente». La cita no se muestra (decisión del usuario). Antes de salir
  pregunta «¿Querés ir a es.wikipedia.org?» y abre la versión exacta del artículo (`oldid`) en otra pestaña.
- **Final:** frase, puntos, insignias ganadas y repaso con las falladas primero.
- La dificultad no se muestra: casi todas son «media».

- **Animaciones:** largada «En sus marcas, listos, ¡ya!», casilleros de avance, puntos que suben, festejo desde 7 aciertos. Siempre
  responden a algo que hizo la persona, y con «reducir movimiento» no corren.
- **Sonidos:** cortos, de cancha (silbato, bombo e hinchada, más un tictac que se hace fuerte en los últimos 5 segundos; estilo elegido por el usuario), hechos por código (`sonidos.js`), sin archivos ni licencias. Uno distinto por situación. Se silencian con un botón.

## 5. Estilo y datos
- **Estilo:** tomado de `depo-app` (solo lectura): colores `qm-*`, Inter, degradé y dibujo de la portada, botones píldora, tarjetas
  redondeadas y voseo. Las insignias usan el aro de la portada, que se completa con el avance.
- **Datos:** `juego/preguntas.py` lee la base de trivias en solo lectura. Entra lo que tiene etiqueta principal «Publicar», origen
  agente, una sola correcta, evidencia y `revision_id`. El avance vive en `datos/juego.db` (no se versiona).

## 6. Ranking (prueba local)
- El servidor (`juego/reglas.py`) elige el desafío, guarda las respuestas, mide el tiempo y calcula los puntos. **La correcta no llega
  al navegador hasta responder.**
- **Tabla del día** y **de la semana** (lunes a domingo). Cuentan los desafíos completos. Con los mismos puntos gana quien tuvo más
  aciertos; si siguen iguales, comparten el puesto. Se ve el propio puesto aunque no esté entre los 20 primeros.
- **Apodo elegido**, nunca nombre ni email, y aparecer es opcional. Sin login: una clave al azar queda en el navegador y en la base
  solo su resumen.
- Límites de la prueba: quien borra los datos del navegador pierde su apodo, y una persona puede crear más de uno. Se resuelve con
  el login de la app.
- `--red` permite entrar desde otros aparatos de la misma red. No está pensado para internet.

**Para llevarlo a la app:** usar su login y su backend (`quieromoverme-club-api`), con las mismas reglas. Definir una regla para
menores. Los puntos no se mezclan con los KM del club.

## 7. Verificación
`tests/test_juego.py` y una partida completa en Chrome a 320, 390 y 1280 px: apodo, largada, reloj, recarga, respuesta tarde, puntos,
racha, insignias, un intento por día, tablas con cuatro personas, silencio, aviso de salida y falta de conexión. **No probado:**
teléfono real, `--red`, Safari, lector de pantalla y compartir desde el celular. Los sonidos se dispararon, pero nadie los escuchó.

## 8. Riesgos
- **Calidad:** hasta 388 etiquetas del agente se pusieron sin ver la correcta marcada (auditoría, AUD-01). En una competencia, una
  respuesta mal marcada molesta más: conviene hacer antes la ronda de consistencia.
- **Preguntas que envejecen:** se detectaron 4 posibles.
- **Cantidad:** con 10 por día y 378 preguntas, empiezan a repetirse después del primer mes.

## 9. Decisiones
**Tomadas (2026-12-22):** una sola trivia multideporte; tema oculto hasta responder; sin dificultad; proyecto separado; estilo de su
app; tiempo, puntos, desafío del día, insignias y frase final; ranking del día y de la semana, con apodo, primero como prueba local;
una sola trivia diaria, sin partida libre ni sin puntaje; animaciones y sonidos; solo «Fuente», con aviso antes de salir.
