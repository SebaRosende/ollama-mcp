# Retomar: estado de la conversación

Este archivo resume lo que vamos hablando con Claude Code, para poder retomar si se corta el chat. Se actualiza en cada paso. La fuente de verdad sigue siendo `docs/SPEC_tp_seminario.md`.

## 2026-12-28 (pre-entrega)
- El usuario pidió subir todo a GitHub para mandarle una pre-entrega al profesor (`andresdp`); sin fecha definida, el formato es el repo. Antes pidió informe y README más breves (hecho).
- Antes del push: sin claves de LLM en ninguna versión del historial, `.env` nunca commiteado, 213 pruebas, y en un clon limpio la carga y los reportes dan lo mismo.
- Prueba real de generación sobre una copia: 2 trivias pasaron los controles nuevos; el generador no llamó al revisor (modo `tool`). Sin decidir si la revisión pasa a ejecutarla el código; el profesor pidió el middleware.

## 2026-12-28 (noche): control de calidad
- El usuario: «revisa todas las preguntas y las pasamos a rechazadas por IA, no puedo hacer un app con preguntas mal hechas». Hecho: 710 leídas, 173 sacadas (65 de la cola, 108 «Publicar»). Juego 410 → 302; cola 235. Detalle en `docs/revision_claude.md`; se deshace en el panel. No se tocaron etiquetas ni veredictos (`revision_calidad`, `estado` = rechazada).
- Prueba de agregar redacción al revisor actual (scratchpad, sin cambios en el proyecto): no sirve con los modelos gratis; marcó 7 de 15 malas pero casi siempre con motivos inventados, y también 2 de 6 buenas. Solo `gpt-oss-120b` vio bien el «club/clubes».
- El usuario: «dale» a los controles por código. Hechos (`validar_enunciado`; misma respuesta + mismo artículo = mismo hecho). Encontraron 1 activa más (y otra que el usuario ya había rechazado): total 174, juego 301, cola 235. Las repetidas por código: solo ~8 de 37 (se le había dicho «buena parte»; corregido). Preguntó de dónde salieron los datos falsos: conocimiento del modelo, contrastados después con las copias de los artículos.

## 2026-12-28 (tarde): ronda de consistencia
- Buscador en el panel (busca en todas, sin tildes, por artículo, pregunta u opciones). El usuario detectó una redacción mala publicada (`agente-3440c6f41098`, «club» por «clubes») que puede corregir él. Se le propuso que el revisor avise problemas de redacción; sin decidir.
- El usuario hizo la ronda: 35/40 iguales, κ = 0,23; los 5 desacuerdos son por «poco interesante».
- **El clasificador no se entrena todavía** (pedido del usuario). Claude Code lo corrió una vez por error antes del pedido; el reporte no está en el repo y el método no cambió (`preregistro.md` §9).
- Front: se sacaron los contadores repetidos («Clasificar en cola» y la tarjeta «No publicar»). La pestaña «Comparación H2» quedó oculta (`hidden` en `web/index.html`); para recuperarla, sacar ese atributo.

## 2026-12-28 (después): import del export y middleware
- El usuario aprobó: comando para cargar la base y arreglar el middleware con 1 prueba real. Preguntó el peso (datos: unos MB, nada en GB) y qué es que la aprobación se apruebe sola (explicado; sin cambios).
- Hecho: `python -m almacen.importar`; sin base, los programas cortan en vez de pisar el export. En un clon, reportes idénticos.
- Hecho: la rúbrica guarda veredicto, proveedor y modelo en corridas de una trivia (`REVISION_MODO=rubrica`). 3 corridas reales sobre una copia de la base; la tercera cumplió. 202 pruebas.
- Sin push. Pendiente del usuario: ronda de consistencia y decidir cuándo unir a `main`.

## 2026-12-28: README, informe y decisiones sobre la auditoría
- Decisiones del usuario: **no eliminar** las trivias rechazadas que se reactivaron; sí README e informe; **no** unir a `main` ni subir todavía; el clasificador se espera. Preguntó para qué cargar la base desde el export (explicado; sin decidir).
- Hecho: `README.md` reescrito, `docs/informe.md` nuevo, `reportes/resumen_agente.md` regenerado (456 etiquetadas del agente) y agregado al informe de auditoría. 196 pruebas pasan.
- Nuevo hallazgo: en un clon, `migrar_baseline.py` reduce el export de 959 a 70 líneas.
- Consignas del profesor (contra `notas_tp_b7.md`): pendientes el **middleware de reflexión** (conectado, sin corrida real y sin guardar el veredicto) y el clasificador como señal (sin entrenar ni conectar).
- Pendiente del usuario: decidir el import del export, el middleware, la ronda de consistencia y el push.

## Auditoría del 2026-12-27 (para mandar el repo al profesor)
- Pedido del usuario: auditoría completa, con una skill, para mandarle el repo al profesor.
- Hecha en solo lectura: skill nueva `.claude/skills/auditar-trivias/`, informe en `docs/auditorias/2026-12-27-informe.md` y controles en `2026-12-27-controles.md`. No se corrigió nada ni se subió.
- **Antes de mandar:** un clon no puede reproducir resultados (no hay importación del export); `main` en GitHub está atrasada; falta informe y README; no existe el subagente `revisor` del SPEC; declarar que Claude Code revisó 366 trivias. No mandar la carpeta comprimida: tiene `.env`.
- Espera decisión del usuario: qué arreglar, y si unir la rama a `main` y subir.

## Estado al 2026-12-23: vuelta al TP
- **Para retomar (cierre de la madrugada del 23/12):**
  1. Cuando el usuario diga «dale con los 9»: `python -m agente.comparacion --n 5` y después otra tanda con el resto, solo con Gemini (el cupo se renueva cerca de las 4). Claude Code las revisa, el usuario las etiqueta en el panel («Comparación H2») y se corre `python -m evaluacion.evaluar`. Ese es el número definitivo de H2, dé lo que dé: no ajustar el agente para volver a medir sobre los mismos artículos.
  2. Ronda de consistencia del usuario, desde el 24/12 a las 15:32. Después, entrenar el clasificador.
  3. Informe y README: el usuario dijo que **todavía no**. Tampoco hay fecha de entrega.
  4. El panel hay que reiniciarlo para ver los cambios de código. El juego quedó cerrado (el sistema lo detuvo por falta de memoria): `python -m juego`.
  5. Quedan 304 trivias sin etiquetar fuera de la comparación; no son urgentes.
- El juego queda como está (un desafío por día, preguntas distintas por persona, ranking local). Seguimos con el TP. **Push autorizado y hecho** en `feature/regenerar-trivia-motivo`.
- **Medido hoy** (`python -m evaluacion.evaluar`): agente 892 registros, 412 etiquetados, 378 publicables (92 % [89–94]); baseline 56 de 67 (84 % [73–91]). H1: p = 0,52 en el agente. κ revisor–humano = -0,01: el revisor aprueba casi todo. No son los mismos artículos, así que esto **no** responde H2.
- **Falta, en orden:** 1) ~~usuario: etiquetar las 41 de la comparación H2~~ **hecho el 23/12: agente 38/48 (79 %), baseline 39/42 (93 %) en 42 artículos comunes, diferencia -14 puntos, no concluyente y en contra (`reportes/comparacion_h2.md`)** (botón «Comparación H2» del panel; deja afuera 2 escritas por un modelo de respaldo); 2) Claude: los 9 artículos que faltan, cuando Gemini tenga cupo; 3) usuario: ronda de consistencia, desde el 24/12 15:32; 4) ~~tabla de H2 en `evaluar.py`~~ hecha: volver a correrla con los 9 artículos; 5) entrenar el clasificador (hoy 45 «No publicar», 34 del agente); 6) `docs/informe.md` y `README.md` nuevo (el actual es viejo).

