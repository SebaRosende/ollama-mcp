# Reglas de generación

Tomadas del prompt de `scripts/generar_lote.py` (baseline).

## Contenido
1. Una sola pregunta por artículo, sobre un hecho histórico o un dato permanente.
2. Priorizar deportes, cultura e historia de Olavarría y la zona, historia argentina y argentinos destacados en el mundo.
3. Nada de cultura general amplia (arte, cine, música, literatura, pintura, teatro, religión, etc.), salvo que la fuente trate específicamente sobre Olavarría y la zona.
4. Nada de situaciones actuales o variables ("el actual presidente", "el último campeón", récords vigentes).
5. No inventar información: todo sale del artículo.

## Forma
6. Exactamente 4 opciones y una sola correcta. Opciones distintas entre sí.
7. Distractores creíbles: del mismo tipo que la respuesta (si es un año, años cercanos; si es un club, clubes del mismo ámbito). Ninguno puede ser también correcto según el artículo.
8. La explicación debe coincidir con la fuente y con la opción marcada.
9. Evidencia: una cita **textual y exacta** del artículo que sustente la respuesta. Solo se toleran diferencias de espacios, comillas y guiones; una paráfrasis es un rechazo.
10. Tema: exactamente uno de `deportes`, `olavarria_zona`, `argentina`, `argentinos_mundo`.
11. Subtema concreto (fútbol, básquet, historia_local, geografía, personajes, trayectoria…).
12. Dificultad: `facil`, `media` o `dificil`.
13. Si no hay un dato confiable o el artículo es de cultura general, devolver `{"error": "No se encontró un dato confiable"}`.

## Orden de las opciones
No importa en qué orden las devuelva el modelo: `scripts/mezclar.py` las mezcla después de validar. En el baseline la correcta quedó en 2.ª posición en 54 de 68 trivias.

## JSON esperado
```json
{
  "categoria": "...",
  "tema": "deportes|olavarria_zona|argentina|argentinos_mundo",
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
