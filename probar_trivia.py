import json
import requests

archivo = "datos/wikipedia/Alejandro_Diez.json"

with open(archivo, encoding="utf-8") as f:
    articulo = json.load(f)

texto = articulo["texto"][:5000]

prompt = f"""
Sos un generador de preguntas de trivia deportiva.

Analizá el artículo y elegí un acontecimiento histórico
para crear UNA pregunta.

ARTÍCULO: {articulo['titulo']}

CONTENIDO:
{texto}

REGLAS:
1. Elegí hechos históricos o datos biográficos verificables.
2. No preguntes por situaciones actuales.
3. No inventes ni agregues información.
4. La pregunta debe respetar exactamente el sentido del acontecimiento.
5. Generá cuatro opciones y una sola correcta.
6. Las opciones incorrectas deben ser creíbles.
7. La explicación debe coincidir con el artículo.
8. Incluí una cita textual exacta del artículo que demuestre
   la respuesta correcta.
9. Si no encontrás un hecho confiable, devolvé un error.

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
  "evidencia": "Fragmento textual exacto del artículo"
}}
"""

print("Analizando artículo y generando trivia...\n")

try:
    r = requests.post(
        "http://localhost:11434/api/generate",
        json={
            "model": "qwen3:1.7b",
            "prompt": prompt,
            "stream": False,
            "format": "json"
        },
        timeout=300
    )

    r.raise_for_status()
    resultado = json.loads(r.json()["response"])

    print(json.dumps(resultado, ensure_ascii=False, indent=2))

    # Validación básica de evidencia
    evidencia = resultado.get("evidencia", "").strip()

    print("\n--- VALIDACIÓN ---")

    if evidencia and evidencia in texto:
        print("EVIDENCIA: OK - El fragmento existe en el artículo.")
    else:
        print("EVIDENCIA: ERROR - El fragmento no coincide exactamente.")

except requests.exceptions.Timeout:
    print("Qwen tardó demasiado. Podemos reducir el texto enviado.")

except Exception as e:
    print(f"Error: {e}")