## Estado al 2026-12-22
- **Decisiones del usuario tras la auditoría (2026-12-22):** 1) corregir panel y métricas; 2) agregar la vista de consistencia; 3) **no** declarar H2 «no concluyente» por ahora; 4) adaptar las dos skills de `depo-app`. **La entrega del TP se posterga, fecha a definir** (lo que abajo dice «24/12» quedó viejo).
  - **Hecho:** `web/app.js` vuelve a marcar la opción correcta; H1 se mide solo sobre las mezcladas (p = 0,63); el rechazo automático sale de los veredictos (baseline 2/67); la tabla suma el filtro «hecho nuevo» (`5f76d6b`). Vista «Consistencia» a ciegas y κ intra-anotador (`0e818b2`). Skills en `.claude/skills/`.
  - **Falta (usuario):** hacer la ronda de consistencia. El sorteo es único: conviene iniciarlo desde el **24/12 a las 15:32**, cuando entran las 466 etiquetas (el 22/12 entraban 180).
  - **Clasificador preparado, sin entrenar:** dependencias instaladas y fijadas; intervalos por artículo; variante mezclada sin rasgos que delatan el brazo (AUC para adivinarlo: 1,00 → 0,91, así que solo vale como complemento). Enmiendas en `docs/preregistro.md` §8. Se entrena **después** de la ronda de consistencia.
  - **Botón «Eliminar»:** el usuario decidió dejarlo como está.
  - **H2, costo medido** (66 lotes, 735 trivias): 1,5 llamadas y ~37 mil tokens de entrada por trivia guardada. Para ~60 trivias (una por cada artículo del baseline dentro del alcance, son 61): ~90 llamadas a Gemini y 60 al revisor. Ya hay 6 `pendiente` sin etiquetar sobre esos artículos. Falta que el usuario autorice generar.
  - **H2, prueba de 3 hecha (`lote-20261223-020419`):** comando nuevo `python -m agente.comparacion --n N --semilla S` (un lote, una trivia por artículo de `datos/temas_comparacion.csv`, fuera de la rotación normal). Resultado: 3 válidas y 1 rechazada por «mismo hecho» que el agente reemplazó. Costo: 7 llamadas a Gemini y 70 mil tokens de entrada. Quedan 50 artículos.
  - **Claude Code como revisor (pedido del usuario):** 9 trivias revisadas (6 que estaban pendientes y las 3 nuevas), todas aprobadas, 2 con una duda anotada en `ambiguedad`. Quedan en la cola para que el usuario las etiquete. Al informar el acuerdo revisor–humano, separarlas de las de OpenRouter y Groq.
  - **H2, los 50 restantes (autorizado):** 5 lotes de 10 en marcha desde las 23:10 del 22/12. En el lote 1 (`lote-20261223-021028`) el agente usó el revisor de OpenRouter (`liquid/lfm-3-1.7b:free`) en 6 trivias; corregido para los siguientes: `agente.comparacion` corre con `REVISION_MODO=externa` y las trivias quedan `pendiente` hasta que las revisa Claude Code. Las 6 las volvió a revisar Claude Code a pedido del usuario (el veredicto anterior queda en `veredicto_anterior`) y también la pendiente de ese lote. A corregir: `agente-a9bb6c4b5490` pide «mes y año» y las opciones solo traen años.
  - **Juego nuevo (`juego/`, `python -m juego`, puerto 8010):** primera versión según `docs/SPEC_front_trivia.md`. El usuario decidió probar la cancha por deporte, ocultar el tema hasta responder, proyecto separado y no mostrar la dificultad. Probado en Chrome a 320, 390 y 1280 px. **El usuario no aprobó el estilo: su app tiene otro y va a pasar la información para adaptarlo.** Además pidió una sola trivia multideporte con la invitación «¿Cuánto sabes de deporte?», en vez de elegir deporte: hecho, con 10 deportes distintos por partida. **Después** autorizó leer `depo-app` (solo lectura) y pidió tiempo, puntos, frase final, ranking, desafío del día e insignias: hecho todo menos el **ranking**, que necesita servidor y login (propuesta en `docs/SPEC_front_trivia.md` §6, espera decisión).
  - **Juego, segunda etapa (2026-12-22):** un solo desafío por día (se quitó la partida libre y sin puntaje), ranking local del día y de la semana con apodo, sonidos y animaciones. El servidor calcula los puntos (`juego/reglas.py`, base `datos/juego.db`). La cita de Wikipedia no se muestra: solo «Fuente», con aviso antes de salir.
  - **Sonidos (2026-12-23):** el usuario eligió el estilo cancha, hecho por código. **Decidido: queda así, lo gratis y básico, sin grabaciones.** Alternativa descartada por ahora: reemplazar hinchada y silbato por grabaciones de Freesound: 397434 (hinchada, CC0) y 90743 (silbato de fútbol, CC BY 3.0, exige nombrar a Pablo-F). Para bajarlas hace falta cuenta: las baja el usuario.
  - **Comparación H2:** la tanda de los artículos faltantes se frenó: Gemini llegó a su límite y el generador pasó solo a Groq y OpenRouter. Ahora la comparación usa solo Gemini (`con_respaldo=False`). Quedaron 5 trivias escritas por modelos chicos: `lote-20261223-023821` (1 en la cola, 1 rechazada) y `lote-20261223-024614` (1 pendiente, 2 rechazadas). Sacarlas al medir H2.
  - **Pendientes viejas revisadas (permiso ampliado por el usuario):** Claude Code revisó las 310: 304 a la cola y 6 rechazadas; 57 llevan nota (repetidas, deporte mal puesto, redacción). Leyó todas las citas; el artículo completo, solo en las dudosas. No queda ninguna `pendiente`.
  - **Falta:** generar los artículos de la comparación que quedan, en tandas de 5 o menos y cuando Gemini tenga cupo: `python -m agente.comparacion --n 4`. **Autorizado por el usuario para «mañana»** (respondido la noche del 22 al 23/12): son 9 artículos, solo con Gemini, y los revisa Claude Code. Probar el juego desde el celular (`--red`): por ahora no.
  - **Sin decidir:** el resto de los hallazgos abiertos del informe de auditoría.
- **Auditoría completa (2026-12-22, solo lectura):** plan permanente en `docs/plan-auditoria-completa.md` (adaptado del de `depo-app`) e informe en `docs/auditorias/2026-12-22-informe.md`. No se corrigió nada: el usuario elige qué arreglar.
  - **Antes de escribir el informe del TP:** la UI no marca la opción correcta desde el 15/12 (hasta 389 etiquetas); H1 está mal calculada en `reportes/` (bien calculada, p = 0,63); los 10 rechazos del baseline son decisiones humanas; H2 no es concluyente; falta la vista para la ronda de consistencia.
- **Cierre del día (próximo paso 2026-12-23):**
  - Rama `feature/regenerar-trivia-motivo`, árbol limpio, **sin push** (commits locales pendientes de autorización para subir).
  - Último commit de código: `da18313` (`T6: corregir bootstrap por trivia única, limpiar entrenar.py y sumar tests`).
  - **Para retomar mañana en orden:**
    1. Decidir si instalar y fijar `scikit-learn` y `numpy` en `requirements.txt` (en qué entorno/venv).
    2. Decidir si `revisor_llm` en `clasificador/entrenar.py` se evalúa sobre todas las trivias indicando `revisor_con_veredicto` o solo sobre `revisor_presente == 1`.
    3. Correr `pytest` completo (incluyendo `tests/test_entrenar.py` una vez instalados `numpy`/`sklearn`).
    4. Cuando el usuario lo autorice, correr `python -m clasificador.entrenar` y revisar `reportes/clasificador.md` (exploratorio si `< 40` negativos del agente).
    5. Pasar las trivias `pendiente` por el revisor IA cuando haya cuota, si corresponde.
    6. **T7 (entrega 24/12):** redactar `docs/informe.md` simple (incluida sección de escalabilidad y nota de procedencia no confiable en registros previos a T2), reescribir `README.md`, y hacer chequeo final de secretos/archivos ignorados antes del push.
- **T6 (Clasificador "¿publicable?") — revisión y ajustes sin ejecutar el modelo:**
  - `docs/preregistro.md` (T6.1) ya commiteado en `c223ac0`.
  - `clasificador/features.py` y `tests/test_features.py`: rasgos de longitud correcta vs distractores, `tipo_respuesta`, opción `incluir_revisor` y exclusión explícita de `estado` y `origen`.
  - `clasificador/entrenar.py`: corregida la agregación en `evaluar_variante` para promediar las predicciones *out-of-fold* por trivia única antes del bootstrap (evita inflar `n` × `repeticiones`), se informa `revisor_con_veredicto`, se limpiaron imports sin usar (`ColumnTransformer`, `Pipeline`) y comentario borrador, y se aclaró en el reporte la codificación `No publicar = 1`.
  - Agregado `tests/test_entrenar.py` con base sintética pequeña (usa `pytest.importorskip` para `numpy`/`sklearn`).
  - Pendiente: instalar/fijar `scikit-learn` y `numpy` en `requirements.txt` si se decide correr T6, definir si `revisor_llm` se evalúa solo sobre `revisor_presente == 1`, y ejecutar el entrenamiento real cuando el usuario lo autorice.
- **T5 (Evaluación del brazo agente) completada:**
  - `evaluacion/evaluar.py`: soporta `python -m evaluacion.evaluar`, suma tasa y motivos de rechazo (código vs revisor IA), publicables humanos con IC Wilson, matriz de confusión revisor–humano y κ de Cohen, y genera `reportes/tabla_filtros.md` y `reportes/resumen_agente.md`.
  - Verificado con `pytest -q`: **156 passed** (incluyendo tests de κ y reportes sobre base de juguete) y corrida real `python -m evaluacion.evaluar`.
- **T3 (Middleware de reflexión `RubricMiddleware`, spike controlado) completada:**
  - `agente/config.py`: se agregaron `REVISION_MODO` (`tool` por defecto | `rubrica`), `RUBRICA_MAX_ITERACIONES=2` y `proveedor_evaluador_distinto()`.
  - `agente/rubrica.py`, `agente/agente.py` y `agente/generar.py`: se conectó `RubricMiddleware` (de `deepagents==0.7.50`) con rúbrica de 2 criterios (evidencia respalda la respuesta + única opción correcta) usando un proveedor distinto al generador, más `veredicto_desde_evaluacion` y `persistir_evaluacion` (con respaldo en `revisor.py` ante `grader_error`).
  - **Nota del spike (qué funcionó y qué no):** `RubricMiddleware` funciona y permite el bucle `needs_revision` hasta `max_iterations`, pero corre en `after_agent` sobre la salida global del agente (después de pausar/reanudar `interrupt_on`), no por cada `trivia_id` individual en lotes múltiples. Por eso se mantiene `REVISION_MODO=tool` por defecto para producción y se documenta el hallazgo.
  - Verificado con `pytest -q`: **154 passed** (incluyendo `tests/test_t3_rubrica.py`, sin llamada real a LLM).
