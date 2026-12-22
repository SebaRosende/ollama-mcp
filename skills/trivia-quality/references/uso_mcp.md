# Uso del servidor MCP de Wikipedia

Cuando dispongas de las tools MCP `buscar_articulo` y `obtener_articulo`, seguí este procedimiento para cada tema asignado:

1. **Buscar el artículo (`buscar_articulo`):**
   - Llamá a `buscar_articulo(consulta=..., limite=10)` usando el nombre del tema.
   - Elegí el título que corresponda exactamente al tema deportivo pedido (evitá desambiguaciones o artículos de homónimos).

2. **Obtener el texto completo (`obtener_articulo`):**
   - Llamá a `obtener_articulo(titulo=..., max_caracteres=...)` pasando el `max_caracteres` indicado en las instrucciones del agente (por defecto `25000`).
   - La tool guarda una copia local del artículo con su `revision_id` y devuelve el campo `archivo` (por ejemplo `datos/articulos/Titulo__rev123.json`).

3. **Evaluar y registrar (`registrar_trivia`):**
   - Generá una o varias trivias sobre hechos distintos y verificables según la extensión del artículo (los artículos cortos pueden justificar una sola; los extensos, varias).
   - Llamá a `registrar_trivia` pasando la trivia en JSON, el `archivo` exacto que devolvió `obtener_articulo` y el `tema_id`. La validación por código y la mezcla de opciones se ejecutan ahí.
   - Si queda `pendiente` y tenés disponible `revisar_trivia`, podés llamarla con el `id`.
   - Si queda `rechazada`, podés intentar otra trivia nueva para ese tema corrigiendo el motivo (por ejemplo, copiando la evidencia textual exacta del artículo).
   - Si un tema ya tiene preguntas previas y el artículo no aporta otro hecho distinto y verificable, llamá a `informar_tema_agotado` con su `tema_id` y pasá al siguiente.
