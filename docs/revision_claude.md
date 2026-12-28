# Control de calidad de las trivias (Claude Code, 2026-12-28)

Pedido del usuario: revisar todas las preguntas y pasar las mal hechas a «rechazadas por IA», porque van a una app.

## Qué se hizo

- Se leyeron las 710 trivias del agente que seguían activas: las que faltaban etiquetar y las marcadas «Publicar».
- Se sacaron **174**: 65 de la cola y 109 que ya estaban marcadas «Publicar».
- El juego pasó de 410 a 301 preguntas y en la cola quedan 235.
- Se guardan en `revision_calidad` (proveedor `anthropic`, modelo `claude-sonnet-5-6`). No se pisó el veredicto del revisor original ni ninguna etiqueta.
- Se deshacen una por una desde el panel: «Rechazadas por revisor IA» → «Deshacer el rechazo».

## Contraste de los datos falsos

La primera lectura fue con lo que sabe el modelo. Después se contrastaron los 5 con las copias de los artículos: Queensberry
(el artículo de Boxeo dice 1889 en una parte y 1867 en otra), el primer oro argentino (otro artículo dice polo, 1924), el UTMB
(otra trivia de la base dice 171 km), y Yamakasi y Escandinavia (se ven en la misma frase).

## Límites

- Es el juicio de un solo modelo, sin segunda lectura. Se leyó pregunta, opciones y evidencia, no el artículo completo.
- No se buscó nada en Wikipedia en vivo: solo en las copias guardadas al generar.
- Se le pasaron problemas: las reglas de código agregadas después encontraron 1 más que seguía activa (incluida en el total). Puede haber otros, y en algunas de redacción el criterio es discutible.
- Las sacadas de la cola ya no se van a etiquetar a mano: lo que la persona etiquete desde ahora queda filtrado por este control.

## Por motivo

| Motivo | Cantidad |
|---|---|
| redacción | 58 |
| duplicada | 37 |
| mal planteada | 18 |
| respuesta en la pregunta | 12 |
| obvia | 11 |
| incompleta | 9 |
| respuesta deducible | 8 |
| opciones confusas | 7 |
| dato falso | 5 |
| opciones absurdas | 5 |
| dato dudoso | 2 |
| dato que cambia | 1 |
| dos respuestas posibles | 1 |

## Lista

Para verlas en el panel, pegar el id en el buscador.