- **T2 (Procedencia real del modelo y `mismo_proveedor`) completada:**
  - `agente/revisor.py`: `crear_revisor` usa `include_raw=True` y `revisar_trivia_con_metadatos` extrae el modelo real de `response_metadata` (o `"desconocido"` si falta).
  - `agente/reanudar.py`, `agente/agente.py` y `agente/tools.py`: `procedencia_desde_estado` lee el `AIMessage` que llamó a `registrar_trivia`, reanuda con el mismo proveedor que pausó y guarda el `modelo_gen` real (o `"desconocido"`).
  - `almacen/db.py` y `evaluacion/evaluar.py`: columna y migración idempotente `mismo_proveedor` (`proveedor_gen == proveedor_rev`), calculada al guardar/revisar y reportada en `evaluar.py`.
  - Verificado con `pytest -q`: **150 passed** (incluyendo `tests/test_t2_procedencia.py`, sin llamada real a LLM).
- **T1 (Skill conectada al MCP) completada:** se creó `skills/trivia-quality/references/uso_mcp.md`, se agregó la referencia condicional en `skills/trivia-quality/SKILL.md`, se acortó `SYSTEM_PROMPT` en `agente/agente.py` delegando el flujo MCP a la skill, y se sumó `tests/test_skill_mcp.py`. Verificado con `pytest -q`: **145 passed** (sin llamada real a LLM).
- Se completó una corrida de lotes (`agente/lotes.py`) que alcanzó `102/100` trivias (`75 a_revision`, `7 pendiente`, `20 rechazada`).
- Verificación de duplicados sobre las `892` trivias en `datos/trivias.db` (`770` no rechazadas): `0` preguntas exactas repetidas entre no rechazadas y `1` solo par con similitud `>= 0.90` (`0.9041`, país vs. año). Se detectaron y acomodaron en `etiquetas` 2 pares repetidos de hecho (LNB creadores y Ferro campeón 1985) y 1 pregunta obvia de Generación Dorada (`agente-26639b0f042a`).
- El usuario completó toda la cola `a_revision` (`0` pendientes de etiquetar en esa vista).
- Contadores en `datos/trivias.db`: `892` trivias (`378 a_revision`, `77 aprobada`, `315 pendiente`, `122 rechazada`); **466 etiquetas humanas** en `principal` (`421` Publicar / `45` No publicar: `24 poco_interesante`, `8 redaccion`, `6 otro`, `6 fuera_de_alcance`, `1 obvia`).
- Pendiente: pasar las `315` trivias `pendiente` por el revisor IA (`python -m agente.revisar --margen 0`), evaluar si hace falta llegar a `80` "No publicar" (faltan `35`), entrenar el clasificador ML + ronda de consistencia (40 al azar), `docs/informe.md` y `README.md`.

## Estado al 2026-12-14

## Botón «Generar otra versión» (2026-12-16)
- Causa del fallo: la UI servía el JavaScript que mostraba el botón, pero el proceso Python que ocupaba el puerto 8000 tenía cargado un backend anterior y respondía `No encontrado` a `/api/trivias/<id>/regenerar`.
- Se reinició el servidor con el código actual. Verificado: el POST para un id inexistente ahora responde `Trivia no encontrada` (la ruta existe), y el JavaScript servido coincide con `web/app.js`. Esta validación inicial no inició una generación ni llamó a un LLM.
- Se detectó una nueva trivia humana en `datos/trivias.jsonl` (`agente-a9fcc319b82d`); se preservó en el commit `5d062f2`.
- El primer intento real después del reinicio falló en `registrar_trivia`: el modelo pasó solo `Fabricio_Oberto__rev175954302.json`, pero la herramienta esperaba una ruta dentro de `datos/articulos/`. La copia del artículo sí existe.
- Se corrigió `leer_articulo` para resolver también nombres de archivo simples dentro de `datos/articulos/` manteniendo la validación de ruta, y el prompt ahora da explícitamente la ruta completa. Prueba exacta con `Fabricio_Oberto__rev175954302.json` correcta; `pytest` pasa con 101 tests. Servidor reiniciado con el arreglo; no se hizo otro llamado al LLM.
- La versión `agente-25b8bc5d8e4e` del lote `lote-regeneracion-20261216-191740-f6f9616c` quedó `rechazada` por el validador de código, no por el revisor IA: `dificultad fuera de facil|media|dificil`; `proveedor_rev` y `veredicto_revisor` son nulos. Se detectó que la UI la etiquetaba erróneamente como “Revisada por LLM”; se ajustaron las etiquetas para distinguir rechazo de código y rechazo del revisor IA.
- Otro intento quedó guardado como `agente-d16b8d0a81b6`, generado por Groq (`openai/gpt-oss-120b`) y rechazado por el mismo campo `dificultad` omitido. La UI recibió `RateLimitError` aunque había una versión en SQLite; el flujo lanzaba error si la respuesta final del modelo fallaba después del guardado. El tipo señala un límite del proveedor, pero no conserva el detalle necesario para distinguir cuota agotada de límite temporal.
- Se corrigió el flujo para tratar como completada una regeneración si la versión ya se guardó y comunicar la advertencia del fallo posterior; la UI la muestra junto al estado de la versión. Verificación: `pytest` (102 pasan), `node --check web/app.js`, `py_compile` y `git diff --check`. No se repitió una llamada real al LLM.

## Regla de commits (2026-12-16)
- El usuario reforzó que hay que commitear **todos los cambios** al terminar cada paso para evitar perder trabajo. La regla queda explícita en `AGENTS.md`; nunca incluir claves ni secretos. Push solo con autorización.
- Los cambios de regeneración/UI/almacenamiento pendientes en la rama `feature/regenerar-trivia-motivo` se guardaron en `33860f4` (`Agregar regeneración de trivias por motivo`).

## Regeneración por motivo (2026-12-16)
- Se creó la rama `feature/regenerar-trivia-motivo` desde `main` para implementar una nueva versión de trivias del agente marcadas "No publicar".
- La acción usa la categoría elegida como instrucción; solo `otro` requiere comentario. Se conserva la trivia original y su decisión, y la nueva queda vinculada con `version_de` y vuelve a revisión IA sin publicarse automáticamente.
- La UI muestra "Generar otra versión" solo para trivias del agente con una decisión humana negativa; el endpoint ejecuta el proceso en segundo plano y evita iniciar regeneraciones simultáneas.
- Se agregaron estrategias por motivo, validación de precondiciones, exclusión de versiones de la misma familia al revisar duplicados y pruebas enfocadas.
- Verificado antes del commit: `pytest` (100 pruebas), `node --check web/app.js` y `git diff --check`. No se hizo una llamada real al LLM ni una prueba visual en navegador.
- El commit `33860f4` también contiene cambios ajenos a esta función (`AGENTS.md`, `.vscode/`, `datos/trivias.jsonl` y artículos JSON) que estaban en el árbol al guardar. No se restauran ni alteran en esta continuación para preservar esos cambios; no se hizo push.

## Correccion del flujo de etiquetado humano (2026-12-16)
- Se detecto que el endpoint de la UI cambiaba el estado IA a `rechazada` al elegir "No publicar", aunque la decision humana se guarda aparte en `etiquetas`.
- La decision humana ahora solo guarda su etiqueta; no modifica el estado del pipeline IA. Se agrego una prueba de regresion.
- La trivia etiquetada como `redaccion` cuya revision IA aprobo fue restaurada a `a_revision`; conserva la etiqueta humana y queda fuera de "Rechazadas por revisor IA".
- Se agrego la vista "No publicar (humano)" para que las decisiones humanas negativas sigan accesibles sin mezclarse con los rechazos IA. El contador "A revision humano" ahora excluye las trivias ya etiquetadas.
- Las tarjetas con etiqueta humana muestran "Publicar (humano)" o "No publicar (humano)" en el estado visible, y ofrecen "Reabrir decision humana" en vez de repetir los botones de decision.
- El filtro `Pendiente revision humana` excluye tambien las trivias que conservan `estado = a_revision` pero ya tienen etiqueta humana.
- `render()` conserva por separado el boton activo de vista y el boton activo de estado; los filtros de estado ya no disparan el manejador de las pestañas principales.
- En "Generar 1 pregunta", el aviso ahora distingue la generacion de la reanudacion/guardado; al final informa que queda pendiente de revision IA. El polling de estado evita respuestas cacheadas.
- El usuario genero `lote-20261216-175603`: trivia `agente-2233976a56b4` guardada como `pendiente`; falta revisar con IA.
- El boton ambiguo "Actualizar" se renombro a "Recargar datos"; su ayuda aclara que solo consulta la base, actualiza tarjetas/contadores/opciones de lote y no genera, revisa ni modifica trivias.
- Se elimino el boton ⓘ; la explicacion ahora aparece como `title` al pasar el cursor sobre "Recargar datos".
- El encabezado de "Revision IA" explicita sus dos criterios: la evidencia respalda la respuesta y hay una sola opcion correcta.
- El resumen de "Generacion" distingue los controles de codigo (estructura/opciones, evidencia textual y duplicados) del criterio semantico que revisa el LLM despues.
- Verificacion: `pytest tests/test_generacion_web.py` (8 pruebas, todas pasan), `node --check web/app.js` y consulta visual de filtros/tarjetas en el navegador.

