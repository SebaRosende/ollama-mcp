# Especificación: generación de trivias

## Alcance

Esta especificación describe el comportamiento actual de `generar_lote.py` y los cambios recomendados para mejorar su confiabilidad manteniendo el funcionamiento existente.

## Comportamiento actual

1. Valida `GEMINI_API_KEY` y `GROQ_API_KEY`.
2. Carga `resultados_trivia.json` y considera procesados los artículos cuyo estado no sea `error`.
3. Busca artículos JSON en `datos/wikipedia`, exige un campo `texto`, mezcla aleatoriamente los pendientes y procesa como máximo tres por ejecución.
4. Envía al modelo el título y los primeros 7000 caracteres del artículo.
5. Solicita una trivia con una pregunta, cuatro opciones, una respuesta correcta, explicación, categoría y evidencia textual exacta.
6. Intenta primero Gemini y usa Groq como fallback cuando Gemini falla con errores reconocidos o está temporalmente deshabilitado. No existe alternancia round-robin.
7. Valida que la respuesta sea JSON, tenga cuatro opciones, exactamente una correcta, una pregunta y una evidencia que aparezca literalmente en el artículo.
8. Guarda cada registro inmediatamente mediante un archivo temporal y `replace()`.
9. Espera 60 segundos entre artículos.

## Proveedores

- Gemini: `gemini-3.5-flash-lite`.
- Groq: `openai/gpt-oss-120b`.
- Gemini `503`: cooldown de 15 minutos.
- Gemini `429`: cooldown de 30 minutos.
- Cuota diaria de Gemini: se desactiva durante la ejecución.
- Groq `429`, `rate_limit` o `503`: cooldown de 5 minutos.
- Los cooldowns sólo viven en memoria y se pierden al reiniciar el proceso.

## Problemas conocidos

1. Los errores DNS y otros errores de conexión se clasifican como `otro` y no activan fallback a Groq.
2. La clasificación depende demasiado de buscar texto dentro de `str(error)`.
3. Una cuota diaria de Groq puede clasificarse, pero no se maneja como estado persistente del proveedor.
4. JSON inválido o una respuesta estructuralmente incorrecta no provocan un nuevo intento con el proveedor alternativo.
5. La validación no comprueba completamente el tipo, texto y unicidad de cada opción, ni la categoría, explicación o correspondencia semántica entre evidencia y respuesta.
6. `registro.update(trivia)` podría sobrescribir accidentalmente `archivo` o `titulo` si el modelo devuelve esos campos.
7. No hay timeout explícito configurado para Gemini o Groq.
8. Los errores de lectura de archivos se silencian.
9. Los resultados históricos tienen formatos mezclados y algunos no incluyen proveedor o modelo.
10. No se registran de forma estructurada los intentos, el tipo de error ni el proveedor fallido.

## Recomendaciones

### Prioridad alta

- Tratar DNS, timeout, connection reset y errores HTTP transitorios como errores recuperables.
- Intentar el proveedor alternativo después de un error de red o de disponibilidad.
- Usar tipos de excepción y códigos HTTP cuando estén disponibles, dejando el texto como respaldo.
- Manejar cuota diaria de Groq de forma equivalente a la de Gemini.
- Preservar siempre `archivo` y `titulo` fuera de los campos generados por el modelo.
- Configurar timeouts explícitos para ambas APIs.

### Prioridad media

- Permitir fallback también ante JSON inválido o respuesta que no pase la validación.
- Validar cuatro objetos de opción, textos no vacíos y opciones únicas.
- Registrar proveedor, modelo, cantidad de intentos y tipo de error en cada resultado.
- Informar errores de lectura de artículos en vez de descartarlos silenciosamente.

### Prioridad baja

- Implementar alternancia real sólo si se necesita repartir consumo entre proveedores.
- Persistir cooldowns entre ejecuciones sólo si se requiere continuidad después de reinicios.
- Eliminar imports no utilizados y consolidar los backups después de confirmar la versión vigente.

## Criterio de compatibilidad

Debe conservarse el orden actual Gemini → Groq, el prompt, el formato de salida, el guardado incremental, el límite de artículos y la revisión humana. El primer cambio recomendado es mejorar la recuperación ante errores de red y DNS sin alterar la lógica de generación.
