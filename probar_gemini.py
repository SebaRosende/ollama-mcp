import os
import json
from google import genai

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

archivo = "datos/wikipedia/Alejandro_Diez.json"

with open(archivo, encoding="utf-8") as f:
    articulo = json.load(f)

prompt = f"""
Sos un especialista en creación de trivias deportivas.

Analizá este artículo y elegí un hecho histórico verificable.

ARTÍCULO: {articulo['titulo']}

CONTENIDO:
{articulo['texto'][:7000]}

INSTRUCCIONES:
- Generá una sola pregunta.
- Priorizá hechos históricos y trayectoria.
- No preguntes por situaciones actuales.
- No inventes información.
- Generá cuatro opciones y una sola correcta.
- Las opciones incorrectas deben ser creíbles.
- Incluí una explicación.
- Incluí una cita textual EXACTA del artículo.
- Si no hay información suficiente, indicá error.

Respondé exclusivamente en JSON:

{{
  "pregunta": "...",
  "opciones": [
    {{"texto": "...", "correcta": false}},
    {{"texto": "...", "correcta": true}},
    {{"texto": "...", "correcta": false}},
    {{"texto": "...", "correcta": false}}
  ],
  "explicacion": "...",
  "evidencia": "..."
}}
"""

print("Consultando Gemini...\n")

respuesta = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=prompt,
    config={"response_mime_type": "application/json"}
)

resultado = json.loads(respuesta.text)

print(json.dumps(resultado, ensure_ascii=False, indent=2))

evidencia = resultado.get("evidencia", "")

print("\n--- VALIDACIÓN ---")

if evidencia and evidencia in articulo["texto"]:
    print("EVIDENCIA: OK - Coincidencia exacta")
else:
    print("EVIDENCIA: REVISAR - No coincide exactamente")