## Medicion real de "Generar 1 pregunta" (2026-12-16)
- Se ejecuto desde la UI; lote `lote-20261216-181521`, trivia `agente-50167e2cf0f4` (Seleccion de futsal de Argentina), estado final `pendiente` de revision IA. No se ejecuto la revision IA.
- Desde el clic hasta que la generacion informo que termino: 186.965 s (3:07).
- La reanudacion HITL del lote tardo 147.452 s (2:27); el aviso final de trivia guardada aparecio a los 335.136 s desde el clic (5:35). La diferencia corresponde al refresco/actualizacion final de la UI.
- Mediciones locales sobre esa trivia: estructura/evidencia 0.065 ms en la primera llamada; busqueda de duplicados contra 79 preguntas, 53.943 ms. Paso estructura y evidencia exacta; no duplicada (similitud maxima 0.5595). Medianas de 100 repeticiones: 0.012 ms y 38.697 ms, respectivamente.
- La validacion local observada es insignificante frente a los minutos del flujo. Los intervalos de 187 s y 147 s son fases completas, no duraciones separadas de Gemini, MCP o cada tool: el proceso web no conserva el stdout detallado del agente. La reanudacion ejecuta el grafo HITL para guardar, no la accion separada "Revisar pendientes (IA)".

## Cambio de revisor (2026-12-14)
- El usuario confirmÃ³ que la API de OpenAI no tiene saldo y pidiÃ³ eliminarla del flujo.
- El revisor ahora usa **OpenRouter** por defecto (`PROVEEDOR_REV=openrouter`, `OPENROUTER_API_KEY`) y su lista de modelos con `route=fallback`.
- Si OpenRouter falla, el revisor prueba Groq (`GROQ_API_KEY`, `MODELO_REV_RESPALDO`).
- `OPENAI_API_KEY` ya no se requiere ni figura en `.env.example`; la clave vieja del `.env` queda sin uso y puede eliminarse localmente.
- Se actualizaron `AGENTS.md`, el SPEC y el prompt del agente para reflejar esta decisiÃ³n.
- Pendiente de validaciÃ³n: ejecutar tests y una revisiÃ³n real contra OpenRouter con salida estructurada.

## Prueba de lote con el nuevo flujo (2026-12-14)
- Se ejecutÃ³ `python -m agente.generar --n 10 --semilla 1` con Gemini, OpenRouter y Groq.
- Gemini fallÃ³ con `GoogleAPIError` y Groq tambiÃ©n fallÃ³ con `APIStatusError`.
- El fallback llegÃ³ a OpenRouter, que obtuvo los 10 artÃ­culos y generÃ³ 10 llamadas a `registrar_trivia`.
- El lote quedÃ³ pausado por HITL antes de guardar, como corresponde: `lote-20261214-235946`.
- Estado confirmado: 0 registros guardados; falta reanudar desde la UI con decisiones humanas.

## Control de ritmo de consultas (2026-12-14)
- El lote mostró llamadas paralelas a Wikipedia y a los proveedores; Gemini terminÃ³ con `GoogleAPIError` y Groq con `APIStatusError`.
- Se agregÃ³ `MAX_CONCURRENCIA=1` y `PAUSA_ENTRE_CONSULTAS=5` para serializar el flujo y dejar segundos entre estados/consultas.
- Ambos valores son configurables desde `.env`; la UI sigue en `http://127.0.0.1:8000/`.

## Etiquetado humano inicial (2026-12-15)
- El usuario respondiÃ³ las 10 trivias que mostraba la cola principal.
- Verificado en SQLite: quedaron **10 etiquetas principales** guardadas.
- Esas etiquetas corresponden a la cola existente; el lote generado `lote-20261214-235946` sigue pausado y todavÃ­a tiene 0 registros guardados.

## Reanudación de lote y ordenamiento (2026-12-15)
- Se actualizó `agente/reanudar.py`, `scripts/revisar_trivias.py` y `web/app.js` para aceptar `cantidad` (hasta 10) y responder todas las interrupciones pendientes de un lote al reanudar.
- Verificado en `datos/trivias.db`: las 10 trivias de `lote-20261214-235946` ya quedaron guardadas como `pendiente` (total en la base: 81 trivias; 11 `pendiente`, 18 `a_revision`, 50 `aprobada`, 2 `rechazada`; 10 etiquetas humanas en `principal`).
- Se corrigió el filtro `rechazadas_revisor` en `scripts/revisar_trivias.py` para mostrar cualquier trivia rechazada con `proveedor_rev` (no solo `"openai"`).
- Pendiente: validar una revisión real con OpenRouter/Groq sobre las trivias pendientes y seguir etiquetando desde la UI (`http://127.0.0.1:8000/`).

### Hecho
- **Fase 1, datos y validadores.** Skill `skills/trivia-quality`, 42 tests, baseline migrado a `datos/trivias.jsonl` (70 registros: 50 aprobadas, 18 a revisión, 2 rechazadas) y `reportes/tabla_filtros.md`. Un hallazgo: la respuesta correcta queda en la 2.ª posición en 54 de 68 casos (χ² p≈1e-23).
- **Fase 2, MCP.** `mcp_wikipedia/server.py` (FastMCP 3.4.15, solo lectura) con las tools `buscar_articulo` y `obtener_articulo`, que devuelven el `revision_id`. También tiene resources y el prompt `generar_trivia`. Se descartó `wikipedia-mcp` 2.0.1 porque no expone `revision_id`.

### Pendiente según el SPEC
3. Agente mínimo con `create_deep_agent`, un solo proveedor, que genere 5 trivias válidas.
4. Revisor con otro proveedor y `interrupt_on` (aprobación humana) al guardar.
5. Evaluación e informe en `docs/informe.md`.
6. Entrega: README, `.env.example`, comandos.

### Contexto del TP
- Notas privadas en `info.md` (está en `.gitignore`). Ahí está el resumen del deck `seminario2-deck.pdf`.
- Opción elegida: la **4**, un agente propio (harness) con DeepAgents. El plan B es Neumonía vs. AutoML (opción 1).
- DeepAgents ya es el harness (bucle, tools, planificador, subagentes, `interrupt_on`). Nosotros configuramos el modelo, las tools MCP, la skill y el revisor.

## Decisiones y pedidos del usuario
- 2026-12-14: llevar este `retomar.md` con lo que hablamos.
- 2026-12-14: **sumar ML al TP con un clasificador propio.** Ya lo había pedido antes, pero no quedó en el SPEC (la sección 9 todavía dice "opción 4 sin modelo de ML propio").
- 2026-12-14: **qué predice el clasificador:** "¿Publicarías esta trivia?", con respuesta **sí/no** y un **motivo**.
- 2026-12-14: **las etiquetas las pone el usuario** revisando las trivias a mano. Con esas etiquetas se entrena el modelo.
- 2026-12-14: **destino:** el sistema va a una **app deportiva**, no solo de Olavarría. Hay que ampliar los temas y artículos más allá de Olavarría.
- Descartado: el clasificador de dificultad (opción B).
- 2026-12-14: las preguntas al usuario van siempre numeradas (quedó anotado en `AGENTS.md`).

- 2026-12-14, respuestas del usuario:
  1. Motivos con **lista fija**, elegibles "con un botón" (en la aprobación humana: opciones numeradas).
  2. Las etiquetas se cargan en la **aprobación humana** (`interrupt_on`, Fase 4).
  3. Cantidad: la defino yo. Quedó en **≥300 etiquetas, con ≥80 "no"**, partición 80/20 estratificada.
  4. Alcance: **todos los deportes, foco en Argentina**, incluidos los referentes argentinos afuera (Messi, por ejemplo). El público son **deportistas y personas afines al deporte, no hinchas**.
- Todo esto quedó en el SPEC: sección 4.5 (clasificador), alcance temático en la 3 y nueva Fase 5 "Clasificador" (las fases siguientes se corrieron a 6 y 7).

- 2026-12-14, otra tanda de respuestas:
  1. El usuario quiere etiquetar con los **botones de la UI que ya tiene** (`web/` + `scripts/revisar_trivias.py`: Aprobada / A revisión / Eliminar) y sumarle el clasificador. Choca con dos reglas: no modificar `web/` ni `scripts/` (son baseline) y "sin UI nueva". Le propuse opciones y está pendiente que elija.
  2. **Gemini genera, Groq revisa.**
  3. Las claves ya están en `.env`.
  4. **Todavía no codear.**

- 2026-12-14, decisión sobre la UI:
  1. **Se modifica `web/` y `scripts/revisar_trivias.py`** (autorizado; quedó en `AGENTS.md`). `datos/resultados_trivia.json` sigue intocable.
  2. **Toda la revisión humana va por la UI**, nada en consola.
  3. Se **reemplazan** los botones viejos por **Publicar / No publicar + motivo**.
  - En el SPEC quedó la nueva sección 4.6 (UI de revisión) y se ajustaron la 4.5 y la Fase 4.

- 2026-12-14: **opción A para `interrupt_on`.** El agente pausa antes de `guardar_trivia` y la UI lo reanuda con la decisión humana. El usuario pidió **resolver definiciones antes de codear**.
- Aclaración: `interrupt_on` no impide que la trivia se guarde. **Toda trivia se guarda** (regla de AGENTS.md). Lo que impide es que quede **publicable** sin el visto bueno humano, y registra cada decisión (sí/no + motivo) para medir la tasa de aprobación humana y entrenar el clasificador.

- 2026-12-14, definiciones respondidas:
  1. A la UI llegan también las **rechazadas por el revisor**, en una **sección aparte**. Las que rechaza el código solo se registran. Resuelto: la sección queda como **registro**, con botones opcionales, y el usuario revisa una **muestra al azar de ~30** para estimar cuánto falla el revisor.
  2. El veredicto del revisor y la predicción del clasificador se muestran **después** de que el humano decide.
  3. Lotes de **10**.
  4. **No se edita** en la UI. Un arreglo menor se marca como "No publicar" con motivo `redaccion` y un comentario.
  - Pasado al SPEC 4.6.

