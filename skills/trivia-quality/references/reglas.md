# Reglas de generación

Basadas en el prompt de `scripts/generar_lote.py` (baseline), con el alcance nuevo del SPEC (2026-12-14): deporte argentino para una app deportiva.

## Contenido
1. Puede haber más de una pregunta por artículo. Generar una trivia como mínimo y evaluar si el contenido permite otras sobre hechos históricos o datos permanentes distintos. La cantidad depende de la longitud y diversidad informativa del artículo; no repetir temas ni parafrasear preguntas.
2. Solo deporte: todos los deportes, con foco en Argentina (deportistas, clubes, torneos y selecciones) y en los referentes argentinos que compiten afuera.
3. Público: deportistas y personas afines al deporte, no hinchas. Preferir trayectoria, logros, récords históricos y datos de la disciplina antes que chismes o rivalidades.
3 bis. Tono: español **neutro e impersonal** ("¿Quién…?", "¿En qué año…?"), sin voseo ni modismos regionales.
4. Nada de situaciones actuales o variables ("el actual presidente", "el último campeón", récords vigentes).
5. No inventar información: todo sale del artículo.

## Forma
6. Exactamente 4 opciones y una sola correcta. Opciones distintas entre sí.
7. Distractores creíbles: del mismo tipo que la respuesta (si es un año, años cercanos; si es un club, clubes del mismo ámbito). Ninguno puede ser también correcto según el artículo.
8. La explicación debe coincidir con la fuente y con la opción marcada.
9. Evidencia: una cita **textual y exacta** del artículo que sustente la respuesta. Debe ser una **oración completa** (con sujeto y contexto, no un fragmento cortado que empiece con "incluyendo..." o "al llevar..."). Solo se toleran diferencias de espacios, comillas y guiones; una paráfrasis es un rechazo.
10. Tema: exactamente uno de `deportes` (deporte en Argentina) o `argentinos_mundo` (argentinos que compiten afuera).
11. Subtema: el deporte (fútbol, básquet, hockey, tenis, rugby…).
12. Dificultad: `facil`, `media` o `dificil`.
13. Si no hay un dato confiable o el artículo no es deportivo, devolver `{"error": "No se encontró un dato confiable"}`.

## Orden de las opciones
No importa en qué orden las devuelva el modelo: `scripts/mezclar.py` las mezcla después de validar. En el baseline la correcta quedó en 2.ª posición en 54 de 68 trivias.

## JSON esperado
```json
{
  "categoria": "...",
  "tema": "deportes|argentinos_mundo",
  "subtema": "...",
  "dificultad": "facil|media|dificil",
  "pregunta": "...",
  "opciones": [
    {"texto": "...", "correcta": true},
    {"texto": "...", "correcta": false},
    {"texto": "...", "correcta": false},
    {"texto": "...", "correcta": false}
  ],
  "explicacion": "...",
  "evidencia": "..."
}
```