| Motivo | Tema | Id | Detalle | Estaba «Publicar» |
|---|---|---|---|---|
| dato dudoso | Muerte súbita (deporte) | `1938c6c93b30` | llama «muerte súbita» al gol de plata, que no lo es |  |
| dato dudoso | Santos Benigno Laciar | `1225cd39a922` | tres Olimpia de Oro seguidos: es un premio anual para todos los deportes |  |
| dato falso | Boxeo | `0fb68dd3de86` | las reglas de Queensberry son de 1867, no de 1889 (error tomado del artículo) | sí |
| dato falso | Carrera de senderos | `eeaa81477094` | el Ultra Trail du Mont Blanc ronda los 170 km, no 300 (error tomado del artículo) | sí |
| dato falso | Natación en Argentina | `5241b22967ad` | la primera medalla de oro olímpica argentina fue en polo, París 1924, no en 1928 |  |
| dato falso | Orientación (deporte) | `685bd4416c1e` | Escandinavia no es un país | sí |
| dato falso | Parkour | `7775cb010fc5` | los Yamakasi eran el grupo de David Belle, no de Raymond Belle | sí |
| dato que cambia | Vehículo de seguridad | `df546599d89b` | «quién ejerce hoy» como piloto del auto de seguridad |  |
| dos respuestas posibles | Club Atlético Independiente | `b768f518b973` | el club se formó en 1904 y la fecha oficial es 1905; las dos están entre las opciones |  |
| duplicada | Asociación del Fútbol Argentino | `eb02e45569f4` | mismo dato que la fundación de la AFA en 1893 (f3698d) | sí |
| duplicada | Baile en barra | `e67c60d658e6` | mismo dato que la federación de baile en barra (cec953) | sí |
| duplicada | Baloncesto | `e37cf044a43f` | misma pregunta que la altura del aro (37c0a4) |  |
| duplicada | Baloncesto en Argentina | `c9d57e452a19` | misma pregunta que la final de 1950 (d83493) | sí |
| duplicada | Billar | `37d4ef60a77a` | misma pregunta sobre la bola negra del snooker (bfd6cd) |  |
| duplicada | Billar | `d419f868610f` | misma pregunta sobre la bola negra del snooker (bfd6cd) |  |
| duplicada | Billar | `e73cc89691e6` | misma pregunta sobre la bola negra del snooker (bfd6cd) |  |
| duplicada | Cecilia Carranza Saroli | `f4fa7b9cfa71` | mismo dato que la dupla Lange–Carranza (b799ad) | sí |
| duplicada | Delfo Cabrera | `6aab233ca28b` | misma pregunta que la sede de los Panamericanos 1951 (b2c304) | sí |
| duplicada | Esquí | `90b40f23e312` | misma pregunta que el esquí más antiguo (94628c) | sí |
| duplicada | Facundo Campazzo | `10c7a3c6165a` | mismo dato que el contrato de Campazzo con Denver (8ef26c) | sí |
| duplicada | Felipe Contepomi | `b5ec80b5fec8` | mismo dato que el ingreso de Contepomi (a983c5) | sí |
| duplicada | Gastón Gaudio | `e6c2c322b16d` | mismo dato que la final de Roland Garros 2004 (6a76f7) | sí |
| duplicada | Gastón Gaudio | `eae1e38a8ba3` | mismo dato que la final de Roland Garros 2004 (6a76f7) |  |
| duplicada | Hugo Conte | `49b8474991a4` | mismo dato que el bronce de vóley en Seúl 1988 (5baa50) | sí |
| duplicada | José Froilán González | `e7432f66c726` | mismo dato que la primera victoria de González (8cf0b6) | sí |
| duplicada | Juan Curuchet | `0721d2fcffd6` | mismo dato que la dupla Curuchet–Pérez (260f10) | sí |
| duplicada | Juan Curuchet | `7c734f1e4d7b` | mismo dato que la dupla Curuchet–Pérez (260f10) | sí |
| duplicada | Judo | `2e8017c24068` | misma pregunta que el año del judo (3a19ec) | sí |
| duplicada | Kick boxing | `eff75d7ae00f` | mismo dato que la Sanda (00efc4) | sí |
| duplicada | Luis Scola | `089769468f73` | mismo dato que Scola en Olimpia Milano (04fbaa) | sí |
| duplicada | Muerte súbita (deporte) | `6d1e67af68c2` | mismo dato que el año del gol de oro (2bc26e) | sí |
| duplicada | Orientación (deporte) | `144ad7c16793` | misma pregunta que los controles de orientación (ad2247) |  |
| duplicada | Parkour | `dcb43ef74af0` | mismo dato que traceuse (94bd62) |  |
| duplicada | Reglas del fútbol | `62777547a0e2` | misma pregunta que la distancia del punto penal (d41f9f) |  |
| duplicada | Roberto De Vicenzo | `6009496924e4` | mismo dato que De Vicenzo en 1967 (6cd4a5) | sí |
| duplicada | Rugby | `a8aba406e673` | misma pregunta que el valor del try (2fc64c) |  |
| duplicada | Selección de básquetbol de Argentina | `2641b6a7552e` | misma pregunta que el campeón de 1950 (a46dff) |  |
| duplicada | Selección de básquetbol de Argentina | `4675b52983bb` | mismo dato que el campeón de 1950 (a46dff) |  |
| duplicada | Selección de básquetbol de Argentina | `d8349388f5d8` | mismo dato que la final de 1950 (a46dff) |  |
| duplicada | Selección de fútbol de Argentina | `366c12b37b14` | mismo dato que el primer partido contra Uruguay (bef233) | sí |
| duplicada | Selección de rugby de Argentina | `f133d2460be7` | mismo dato que el tercer puesto en 2007 (f44f54) | sí |
| duplicada | Sofía Gómez Villafañe | `9715e9442407` | mismo dato que la medalla de Gómez Villafañe (5701a1) | sí |
| duplicada | SuperLiga Femenina de Básquet de Argentina | `df5dcffa6583` | misma pregunta que quién organizaba la SuperLiga (e4ac01) | sí |
| duplicada | Surf | `17c56dd526f5` | misma pregunta que el funboard (8d459d) |  |
| duplicada | Tenis de mesa adaptado | `db658d4585d2` | misma pregunta que la clase 11 (84f4c6) | sí |
| duplicada | Tenis en Argentina | `39fd15e33224` | mismo dato que la final de Roland Garros 2004 (6a76f7) | sí |
| incompleta | Agencia de Deporte Nacional (Argentina) | `0b811a727b31` | dice «del país» sin decir cuál | sí |
| incompleta | Bochas | `0c2bbc28815a` | «las bochas… utilizadas en este deporte», sin decir cuál | sí |
| incompleta | Diego Maradona | `32a3615eae32` | no dice de quién habla |  |
| incompleta | Esgrima | `612ece86f5a3` | no dice que habla de esgrima | sí |
| incompleta | Horacio Llorens | `c9b91ec7f6b2` | no dice qué deporte hace y es un deportista español sin relación con Argentina |  |
| incompleta | Luciana Aymar | `0446184e5422` | no dice que habla de hockey | sí |
| incompleta | Santiago Muñiz (surfista argentino) | `ed179f28b89e` | no dice de qué deporte habla | sí |
| incompleta | Selección de béisbol de Argentina | `b4b602c692e7` | no dice qué torneo ni de qué año | sí |
| incompleta | Selección femenina de hockey sobre patines de Argentina | `53bdd2e0788e` | «la confederación», sin decir cuál | sí |
| mal planteada | Argentina en los Juegos Olímpicos | `d52dac2f9af7` | «según el artículo»: el jugador no ve ningún artículo | sí |
| mal planteada | Bádminton | `93d08dcb7b19` | «según el artículo»: el jugador no ve ningún artículo | sí |
| mal planteada | Copa Intercontinental | `2fd3c9b78a38` | pide una asociación y la respuesta es un país | sí |
| mal planteada | Jūjutsu | `bae81b5b776f` | «técnicas… destinadas al control y desplazamiento sobre las rodillas» no se entiende | sí |
| mal planteada | Liga Nacional de Básquet | `92043395fe62` | pide quiénes «se mencionan»: es una lista tomada del texto | sí |
| mal planteada | Ministerio de Turismo y Deportes (Argentina) | `a9bb6c4b5490` | pide mes y año y la respuesta es solo el año | sí |
| mal planteada | Nicolás Laprovíttola | `163c74e60dd5` | pide qué récord batió y las opciones son números sueltos | sí |
| mal planteada | Oscar Alfredo Gálvez | `2c377d8f906d` | enunciado incomprensible («en qué edición de las 500 Millas o en qué categoría…») | sí |
| mal planteada | Pole position | `89b3f4fe4a12` | pide el nombre de Q1-Q3 y la respuesta es una descripción | sí |
| mal planteada | Selección masculina de fútbol para ciegos de Argentina | `ae5a9eb5576b` | pregunta «cómo» y las opciones dicen «cuándo» | sí |
| mal planteada | Senderismo en Argentina | `5cbcd3b8a41a` | «según el artículo»: el jugador no ve ningún artículo | sí |
| mal planteada | Senderismo en Argentina | `afc75d8a1de3` | «el ascenso mencionado entre los circuitos»: no se entiende y hay varios ascensos en Río Negro |  |
| mal planteada | Slam dunk | `5d42ad3cb85d` | «tiro de slam dunk» | sí |
| mal planteada | SuperLiga Femenina de Básquet de Argentina | `baee7e538e35` | no se entiende qué torneo pide | sí |
| mal planteada | Tenis en Argentina | `80f18f2c5a0a` | «según el artículo»: el jugador no ve ningún artículo | sí |
| mal planteada | Tiro deportivo | `255971bb373d` | dos preguntas en una | sí |
| mal planteada | Ultra trail | `d88f37b15948` | pide el nombre de la subcategoría y la respuesta es la distancia |  |
| mal planteada | Yoga | `05986b3331c9` | pide el nombre de las ocho etapas y la respuesta es el nombre del sistema |  |
| obvia | Capoeira | `7f309aac3999` | patrimonio inmaterial: la Unesco | sí |
| obvia | Deportes electrónicos | `69cd6012f612` | competiciones de videojuegos: «deportes electrónicos» |  |
| obvia | Facundo Conte | `cbe4b6d1b21a` | selección de Conte: es la de Argentina |  |
| obvia | Fútbol | `83cea6c20464` | organismo rector del fútbol: la FIFA | sí |
| obvia | Fútbol sala | `126325d67e29` | fútbol sala: «futsal» | sí |
| obvia | Judo | `8f8a96c8dd3f` | los que hacen judo, «judocas» |  |
| obvia | Pablo Prigioni | `f4467d8a8ec4` | Prigioni ganó con la selección de Argentina |  |
| obvia | Selección de fútbol playa de Argentina | `187bc7c85527` | selección de fútbol playa: la controla la AFA |  |
| obvia | Selección de polo de Argentina | `251083819ac8` | selección de polo de Argentina: «Asociación Argentina de Polo» |  |
| obvia | Senderismo | `e464502537be` | las opciones incorrectas se descartan solas |  |
| obvia | Tela acrobática | `44f0dd4a85e4` | tela acrobática: ejercicios aéreos |  |
| opciones absurdas | Baile deportivo | `4342ac6a68ba` | las otras opciones son de salsa, fútbol y gimnasia | sí |
| opciones absurdas | Clásicos del fútbol argentino | `1e48335a0ba4` | una opción es una fecha de 2026 para un partido de 1907 | sí |
| opciones absurdas | Karting | `397827dd8d60` | inventor del kart en 1956 entre Senna y Schumacher |  |
| opciones absurdas | Pascual Pérez | `61196fdca273` | Pekín 2008 para un boxeador de los años 50 | sí |
| opciones absurdas | Rally Dakar | `bee20658f9f5` | las otras opciones no son pilotos franceses | sí |
| opciones confusas | Esgrima | `c6c16c8711f3` | pide el peso máximo y las opciones son «menor a» / «exactamente» |  |
| opciones confusas | Estadio Gigante de Arroyito | `62e9cfdec7f1` | dos opciones son el mismo club (Newell's) | sí |
| opciones confusas | Gimnasia rítmica | `fbac91a682b2` | dos opciones casi iguales |  |
| opciones confusas | Racing Club | `2233976a56b4` | las cuatro opciones son días seguidos de marzo de 1903 | sí |
| opciones confusas | Selección de waterpolo de Argentina | `e23d4442d787` | pide la medalla y una opción es «cuarto puesto» | sí |
| opciones confusas | Selección femenina de balonmano playa de Argentina | `94420a7ca579` | pide la medalla y una opción es «cuarto puesto» | sí |
| opciones confusas | Selección masculina de rugby 7 de Argentina | `c67ef602e618` | pide la medalla y una opción es «cuarto puesto» | sí |
| redacción | Acuatlón | `023487bd961c` | pide el orden de los eventos según la ITU con opciones casi iguales | sí |
| redacción | Adolfo Cambiaso | `7d05b62d9d90` | «cuántos títulos comparte»: no dice con quién | sí |
| redacción | Alexis Mac Allister | `78dfe13c9b21` | «en qué club se produjo el fichaje» | sí |
| redacción | Ana Gallay | `475c0ae52297` | «qué metal» y una opción es «cuarto puesto» | sí |
| redacción | Argentina en los Juegos Paralímpicos | `21cc7786212b` | «debutó la participación» | sí |
| redacción | Automodelismo | `df959995c4fd` | «cuáles son considerados los modelos» en vez de «qué escala» | sí |
| redacción | Balonmano playa | `a3ac498d0a45` | «cuántos jugadores por equipo componen un conjunto» repite |  |
| redacción | Belén Casetta | `8bedf77808f7` | «especialidad… especializada» | sí |
| redacción | Billar | `c3451a4b67cb` | «según la descripción histórica del billar» sobra y confunde; además es una leyenda |  |
| redacción | Bochas adaptadas | `ada3bba8e179` | «se estrenó las bochas» |  |
| redacción | Béisbol | `ab8468afd750` | «episodios o innings»: son entradas |  |
| redacción | Campeonato Argentino de Clubes | `cfeb5b3e9f91` | «cuál club» en vez de «qué club» | sí |
| redacción | Club Atlético Banfield | `a814cda59d18` | «esa ciudad» sin haber nombrado ninguna | sí |
| redacción | Club Atlético de San Isidro | `8e49b39db405` | «cómo se denominan los colores» en vez de «qué colores eligió» | sí |
| redacción | Copa Davis 2016 | `688ef97dec63` | «selección… campeón» | sí |
| redacción | César Menotti | `74d952e09637` | «campeón del mundo la selección» | sí |
| redacción | Deporte | `c89dfe71ebb8` | «asociación internacional de federaciones internacionales» repite; SportAccord ya no existe como tal | sí |
| redacción | Deporte adaptado | `63cc75be8a4a` | «personas con defectos de audición»: debería decir personas sordas |  |
| redacción | Deporte adaptado | `6e0693d92de7` | «personas con defectos de audición»: debería decir personas sordas |  |
| redacción | Enduro | `e7e04dea439a` | «según los registros de su práctica deportiva» | sí |
| redacción | Escalada | `cdc922bc8da9` | «desde qué edición incorporaron»: es «en qué edición» |  |
| redacción | Esquí | `4376bab19872` | sobra «donde se utilizó equipo nórdico de esquí» |  |
| redacción | Facundo Campazzo | `251a41507c1b` | «se formó y milita»: no se formó en el Real Madrid | sí |
| redacción | Felipe Contepomi | `a983c595a4ca` | «al World Rugby Salón de la Fama» | sí |
| redacción | Fútbol-tenis | `ef5c0b57f372` | «altura máxima admisible de desviación» | sí |
| redacción | Gabriel Deck | `4ead48897ef9` | «Copa del Mundial» |  |
| redacción | Gimnasia acuática | `e2519c6e1386` | «más adecuado recomendado» repite |  |
| redacción | Historia del deporte en Argentina | `3d9302dc0341` | frase mal armada («reglado con un reglamento de carreras de Corrientes») | sí |
| redacción | Hugo Conte | `62dafd5ff333` | «Voleyball» | sí |
| redacción | Hugo Porta | `f3e620039706` | «en el rugby de campeonatos de 1.ª división» | sí |
| redacción | Héctor Campana | `1a32014e917a` | «anotó… para ostentar el récord» |  |
| redacción | Jorge Fernando Castro | `702495b927bb` | «denominó a su golpe ganador en el noveno asalto»: no dice que fue boxeo | sí |
| redacción | Juan Martín Coggi | `5d267def028b` | «premio y distinción» repite |  |
| redacción | Judo | `ea015175b656` | «a partir de qué año se convirtió»: es «en qué año» |  |
| redacción | Lionel Messi | `64d3da06c651` | «hasta qué año se retiró» |  |
| redacción | Marcelo Bielsa | `0a08b6aa08fa` | «campeón olímpico la selección» | sí |
| redacción | María Belén Pérez Maurice | `d0a45df24d88` | «comenzó compitiendo inicialmente» repite |  |
| redacción | Monopatinaje | `8809e8ae5d20` | falta «En»: «¿En qué fecha aprobó…?» | sí |
| redacción | Muay thai | `0dd13c8d0ee3` | «por qué denominativo es conocido» |  |
| redacción | Natación (deporte) | `c2e2bc470fbf` | «mínima exigida que debe tener» | sí |
| redacción | Natación en Argentina | `7ed7d0c3d65d` | «primera mujer y atleta olímpica… en participar en unos Juegos» | sí |
| redacción | Pablo Prigioni | `6a4f54bf3699` | «qué récord ostenta en un partido… desde la final» | sí |
| redacción | Patinaje artístico sobre ruedas | `e67a65169531` | «récord de títulos con 16 títulos» | sí |
| redacción | Portería (fútbol) | `1864922172d5` | profundidad de portería: el artículo trae el texto roto («debe debe»); no es una medida reglamentaria | sí |
| redacción | Primera División de Argentina | `bbc9b92077fc` | «cuál es la fecha exacta en la que se disputó el primer partido… en el Buenos Aires Cricket Club» está bien fechado pero enredado | sí |
| redacción | Rabona | `2fbe5f666d07` | «convirtió una rabona»: es un gol de rabona |  |
| redacción | Rugby 7 | `e8963fa25fbb` | frase mal armada («creador… en 1883 como un evento») | sí |
| redacción | Santiago Lange | `108a070a8647` | «cuántos medallas» |  |
| redacción | Sapo (juego) | `a9c2f236afa3` | «el elemento cuyo ingreso otorga» |  |
| redacción | Selección femenina de balonmano playa de Argentina | `3c5c6a8732a8` | no se entiende quién derrotó a quién («combinado… campeonas») | sí |
| redacción | Selección femenina de balonmano playa de Argentina | `cffb4b818987` | «qué metal» y una opción es «cuarto puesto» | sí |
| redacción | Selección masculina de hockey sobre césped de Argentina | `2f65915af675` | falta «A»: «¿A qué selección derrotó…?» | sí |
| redacción | Selección masculina de pádel de Argentina | `4acf09d61391` | frase mal armada («primera edición… en la que se consagró») | sí |
| redacción | Senderismo | `9bd1e5c78ddf` | enunciado enredado | sí |
| redacción | Tarjeta penal | `a52eb0897857` | «durante la Copa Mundial de Fútbol» no dice cuál y confunde |  |
| redacción | The Rugby Championship | `8d25f1b475d7` | «torneo Torneo» | sí |
| redacción | Torneo de Buenos Aires | `203adc295739` | «ostenta el récord de ser el máximo ganador» repite |  |
| redacción | Voleibol adaptado | `9be0b3a4b18f` | «debido a su traducción directa de su nombre» | sí |
| respuesta deducible | Aeromodelismo | `70c93d9452c3` | aeromodelismo: la única opción aeronáutica es la correcta |  |
| respuesta deducible | Alfredo Di Stéfano | `3bd1f4abd716` | secuestro en Caracas: la única opción venezolana es la correcta |  |
| respuesta deducible | Batata Clerc | `9b8a2a1431fb` | tenista paraguayo: la única opción paraguaya es la correcta | sí |
| respuesta deducible | Gimnasia acuática | `eb7a6bb09dfa` | bicicleta en el agua: «aquacycle» es la única opción con bicicleta | sí |
| respuesta deducible | Leandro Bolmaro | `86af56fbe8ab` | BBL alemana: la única opción alemana es la correcta | sí |
| respuesta deducible | Marcos Milinkovic | `70dc9df7665b` | premio de voleibol: FIVB es la única opción posible |  |
| respuesta deducible | Pepe Sánchez (baloncestista) | `d40468d95bf0` | equipo universitario: la única opción que no es de la NBA es la correcta | sí |
| respuesta deducible | Rugby en Argentina | `e6dc54a5613f` | PlaDAR son las siglas de «Plan de Alto Rendimiento», que está en la pregunta |  |
| respuesta en la pregunta | Bochas adaptadas | `59c2baaa9005` | menciona «Juegos CPISRA» y la respuesta es «CPISRA» |  |
| respuesta en la pregunta | Carrera de obstáculos (OCR) | `df4a08186aa9` | menciona (OCR) y la única opción con esas siglas es la correcta |  |
| respuesta en la pregunta | Ciclismo BMX | `e4cc3cba6581` | nombra Pekín y pide el año | sí |
| respuesta en la pregunta | Defensa personal | `0b4204b97fc3` | pregunta por el «bloqueo mental» y la respuesta es «Bloqueo mental» |  |
| respuesta en la pregunta | Deportes electrónicos | `0ac6ba27648b` | pregunta por la serie de Intel y la respuesta empieza con «Intel» |  |
| respuesta en la pregunta | Drop | `76ea21d9e124` | «cantado un mark» → «gol de mark» | sí |
| respuesta en la pregunta | Parapente | `6f639e586c42` | «incidencias» en la pregunta, «Incidentes» en la respuesta |  |
| respuesta en la pregunta | Pepe Sánchez (baloncestista) | `02f0a118e79a` | nombra Atenas y pide el año | sí |
| respuesta en la pregunta | Pole position | `5b4144b0540a` | da los años 1950-1995 y pide cuántas temporadas | sí |
| respuesta en la pregunta | Snowboard | `8f8565c62f17` | «medio tubo» → «Mediotubo» | sí |
| respuesta en la pregunta | Tiro deportivo | `bcbe4fb1d0d7` | «tiro deportivo» está en la pregunta y en la respuesta |  |
| respuesta en la pregunta | Tercera categoría del fútbol argentino | `0d7374081df1` | la respuesta está en el enunciado (la encontró la regla de código) | sí |