## Revisión general de definiciones (2026-12-14)
Respuestas del usuario, ya pasadas al SPEC:
1. Lista semilla curada `datos/temas.csv` (100-150 temas). La armo yo y el usuario la corrige.
2. El agente también genera sobre los artículos del baseline (Olavarría) para comparar ambos brazos; el resto usa el alcance nacional.
3. Se re-etiquetan las 68 trivias del baseline en la UI.
4. Se sacan las métricas de dificultad.
5. No hay una segunda persona para etiquetar. El usuario preguntó si puede servir otro modelo (¿ChatGPT?) o un dataset público. **Pendiente**: le respondí que un LLM no reemplaza el acuerdo entre humanos y que no hay un dataset equivalente (ver la respuesta).
6. Hipótesis H1-H3 aceptadas.
- Decidido por mí: partición agrupada por artículo; checkpointer en SQLite; los nombres de modelo se verifican al codear; me ocupo de `.env.example` y de limpiar `requirements.txt`.

- 2026-12-14, cierre del punto 5:
  1. Sí a re-etiquetar 40 al azar para medir la consistencia del usuario (κ intra-anotador).
  2. Informe **simple**, sin citas de literatura. **Reescribir el README al terminar el TP.**
  3. El usuario pregunta si usar **SQLite** en lugar de CSV/JSON. Pendiente de decidir (ver la respuesta).

- 2026-12-14: **objetivo de la app: delegar todo al modelo**, para que genere y filtre las trivias de la app sin revisión humana. Por eso importa la consistencia del etiquetador.
- 2026-12-14: **SQLite** como fuente de verdad (`datos/trivias.db`), `temas.csv` editable y export `.jsonl` para git. **La app usa Postgres**, así que el esquema tiene que ser portable. Pasado al SPEC 4.4.
- 2026-12-14: el usuario pidió repasar qué más falta del proyecto. Preguntas que le hice:
  1. Punto de operación del clasificador en la app: qué es peor, publicar una mala o descartar una buena.
  2. Licencia de Wikipedia (CC BY-SA): atribución y compartir igual en la app.
  3. Tono de las preguntas (voseo o neutro).
  4. Columnas de `temas.csv` y lista de deportes.
  5. Plan gratuito de Gemini: uso de los datos y cuota.

- 2026-12-14, respuestas al repaso:
  1. Para la app, la idea es automatizar lo más posible (datos, pregunta, respuestas, dificultad), con una revisión humana al final. El clasificador sería un prefiltro.
  2. La licencia CC BY-SA va en las políticas de la app. Anotado en el SPEC (Notas para la app).
  3. Tono **neutro**.
  4. Columnas de `temas.csv` aceptadas.
  5. Plan pago de Gemini para la app: anotado. **Ahora, foco en el TP.**
  6. **ENTREGA: 24/12/2026.** Quedan 10 días.

- 2026-12-14: aceptado el plan de 10 días (está en el SPEC, 7 bis). Mínimo de **200 etiquetas** (objetivo 300). La re-etiqueta de consistencia se hace **2 días** después. Orden de recorte: AutoGluon y después Olavarría ("vamos a llegar").
- 2026-12-14: el usuario propone **evaluar Amazon Bedrock** (tiene créditos de AWS, región sa-east-1). Choca con la regla "solo Gemini o Groq" de AGENTS.md. **Pendiente de decidir** (ver la respuesta).

- 2026-12-14: el usuario también tiene una **API key de OpenAI con 5 USD**. Proveedores posibles: Gemini (gratis), Groq (gratis), Bedrock (créditos de AWS) y OpenAI (5 USD). Hay que elegir generador y revisor. **Pendiente.**

- 2026-12-14: **plan B sin AWS: Gemini genera, OpenAI mini revisa y Groq queda de respaldo.** Actualizados AGENTS.md y el SPEC.
- La clave de OpenAI se pegó en el chat. El usuario dice que ya la rotó, y la variable `OPENAI_API_KEY` ya está renombrada en el `.env` (verificado).
- Definiciones cerradas. Pendiente: confirmar con el profesor la opción 4 + clasificador y el formato de entrega.

## Avance de la Fase 3
- [x] 2026-12-14: **migración a SQLite.** `almacen/db.py` (tablas trivias, etiquetas y temas; esquema portable a Postgres; export `.jsonl`). Adaptados migrar_baseline, evaluar y duplicados. `pytest`: 70 pasan. Corrí la migración real: 70 trivias, la tabla de filtros dio igual que antes. `datos/*.db` está en `.gitignore`.
- [x] 2026-12-14: `datos/temas.csv` con 124 temas (47 de fútbol, 13 de básquet, 9 de tenis y el resto de otros 19 deportes; 81 deportistas). Se importa a la base sin errores. **Falta que el usuario lo corrija.**
  - El usuario vio demasiado fútbol: lo bajé de 47 a 27 (21 %). Ahora son 130 temas de 32 deportes (sumé tenis adaptado, sóftbol, futsal, BMX, esgrima, canotaje, hockey sobre patines y otros).
- 2026-12-14: **regla de git:** commit siempre; **push solo con autorización del usuario** (está en AGENTS.md).
- [x] 2026-12-14: **código del agente mínimo** (commit 9751c88, sin push):
  - `agente/agente.py`: `create_deep_agent` con las tools del MCP, `registrar_trivia` y la skill montada de solo lectura en `/skills/`.
  - `agente/tools.py`: `registrar_trivia` valida, mezcla y guarda siempre en la base (`pendiente` o `rechazada` con motivo).
  - `agente/generar.py`: `python -m agente.generar --n 5 --semilla 1`. Elige temas balanceados por deporte.
  - MCP: `obtener_articulo` ahora acota el texto (`max_caracteres`, 15000 por defecto) para no agotar la cuota.
  - `reglas.md` de la skill, actualizado al alcance deportivo argentino y al tono neutro.
  - Versiones instaladas (sin conflictos con `pip --dry-run`): deepagents 0.7.50, langchain-google-genai 4.6.0, langchain-openai 1.8.10, langchain-groq 1.2.1, langgraph-checkpoint-sqlite 3.2.0. **Todavía no están fijadas en `requirements.txt`.**
  - `pytest`: 77 pasan.
- [ ] **Corrida real: todavía no funcionó de punta a punta.**
  - Con `gemini-3.5-flash`: error 503 (demanda alta) al primer llamado. No guardó nada.
  - Prueba de modelos (14:20): responden `gemini-3.7-flash` y `gemini-3.5-flash-lite`; dan 503 `3.5`, `3.6` y `3.8-flash`; `2.5-flash` ya no existe (404).
  - Corrida con `MODELO_GEN=gemini-3.7-flash`: en 9 minutos no obtuvo ningún artículo ni guardó nada. No se veía el progreso (salida con buffer), así que la corté. **No se sabe si estaba reintentando 503 o trabada.**
  - Modelo de OpenAI para el revisor (Fase 4): están disponibles `gpt-5.4-mini` y `gpt-5.4-nano`. Falta verificar el precio.

## Pasos a seguir (en orden)
1. Mostrar el progreso en `agente/generar.py` (usar `astream` e imprimir cada llamada a una tool) y bajar `max_retries` / poner timeout en `config.modelo_generador()`, para ver dónde se traba. El usuario rechazó hacer este cambio en ese momento: **preguntarle antes de seguir.**
2. Correr de nuevo el lote de 5 con `gemini-3.7-flash` (o con `gemini-3.5-flash-lite`). Criterio de la Fase 3: 5 trivias válidas (`pendiente`).
3. Si Gemini sigue con 503: usar Groq de respaldo para generar (está en `.env`).
4. Fijar las versiones nuevas en `requirements.txt` y limpiar lo viejo (`streamlit`, etc.). Crear `.env.example` con `OPENAI_API_KEY`.
5. Actualizar `MODELO_GEN` por defecto en `agente/config.py` según lo que funcione.
6. Fase 4: revisor (OpenAI mini), `interrupt_on` con checkpointer SQLite, y la UI (`web/` + `scripts/revisar_trivias.py`) con Publicar / No publicar + motivo.
7. Pendientes del usuario: revisar `datos/temas.csv` (130 temas, 27 de fútbol); confirmar con el profesor; autorizar el push (hay commits locales sin subir).

## Próximo paso
Fase 3: migrar a SQLite, armar `temas.csv` y el agente mínimo con Gemini.

## Actualización 2026-12-14 (continuación)
- Se hizo observable `agente/generar.py`: ahora usa `astream` y muestra llamadas y respuestas de tools sin imprimir claves ni contenido sensible.
- `agente/config.py`: el modelo por defecto es `gemini-3.7-flash`; `retries=2` y `request_timeout=90` son configurables con `REINTENTOS_GEN` y `TIMEOUT_GEN`. Se corrigió `max_retries`, que no coincide con la firma instalada.
- Validación local: compilación correcta y `pytest`: **77 tests pasan**.
- Corrida real `python -m agente.generar --n 5 --semilla 1`: falló en la primera llamada a Gemini con `504 DEADLINE_EXCEEDED`, sin llamadas MCP ni trivias guardadas. Queda confirmado el bloqueo del proveedor/modelo, no un cuelgue silencioso del agente.
- Se fijaron en `requirements.txt` las versiones verificadas del entorno y se agregó `OPENAI_API_KEY` a `.env.example`.
- El fallback Groq se probó: se activó después del fallo de Gemini, pero el modelo anterior (`llama-3.3-70b-versatile`) devolvió 404. El listado real de la cuenta incluye `openai/gpt-oss-120b`, que queda como modelo de respaldo.
- Con `openai/gpt-oss-120b`, el fallback llegó a ejecutar tools (`ls`, `read_file`), pero la cuenta respondió `429` por límite de tokens por minuto; no se guardaron trivias. Falta repetir con cuota disponible o un modelo Groq más liviano.

