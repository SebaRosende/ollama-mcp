# Avisos de Claude Code sobre la cola de revisión humana

Pedido del usuario el 2026-12-28: que Claude Code lea en tandas las trivias que faltan etiquetar y avise problemas.

- Son **avisos, no etiquetas**: no se escribió nada en la base y la decisión sigue siendo de la persona.
- Las etiquetas puestas **después de leer estos avisos** pueden estar influidas por ellos. Las tandas y los ids quedan acá
  para poder separarlas en la evaluación y en el clasificador.
- Se leyeron pregunta, opciones y evidencia; no se contrastó cada dato con fuentes fuera del artículo.
- Para encontrar una en el panel, pegar su id en el buscador.

## Tanda 1: las primeras 50 de la cola

| Id | Tema | Aviso |
|---|---|---|
| `0b4204b97fc3` | Defensa personal | **La respuesta está en la pregunta:** «¿Qué nombre recibe el bloqueo mental…?» → «Bloqueo mental» |
| `32a3615eae32` | Maradona | **No dice de quién habla:** «¿En qué año se consagró campeón del mundo… como capitán en México?» |
| `1225cd39a922` | Laciar | **Dato a verificar:** tres Olimpia de Oro seguidos (1982-84). El artículo lo dice, pero ese premio es uno por año para todos los deportes; puede ser el de Plata. No lo comprobé |
| `a52eb0897857` | Tarjeta penal | Redacción: «durante la Copa Mundial de Fútbol» no dice cuál y confunde |
| `4376bab19872` | Esquí | Redacción: sobra «donde se utilizó equipo nórdico de esquí» |
| `d0a45df24d88` | Pérez Maurice | Redacción: «comenzó compitiendo inicialmente» repite |
| `203adc295739` | Torneo de Buenos Aires | Redacción: «ostenta el récord de ser el máximo ganador» repite |
| `e2519c6e1386` | Gimnasia acuática | Redacción: «más adecuado recomendado» repite |
| `8f8a96c8dd3f` | Judo | Demasiado fácil: los que hacen judo, «judocas» |
| `fbac91a682b2` | Gimnasia rítmica | Opciones casi iguales: «Federación Internacional de Gimnasia» y «…de Deportes de Gimnasia» |

En las otras 40 no vi problemas.