## Siguiente paso actualizado
Implementar el fallback automático a Groq para la Fase 3, probar un lote de 5 y luego continuar con el revisor OpenAI + HITL/UI.

## Actualización 2026-12-14 (verificación OpenAI)
- Se probó `OPENAI_API_KEY` contra `OpenAI().models.list()` sin imprimir la clave.
- Resultado: **HTTP 401 `AuthenticationError`**; la clave configurada no es válida. No se pudo verificar todavía la disponibilidad de `gpt-5.4-mini`/`gpt-5.4-nano`.
- Verificación posterior con `curl.exe`, usando exactamente la clave de la línea 3 de `.env`: **HTTP 200** contra `https://api.openai.com/v1/models`. La prueba anterior con el SDK probablemente tomó una variable `OPENAI_API_KEY` preexistente, porque `load_dotenv()` no sobrescribe el entorno por defecto.

## Fase 4 (avance 2026-12-14)
- Implementado `agente/revisor.py` con `ChatOpenAI`, `gpt-5.4-mini` y salida estructurada. La clave se pasa explícitamente al cliente.
- `agente/tools.py` expone `revisar_trivia`; `almacen/db.py` persiste el veredicto y mueve la trivia a `a_revision` o `rechazada`.
- Adaptada la UI autorizada: SQLite como fuente, lotes de 10, botones `Publicar` / `No publicar`, 8 motivos fijos y comentario para `otro`. Se muestran veredicto del revisor y predicción si existen.
- Validación: `pytest`: **80 pasan**; prueba HTTP: cola devuelve 10 trivias, 8 motivos e índice HTTP 200.
- Prueba real del revisor: la API respondió **429, no credits remaining**. La clave es válida pero falta saldo para completar la llamada.

## Interrupt y checkpointer (avance 2026-12-14)
- `agente/agente.py` configura `interrupt_on` sobre `registrar_trivia`, con decisiones `approve`/`reject`.
- `agente/checkpoint.py` abre `datos/checkpoints.db` mediante `AsyncSqliteSaver`; `agente/generar.py` usa el `lote_id` como `thread_id`.
- Validación: compilación correcta, `AsyncSqliteSaver` abre y `pytest`: **80 pasan**.
- Pendiente: endpoint de la UI para listar la interrupción pendiente y reanudar el hilo con `Command(resume=...)`. La UI actual ya etiqueta trivias guardadas, pero todavía no reanuda un agente pausado.
- Implementado `agente/reanudar.py` y `POST /api/lotes/{lote_id}/reanudar`; la UI tiene un campo para indicar el lote y reanudar el guardado con `approve`.
- Validación adicional: `node --check web/app.js`, compilación Python y `pytest`: **80 pasan**.

## Clasificador (preparación 2026-12-14)
- La línea 5 de `.env` es un comentario (`# TRIVIA_MAX_ARTICULOS`), no una clave.
- Agregado `clasificador/features.py` con rasgos deterministas: longitudes, solapamiento pregunta/evidencia, similitud de distractores, veredictos de código/revisor y deporte.
- Agregados tests unitarios de features. Validación total: **82 tests pasan**.
- Todavía no se puede entrenar: faltan las etiquetas humanas mínimas y nuevas trivias del agente.

## Prueba OpenAI de bajo costo (2026-12-14)
- Se probó `/v1/responses` con `gpt-4.1-mini`, prompt mínimo y `max_output_tokens=16`, usando la clave de `.env` sin imprimirla.
- El request llegó correctamente a OpenAI, pero respondió `insufficient_quota / credit_balance_exhausted`: no quedan créditos para completar llamadas.
- Se agregó `OPENROUTER_API_KEY` (presente en la línea 4 de `.env`) al `.env.example` y soporte opcional en `config.modelo_generador("openrouter")`, usando el endpoint compatible de OpenRouter. El modelo queda configurable con `MODELO_OPENROUTER`; no se activa automáticamente hasta verificar el modelo elegido.
- Verificación del hub: `meta/muse-ember-1.1:free` respondió por OpenRouter; el catálogo lo marca compatible con tools y structured outputs. El flujo ahora permite `PROVEEDOR_GEN` y `PROVEEDOR_RESPALDO` (`gemini`, `groq` u `openrouter`), con defaults `gemini` y `groq` para conservar el SPEC.
- OpenRouter quedó configurado como hub real: `MODELOS_OPENROUTER` define una lista y el cliente envía `route=fallback`, para que OpenRouter intente el siguiente modelo si falla el anterior.
- Prueba real del hub con `curl`: OpenRouter aceptó la lista y `route=fallback`, respondió con `meta/muse-ember-1.1:free` y devolvió respuesta. Se usaron 16 tokens máximos; terminó por límite de salida, no por error de routing.
- Prueba end-to-end del agente con `PROVEEDOR_GEN=openrouter`: ejecutó tools MCP, pausó antes de `registrar_trivia`, se reanudó el mismo `thread_id` con `approve` y guardó una trivia `pendiente` con proveedor `openrouter` y modelo `meta/muse-ember-1.1:free`.
- La cola principal de la UI incluye también `pendiente`, para poder etiquetar trivias cuando el revisor OpenAI no tiene saldo; no se asignan etiquetas automáticamente.
- Se corrigió la orquestación de generación: ante un fallo antes de guardar, recorre proveedores únicos en orden `PROVEEDOR_GEN → PROVEEDOR_RESPALDO → openrouter`; si ya hay registros del lote, detiene el reintento para evitar duplicados.
- Validación después del cambio: compilación correcta y **82 tests pasan**.

## Generar desde la UI (2026-12-16)
- Se encontró la causa del error mostrado por la interfaz: `POST /api/generar` ejecutaba el agente de forma síncrona y cortaba el proceso a los 300 segundos.
- La generación ahora corre en segundo plano; la interfaz consulta el estado y muestra el tiempo transcurrido. Se evita iniciar dos generaciones simultáneas y se amplía el límite máximo a 20 minutos.
- Se agregaron tests para el tiempo límite y para registrar el lote al terminar. Las pruebas específicas pasan; queda correr el suite completo.

## Recuperación tras corte del chat (2026-12-16)
- Al cortar el chat no quedaban procesos activos de generación ni de la UI.
- Habían quedado pendientes cambios locales en la UI, el export SQLite/JSONL y `retomar.md`.
- Se detectó y corrigió el orden del export `datos/trivias.jsonl`: ahora conserva el orden temporal ascendente, mientras la cola de la UI sigue mostrando las trivias más nuevas primero.
- Validación final: `node --check web/app.js` pasa y `pytest` pasa con **84 pruebas**.

## Cambio en la cantidad de trivias por artículo (2026-12-16)
- Se decidió que un artículo puede producir más de una trivia.
- La cantidad depende de la longitud y variedad de hechos verificables; los artículos cortos pueden generar una sola.
- Las nuevas reglas se actualizaron en la skill, el prompt del agente y el prompt del servidor MCP.

## Ajustes de revisión en la UI (2026-12-16)
- “No publicar” ahora abre la selección de motivo; no se aplica un motivo por defecto. El motivo `otro` requiere comentario.
- Las trivias `Rechazada` muestran solo “Volver a revisión humana” y “Eliminar”.
- Al volver a revisión se limpia la etiqueta humana principal para que la trivia vuelva a la cola.
- La vista “Rechazadas por revisor IA” excluye las trivias que ya tienen etiqueta humana, aunque su estado final sea `rechazada`.

## Generación de lotes y cuotas Gemini (2026-12-18)
- El usuario pidió 10–20 trivias para clasificar, luego 50 y luego 70 en total. Se corrió una cadena de lotes de 10 temas (script temporal fuera del repo) que aprueba las pausas HITL solo para guardar como `pendiente`.
- Incidente: la primera corrida reanudó por error un hilo viejo (`lote-regeneracion-20261216-194107-7d58ccc0`) y guardó una trivia rechazada de Sebastián Crismanich en ese lote. No se borró nada.
- Gemini `gemini-3.7-flash` y Groq dieron límite de uso; casi todo salió por OpenRouter. Una corrida la cortó Claude Code por memoria baja del sistema (no fue error del script).
- A pedido del usuario el modelo Gemini por defecto pasa a `gemini-3.5-flash-lite` (verificado en `models.list()` y con una llamada mínima que respondió).
- Cuotas del plan gratis que mostró el usuario (requests/min · tokens/min · requests/día), para ir cambiando de modelo con `MODELO_GEN` cuando uno se agote:

| Modelo | RPM | TPM | RPD |
|---|---|---|---|
| Gemini 3.5 Flash Lite | 15 | 250K | 500 |
| Gemini 3.1 Flash Lite | 15 | 250K | 500 |
| Gemini 2.5 Flash Lite | 10 | 250K | 20 |
| Gemini 3.8 Flash | 5 | 250K | 20 (agotado: 29/20 el 18/12) |
| Gemini 3.6 Flash | 5 | 250K | 20 |
| Gemini 3 Flash | 5 | 250K | 20 |
| Gemini Helium | 5 | 250K | 20 |
| Gemini 4 Hydrogen | 5 | 250K | 20 |
| Gemini 4 Neon, 4 Carbon, 3.1 Pro, 2 Flash, 2 Flash Lite | 0 | 0 | 0 (sin cuota gratis) |

- Orden sugerido para alternar: 3.5 Flash Lite → 3.1 Flash Lite → resto de 20/día. Verificar el id exacto con `models.list()` antes de usar uno (p. ej. `gemini-3.1-flash-lite`).

## Generación por consola: `agente.lotes` (2026-12-18)
- Decisión del usuario: solo consola (no UI) para generar sin depender de Claude y viendo el avance. La cadena temporal hasta 70 sigue corriendo mientras tanto.
- Nuevo `python -m agente.lotes --cantidad N [--tam 10] [--horas H]`: encadena lotes, aprueba las pausas HITL solo para guardar, muestra cada trivia guardada (estado, modelo, motivo) y el total, con hora y tiempo transcurrido. Log en `datos/logs/` (ignorado por git).
- Ante errores de proveedor espera con retroceso exponencial (60 s → 30 min) y sigue. Para con la meta, `--horas`, 2 h sin progreso, `datos/PARAR` o Ctrl+C. `datos/GENERANDO.lock` evita dos corridas simultáneas (no coordina con el botón de la UI).
- `generar.correr` acepta `lote_id` para que el orquestador sepa qué thread reanudar (evita el error de reanudar un lote viejo).
- Validación: `tests/test_lotes.py` (7, modelos falsos, incluye 429 simulado); `pytest`: **109 pasan**. No se hizo todavía una corrida real del comando: queda para el usuario cuando termine la cadena actual.
- Pendiente del SPEC T0: guardar tokens/duración/reintentos por trivia (migración) y respetar `Retry-After`.
- Cadena temporal terminada: **74 trivias guardadas** desde `lote-20261218-223618` (37 `pendiente`, 26 `a_revision`, 11 `rechazada`); 48 con `gemini-3.5-flash-lite` y 26 con `gemini-3.7-flash`. Se versionan los artículos nuevos de `datos/articulos/` y el export `datos/trivias.jsonl`.

## Disciplinas para buscar en Wikipedia (2026-12-18)
- El usuario pasó una lista de disciplinas (114 activas, 34 inactivas) para que el agente pueda buscar info en Wikipedia sobre ellas. Guardada tal cual en `datos/disciplinas.csv` (`disciplina,estado`).
- Todavía **no** se integró a la generación: `datos/temas.csv` sigue igual (130 temas puntuales: deportistas, torneos, selecciones, clubes). Varias entradas no son deportes con artículo propio (p. ej. Cerámica, Teatro, Colonia de Vacaciones, Funcional) y otras no coinciden con el título de Wikipedia (p. ej. "Hockey s/ Césped" → "Hockey sobre césped"). Falta decidir con el usuario cómo usarlas.

## Preguntas de reglamento y técnica (2026-12-19)
- El usuario notó que no hay preguntas de reglas/técnica (altura del aro, medidas del arco, 5 faltas en básquet). Causa: los 130 temas son personas, clubes, torneos y selecciones; el agente nunca lee el artículo de un deporte.
- Decisiones del usuario: (1) sumar disciplinas con artículo en Wikipedia como temas de tipo `disciplina` (opción c: también temas puntuales nuevos); todas, activas e inactivas; descartar las que no tengan artículo. (2) agregar la regla de reglamento/técnica **sin quitar** las de historia. (3) si Wikipedia no lo dice, no se pregunta.
- Hecho: `almacen/db.py` acepta tipo `disciplina` con migración idempotente que conserva ids (test nuevo); `references/reglas.md` regla 3 ter; `generar.py` pasa el tipo de cada tema al agente. `pytest`: 110 pasan.
- En curso: pasada por el MCP de las 148 disciplinas para elegir títulos exactos.
- Pasada por el MCP terminada (148 disciplinas, búsquedas "<disciplina>" y "<disciplina> Argentina", más búsquedas de reglas: "Reglas del fútbol", "Falta personal", "Portería (fútbol)", "Fuera de juego", "Cancha de tenis", "Líbero (voleibol)").
- `datos/disciplinas.csv` ahora tiene `decision` (114 sumadas, 34 descartadas), `deporte`, `articulos` y `motivo`. Criterio de descarte: sin artículo, ambiguo o no deportivo (danzas, teatro, cerámica, colonia, etc.); se conservaron fitness (yoga, pilates, zumba, CrossFit).
- `datos/temas.csv`: +155 temas (137 `disciplina` con títulos exactos de Wikipedia, 18 puntuales argentinos: selecciones, torneos y deportistas), prioridad 2. Total 285. Probado sobre una copia de la base: migración ok, 190 trivias intactas, sin errores de FK. La base real se migra sola en la próxima conexión.
- Con los pesos actuales un lote de 10 sale con ~6 disciplinas y ~4 temas puntuales.

## Revisión del SPEC y push (2026-12-19)
- `docs/SPEC_etapa_final.md` actualizado (estado de datos, cambios de alcance, avance de T0, problema de procedencia agregado a T2 sin implementar). Por decisión del usuario queda **solo local**: se ignoran `docs/SPEC_etapa_final.md` y `docs/fuentes_datina.md`; `SPEC_respuesta_profesor.md` (vacío) se borró.
- Pendiente T2: la procedencia guardada es la del proveedor que reanuda, no la del que generó (120/123 atribuidas a Gemini). Los registros existentes no son confiables en ese campo.
- Clasificador: ~94 % "publicar" en el agente. Se acordó no forzar negativos, etiquetar con criterio "¿la publicaría tal cual?", y presentar el clasificador como exploratorio; el resultado principal es la tasa de publicables del pipeline.
- Búsqueda de claves en el historial (patrones de Gemini, Groq, OpenRouter, OpenAI, sin imprimir valores): sin claves. Las 2 coincidencias del patrón `sk-` eran una URL dentro de `narwhals` en un `.venv` que se versionó por error en el pasado (`69e86c5`) y luego se quitó. `.env`, `venv`, `.venv` y las bases están ignorados; nunca se versionó `.env` ni un `.db`.

## Pendientes para el front de la trivia (2026-12-19, anotado a pedido del usuario)
- Fuente por trivia: el agente guarda `url`, `revision_id`, `archivo` y `evidencia` (142/142). Versión exacta: `https://es.wikipedia.org/w/index.php?oldid=<revision_id>`. El baseline no tiene `revision_id`.
- Deporte: `deporte` está completo en el agente (sale del tema, coincide siempre); vacío en el baseline. `subtema` y `categoria` son inconsistentes (los escribe el LLM): no usarlos en el front.
- Pendientes (no empezados):
  1. Catálogo cerrado de deportes (id fijo + nombre visible) para unificar variantes (básquet/básquetbol, hockey…).
  2. Completar `deporte` del baseline en la base a partir de `subtema`/artículo, sin tocar `datos/resultados_trivia.json`; marcar las dudosas para revisión.
  3. Campo nuevo `tipo_pregunta` (`historia` | `reglamento`) completado por el agente; las viejas como `historia`. Migración idempotente.
  4. Link "Ver fuente" (versión exacta) en las tarjetas de la UI de revisión.
- Aplicar 2 y 3 sin chocar con corridas de `agente.lotes` en curso.

## Temas agotados (2026-12-19)
- `python -m agente.lotes --cantidad 100 --horas 2` cortó enseguida con "No quedan temas sin usar": los 285 temas de `datos/temas.csv` ya tienen al menos una trivia del agente (323 trivias del agente en total; la corrida anterior llegó a 181/200 y cortó por lo mismo).
- `agente.lotes` ahora toma ese caso como fin normal (mensaje "…: paro.", resumen y export), sin reintentos. Test `test_para_limpio_si_no_quedan_temas`.
- Pendiente decidir con el usuario: sumar temas nuevos o permitir repetir temas.

## Error del revisor más claro en la UI (2026-12-19)
- El revisor (OpenRouter `meta/muse-ember-1.1:free` con fallback, luego Groq `openai/gpt-oss-120b`) se quedó sin cuota diaria en ambos.
- Antes la UI mostraba "fallaron todos los proveedores del revisor". Ahora `agente/revisor.py` (`ProveedoresAgotados`, `describir_error`) explica la falla de cada proveedor y cuándo reintentar, y `/api/revisar` informa cuántas alcanzó a revisar (exporta el jsonl si hubo) y devuelve 503. El front recarga si hubo revisadas.
- Pendiente decisión del usuario: ¿sumar Gemini como tercer proveedor del revisor? (mismo modelo que genera, pierde independencia).

## Duplicados semánticos y escala (2026-12-19, sin codear todavía)
- Respuesta del profesor (notas_tp_b7.md §2.4): preguntó para qué sirve la base; sugerimos FTS5/vectores para similares y calibración con rechazadas.
- Decisiones del usuario: 1) FTS5 para traer candidatas + regla de "mismo hecho" por código + pasar al agente las preguntas ya guardadas del tema; vectores (sqlite-vec) solo si se escapan muchas paráfrasis. 2) Sí pasar también rechazadas con motivo (calibración). 3) Si la regla marca "mismo hecho": rechazo directo. 4) Sin tope fijo de trivias por tema: depende del artículo (ya lo había dicho). 5) Temas nuevos: proponer lista primero.
- Medido hoy: listar_trivias 41 µs/fila; SequenceMatcher 471 µs/comparación (con 100k guardadas: ~47 s por trivia solo en dedup + ~4 s de carga); checkpoints.db 70 MB con 79 hilos (~0,9 MB por lote); jsonl ~1,8 KB por trivia; artículos ~25 KB c/u (292 = 7,4 MB).
- Usuario pidió analizar qué pasa con 100 mil trivias. Análisis entregado en el chat; "aún no codear".
- 2026-12-19 (cont.): usuario aprueba recorte "FTS5 + consultas SQL + índices" ahora; NO limpiar checkpoints; NO medir consultas por trivia. Quiere que el diseño sea escalable; piensa resolver la cuota con API paga. Pidió seguir analizando sin codear: análisis de arquitectura (trivias.db ya es la base; jsonl es solo export; propuesta de tabla articulos, temas con estado/reserva, workers en paralelo, versionado de muestra, Postgres si hay escritores concurrentes o front público) entregado en el chat.
- 2026-12-19 (cont.): respuestas: 1) el front será una app; por ahora, para el TP, la usa solo el usuario. 2) Versionar solo una foto del dataset: más adelante, no ahora. 3) Proveedor pago: a definir. 4) El análisis va al SPEC y como próximos pasos del informe → agregado a `docs/SPEC_etapa_final.md` (local, ignorado): tarea T0b (temas que se repiten hasta agotarse, FTS5, regla de mismo hecho con rechazo directo, SQL e índices, calibración con rechazadas; absorbe T4), sección 5 "Escalabilidad" y punto en T7 para el informe.
- 2026-12-19 (cont.): propuesta de 113 temas nuevos verificados con el MCP (26 disciplina/reglamento, 47 deportistas, 18 clubes, 19 torneos, 3 selecciones), en el scratchpad `temas_propuestos.csv`, esperando aprobación del usuario antes de sumarlos a `datos/temas.csv`. Descartados: sin artículo, desambiguación, otro significado (Melé = combate, Tie Break = banda, Club Bolívar = boliviano) o ya existentes.

## T0b implementado (2026-12-19)
- Usuario: "1-ok" (sumar los 113 temas → `temas.csv` = 398) y "vamos por T0b".
- Hecho: estado activo/agotado de temas + `lote_temas` + `db.cerrar_lote` (en `agente.lotes`, solo lotes completos) + tool `informar_tema_agotado`; elección ponderada 1/(1+trivias) sin agotados; pedido con hechos ya usados (≤15/tema) y rechazos recientes (≤8); FTS5 con triggers y `db.buscar_parecidas`; regla `buscar_mismo_hecho` (rechazo directo, `hecho_nuevo` en veredicto_codigo); índices; consultas SQL en agente, lotes, regenerar y /api/revisar. 133 tests pasan.
- Probado en copia de la base real: 0,04 s de migración; 2,3 ms por búsqueda; 8 pares duplicados ya existentes detectados (todos reales; quedan en la base, no se borra nada). Un falso positivo con umbral 50 % (Boca vs Independiente, 1905) → umbral 60 % y "año" excluido.
- Falta: UI `/api/trivias` sigue cargando todo (va con el front); corrida real de `agente.lotes` (la base real se migra sola al conectar).

## Primera corrida real con T0b y cierre del día (2026-12-19)
- El usuario corrió `agente.lotes` con T0b: 10 lotes (`lote-20261219-185615` a `lote-20261219-194717`), **101 trivias nuevas** (75 `pendiente`, 12 `a_revision`, 14 `rechazada`). Totales en la base: 255 pendiente, 106 a_revision, 77 aprobada, 53 rechazada.
- Rechazos nuevos: la mayoría por "la evidencia no aparece textual"; 1 por la regla de **mismo hecho** (carreras de senderos) y 2 por duplicado textual (AMRAP de CrossFit, aro de básquet). La regla funciona en real.
- **Temas agotados: 21** (377 activos). A revisar mañana, porque parece demasiado rápido: un tema se agota con **un solo lote** en el que no sacó trivia válida. Entre ellos hay artículos grandes (Juan Martín del Potro, Miguel Najdorf, Atenas 2004, Béisbol) que seguramente dan para más. Posibles ajustes, a decidir con el usuario (sin codear todavía): a) agotar recién después de 2 lotes seguidos sin trivia válida; b) no contar como fallo los rechazos por "evidencia no textual" (es error del modelo, no falta de hechos); c) reactivar a mano los 21 o algunos.
- Commit del export `datos/trivias.jsonl` con estas 101 trivias.
- Sigue sin versionar: copias en `datos/articulos/` creadas al verificar temas con el MCP y en la corrida (415 en disco, 292 versionadas). Decidir: versionar las de la corrida y borrar las de la verificación (`git clean` lo bloqueó el modo automático).

### Para mañana
1. Decidir la regla de agotado (opciones a/b/c de arriba) y reactivar si corresponde.
2. Decidir qué hacer con las copias sin versionar de `datos/articulos/`.
3. Etiquetar en la UI las 255 pendientes (incluye los 8 pares duplicados viejos que detectó la regla).
4. Pendientes abiertos: ¿Gemini como 3er proveedor del revisor?; `/api/trivias` a SQL (con el front); pendientes del front (catálogo de deportes, deporte del baseline, `tipo_pregunta`, "Ver fuente"); SPEC T0, T1, T2, T3, T5, T6 (preregistro antes del 21) y T7 (informe con "Escalabilidad y próximos pasos").
5. Push: los commits desde `cc4bd34` no están subidos; solo con autorización.

## Corrida del 2026-12-20
- `agente.lotes` (meta 200): 22 lotes con trivias entre 14:08 y 16:58 UTC, **191 trivias nuevas** (115 `a_revision`, 43 `pendiente`, 33 `rechazada`). El log marcó 179/200 al final.
- Después se cortó por cuota: el revisor (OpenRouter → Groq) se agotó primero (los últimos 3 lotes quedaron sin revisar: 75 trivias sin `proveedor_rev`) y luego también la generación (`RuntimeError`). 6 lotes seguidos vacíos; el script espera 1800 s entre intentos.
- Rechazos: 19/33 por "evidencia no textual"; la regla de mismo hecho y el dedup textual siguen atajando repeticiones.
- **Temas agotados: 94** (304 activos). De esos, 18 con 0 trivias válidas, 70 con 1–2, 6 con 3+. Confirma que la regla de agotado es muy agresiva → decidir opciones a/b/c.
- Totales en la base: 298 pendiente, 221 a_revision, 77 aprobada, 86 rechazada.

## Regla de agotado nueva (2026-12-20)
- Decisiones del usuario: 1) aplicar b + a y reactivar; 2) revisar las 75 sin revisor más adelante (no ahora); 3) no sumar Gemini ni proveedor pago al revisor.
- `db.cerrar_lote`: un tema se agota recién con **2 fallos seguidos** (`LOTES_PARA_AGOTAR`). No cuentan los lotes vacíos ni los temas que tuvieron un rechazo solo por "evidencia no textual" (neutros); un lote con trivia válida corta la racha. Lo que marca el agente con `informar_tema_agotado` no cambia.
- `db.reevaluar_agotados`: aplicado a la base real (backup previo en el scratchpad): 78 reactivados, 1 sigue agotado (José María López), 15 siguen agotados por el agente. Temas: 382 activos, 16 agotados. 4 tests nuevos, 136 pasan.
- Observado: en lotes cortados a mitad por cuota (2–4 trivias), los temas que el agente nunca llegó a intentar contaban como fallo; con la regla de 2 seguidos esto se atenúa pero no se elimina.

## Script de revisión automática (2026-12-20)
- Pedido del usuario: revisar sin tener que apretar el botón de la UI cada vez que se corta.
- Nuevo `python -m agente.revisar [--limite N] [--horas H] [--seguir] [--margen 15]`: revisa las `pendiente` del agente (más viejas primero) con el artículo local (`archivo`). Si se agota la cuota de todos los proveedores **espera y sigue** (1 h si el límite es diario; si no, 1→30 min). Si falla una trivia puntual la saltea tras 2 intentos. No toca trivias de menos de 15 min (para no chocar con `agente.lotes`). Exporta el jsonl cada 10. Se para con `datos/PARAR_REVISION`, Ctrl+C, `--limite` o `--horas`. Log en `datos/logs/revisar-*.log`.
- 5 tests nuevos (141 pasan). Probado en real con `--limite 2`: 2 revisadas (a_revision), quedan 296 pendientes.
- Bug visto en la UI (`/api/revisar` en `scripts/revisar_trivias.py`): busca el artículo con `fuente_titulo`/`fuente_revid`, campos que las trivias del agente no tienen → le pasa al revisor solo la evidencia en lugar del artículo. Sin corregir; consultar al usuario.

## Botón de la UI arreglado y re-revisión de las revisadas por la UI (2026-12-20)
- Usuario: "1-ok arreglalo. 2-ok, pero no usar Groq aún".
- `/api/revisar` ahora lee el artículo con `agente.tools.leer_articulo(archivo)`; si la trivia no tiene artículo la saltea (`detalle.sin_articulo`). Test de punta a punta con servidor HTTP real.
- `revisor.revisar_trivia_con_metadatos(..., proveedores=None)`; `agente.revisar` suma `--sin-groq` (solo OpenRouter) e `--ids archivo.json` (vuelve a revisar aunque tengan veredicto; la etiqueta humana no se toca). 143 tests pasan.
- Identificadas por historial de git de `trivias.jsonl` (estaban `pendiente` sin revisor en algún export y hoy tienen veredicto): **51 trivias**, todas Groq, de los lotes del 19/12 01:06–05:19; 50 con etiqueta humana (47 publicar, 3 no). Lista: `datos/rerevisar_ui_ids.json`; veredictos viejos: `datos/rerevisar_ui_veredictos_previos.json`.
- Probado con 1: OpenRouter sin cupo diario hasta 21:00 (Argentina); el script esperó. Falta correr: `python -m agente.revisar --ids datos/rerevisar_ui_ids.json --sin-groq`.
- Para el informe: al comparar revisor vs humano, estas 51 tenían un veredicto hecho solo con la evidencia.
