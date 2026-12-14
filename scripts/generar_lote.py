import os
import json
import random
import re
import unicodedata
import time
from difflib import SequenceMatcher
from pathlib import Path

from google import genai
from groq import Groq

ROOT = Path(__file__).resolve().parent.parent


def cargar_entorno():
    archivo_env = ROOT / ".env"

    if not archivo_env.exists():
        return

    for linea in archivo_env.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()

        if not linea or linea.startswith("#") or "=" not in linea:
            continue

        clave, valor = linea.split("=", 1)
        clave = clave.strip()
        valor = valor.strip().strip('"').strip("'")

        if clave and clave not in os.environ:
            os.environ[clave] = valor


cargar_entorno()

# ==========================================
# CONFIGURACION
# ==========================================

GEMINI_MODELO = "gemini-3.5-flash-lite"
GROQ_MODELO = "openai/gpt-oss-120b"
DIFICULTADES = {"facil", "media", "dificil"}
TEMAS = {
    "deportes",
    "olavarria_zona",
    "argentina",
    "argentinos_mundo",
}

# Se excluyen fuentes de cultura general amplia. La trivia queda enfocada en
# deportes, Olavarría y zona, Argentina y argentinos destacados en el mundo.
PALABRAS_CULTURA_GENERAL = {
    "arte",
    "cine",
    "danza",
    "folclore",
    "literatura",
    "musica",
    "pintura",
    "religion",
    "teatro",
}
CONTEXTOS_LOCALES = {
    "olavarria",
    "hinojo",
    "sierras bayas",
    "sierra chica",
    "loma negra",
    "espigas",
    "recalde",
    "santa luisa",
    "colonia hinojo",
    "azul",
    "tandil",
    "bolivar",
    "laprida",
    "tapalque",
}

CARPETA = ROOT / "datos" / "wikipedia"
SALIDA = ROOT / "datos" / "resultados_trivia.json"

MAX_ARTICULOS = int(os.getenv("TRIVIA_MAX_ARTICULOS", "3"))

ESPERA_ENTRE_ARTICULOS = int(os.getenv("TRIVIA_ESPERA", "60"))
COOLDOWN_GEMINI_503 = 15 * 60
COOLDOWN_GEMINI_429 = 30 * 60
COOLDOWN_GROQ = 5 * 60
TIMEOUT_GEMINI_MS = 120_000
TIMEOUT_GROQ = 120.0
SIMILITUD_DUPLICADO = float(os.getenv("TRIVIA_SIMILITUD_DUPLICADO", "0.90"))


def normalizar_texto(texto):
    return (
        unicodedata.normalize("NFKD", texto)
        .encode("ascii", "ignore")
        .decode()
        .lower()
    )


def es_cultura_general(titulo):
    titulo_normalizado = normalizar_texto(titulo).replace("-", " ")
    if any(contexto in titulo_normalizado for contexto in CONTEXTOS_LOCALES):
        return False
    palabras = set(titulo_normalizado.split())
    return bool(palabras & PALABRAS_CULTURA_GENERAL)

# ==========================================
# VALIDAR CLAVES
# ==========================================

if not os.getenv("GEMINI_API_KEY"):
    raise SystemExit("ERROR: No está configurada GEMINI_API_KEY")

if not os.getenv("GROQ_API_KEY"):
    raise SystemExit("ERROR: No está configurada GROQ_API_KEY")

gemini = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"],
    http_options={"timeout": TIMEOUT_GEMINI_MS}
)
groq = Groq(api_key=os.environ["GROQ_API_KEY"], timeout=TIMEOUT_GROQ)

# ==========================================
# RECUPERAR RESULTADOS
# ==========================================

if SALIDA.exists():
    resultados = json.loads(SALIDA.read_text(encoding="utf-8"))
else:
    resultados = []

if not isinstance(resultados, list):
    raise SystemExit("ERROR: resultados_trivia.json no contiene una lista")


def normalizar_pregunta(texto):
    """Normaliza una pregunta para detectar repeticiones aunque cambie el formato."""
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    texto = re.sub(r"[^a-zA-Z0-9]+", " ", texto.lower())
    return " ".join(texto.split())


preguntas_existentes = [
    {
        "normalizada": normalizar_pregunta(registro["pregunta"]),
        "pregunta": registro["pregunta"],
        "archivo": registro.get("archivo"),
    }
    for registro in resultados
    if isinstance(registro, dict)
    and isinstance(registro.get("pregunta"), str)
    and registro.get("estado") != "error"
]


def buscar_pregunta_duplicada(pregunta):
    normalizada = normalizar_pregunta(pregunta)
    for existente in preguntas_existentes:
        if normalizada == existente["normalizada"]:
            return existente, 1.0

        similitud = SequenceMatcher(None, normalizada, existente["normalizada"]).ratio()
        if similitud >= SIMILITUD_DUPLICADO:
            return existente, similitud

    return None, 0.0


def revisar_registro_existente(registro):
    """Revalida resultados anteriores sin depender de una revisión manual."""
    archivo = registro.get("archivo")
    if not archivo:
        return "error", "El registro no contiene archivo"

    ruta_articulo = CARPETA / archivo
    try:
        articulo = json.loads(ruta_articulo.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        return "error", f"No se pudo leer el artículo fuente: {error}"

    opciones = registro.get("opciones")
    pregunta = registro.get("pregunta")
    evidencia = registro.get("evidencia")

    estructura_valida = (
        isinstance(pregunta, str)
        and bool(pregunta.strip())
        and isinstance(opciones, list)
        and len(opciones) == 4
        and all(
            isinstance(opcion, dict)
            and isinstance(opcion.get("texto"), str)
            and bool(opcion["texto"].strip())
            and isinstance(opcion.get("correcta"), bool)
            for opcion in opciones
        )
        and len({opcion["texto"].strip() for opcion in opciones}) == 4
        and sum(opcion["correcta"] for opcion in opciones) == 1
    )
    evidencia_valida = (
        isinstance(evidencia, str)
        and bool(evidencia.strip())
        and isinstance(articulo, dict)
        and evidencia in articulo.get("texto", "")
    )

    registro["estructura_valida"] = estructura_valida
    registro["evidencia_valida"] = evidencia_valida

    if estructura_valida and evidencia_valida:
        return "aprobada_automaticamente", None

    return "error", "No pasó la validación automática de estructura o evidencia"


resultados_modificados = False
for registro in resultados:
    if not isinstance(registro, dict):
        continue
    if registro.get("estado") not in {"lista_para_revision", "requiere_revision"}:
        continue

    estado_anterior = registro.get("estado")
    estado_nuevo, error = revisar_registro_existente(registro)
    registro["estado"] = estado_nuevo
    if error:
        registro["error"] = error
    else:
        registro.pop("error", None)
    resultados_modificados |= estado_anterior != estado_nuevo

if resultados_modificados:
    temporal = SALIDA.with_suffix(".tmp")
    temporal.write_text(
        json.dumps(resultados, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    temporal.replace(SALIDA)

procesados = {
    r.get("archivo")
    for r in resultados
    if isinstance(r, dict)
    and r.get("archivo")
    and r.get("estado") != "error"
}

indices = {
    r.get("archivo"): i
    for i, r in enumerate(resultados)
    if isinstance(r, dict) and r.get("archivo")
}

# ==========================================
# BUSCAR ARTICULOS PENDIENTES
# ==========================================

articulos = []
errores_lectura = []

for archivo in CARPETA.glob("*.json"):
    if archivo.name in procesados:
        continue

    try:
        data = json.loads(archivo.read_text(encoding="utf-8"))

        if isinstance(data, dict) and data.get("texto"):
            titulo = data.get("titulo", archivo.stem)
            if es_cultura_general(titulo):
                continue
            articulos.append({
                "archivo": archivo.name,
                "titulo": titulo,
                "texto": data["texto"]
            })

    except Exception as error:
        errores_lectura.append(f"{archivo.name}: {error}")
        continue

random.shuffle(articulos)

if MAX_ARTICULOS is not None:
    articulos = articulos[:MAX_ARTICULOS]

# ==========================================
# GUARDADO SEGURO
# ==========================================

def guardar():
    temporal = SALIDA.with_suffix(".tmp")
    temporal.write_text(
        json.dumps(resultados, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    temporal.replace(SALIDA)


def guardar_registro(registro):
    archivo = registro["archivo"]

    if archivo in indices:
        resultados[indices[archivo]] = registro
    else:
        indices[archivo] = len(resultados)
        resultados.append(registro)

    guardar()


# ==========================================
# CONTROL DE PROVEEDORES
# ==========================================

gemini_disponible_desde = 0
groq_disponible_desde = 0
gemini_cuota_diaria_agotada = False
groq_cuota_diaria_agotada = False


def clasificar_error(error):
    partes = [str(error).lower(), type(error).__name__.lower()]
    codigos_http = []

    for atributo in ("status_code", "status", "code"):
        valor = getattr(error, atributo, None)
        if valor is not None:
            partes.append(str(valor).lower())
            if str(valor).isdigit():
                codigos_http.append(int(valor))

    respuesta = getattr(error, "response", None)
    codigo_respuesta = getattr(respuesta, "status_code", None)
    if codigo_respuesta is not None:
        partes.append(str(codigo_respuesta).lower())
        if str(codigo_respuesta).isdigit():
            codigos_http.append(int(codigo_respuesta))

    causa = getattr(error, "__cause__", None)
    if causa is not None:
        partes.append(str(causa).lower())

    mensaje = " ".join(partes)

    if (
        "per day" in mensaje
        or "per_day" in mensaje
        or "daily" in mensaje
        or ("429" in mensaje and "quota" in mensaje)
    ):
        return "cuota_diaria"

    if 429 in codigos_http:
        if "quota" in mensaje or "resource_exhausted" in mensaje:
            return "cuota_diaria"
        return "429"

    if 503 in codigos_http:
        return "503"

    if "rate limit" in mensaje or "rate_limit" in mensaje:
        return "rate_limit"

    if (
        "name or service not known" in mensaje
        or "temporary failure in name resolution" in mensaje
        or "nodename nor servname" in mensaje
        or "dns" in mensaje
        or "connection" in mensaje
        or "timed out" in mensaje
        or "timeout" in mensaje
        or "socket" in mensaje
    ):
        return "conexion"

    if "503" in mensaje or "unavailable" in mensaje:
        return "503"

    if "429" in mensaje or "resource_exhausted" in mensaje:
        return "429"

    return "otro"


def generar_gemini(prompt):
    respuesta = gemini.models.generate_content(
        model=GEMINI_MODELO,
        contents=prompt,
        config={"response_mime_type": "application/json"}
    )

    if not respuesta.text:
        raise ValueError("Gemini devolvió una respuesta vacía")

    return respuesta.text


def generar_groq(prompt):
    respuesta = groq.chat.completions.create(
        model=GROQ_MODELO,
        messages=[
            {
                "role": "system",
                "content": (
                    "Generás preguntas de trivia basadas exclusivamente "
                    "en el artículo proporcionado. Respondé únicamente "
                    "con un objeto JSON válido."
                )
            },
            {"role": "user", "content": prompt}
        ],
        temperature=0.2,
        response_format={"type": "json_object"},
        max_tokens=1200
    )

    contenido = respuesta.choices[0].message.content

    if not contenido:
        raise ValueError("Groq devolvió una respuesta vacía")

    return contenido


def validar_trivia(contenido, articulo):
    trivia = json.loads(contenido)

    if not isinstance(trivia, dict):
        raise ValueError("La respuesta JSON no es un objeto")

    if trivia.get("error"):
        raise ValueError(trivia["error"])

    pregunta = trivia.get("pregunta")
    opciones = trivia.get("opciones")

    if not isinstance(pregunta, str) or not pregunta.strip():
        raise ValueError("La respuesta no contiene una pregunta válida")

    duplicada, similitud = buscar_pregunta_duplicada(pregunta)
    if duplicada:
        raise ValueError(
            "Pregunta duplicada o demasiado similar a "
            f"{duplicada['archivo']} ({similitud:.1%}): {duplicada['pregunta']}"
        )

    if not isinstance(opciones, list) or len(opciones) != 4:
        raise ValueError("La respuesta no contiene exactamente cuatro opciones")

    textos = []
    correctas = 0

    for opcion in opciones:
        if not isinstance(opcion, dict):
            raise ValueError("Una opción no es un objeto JSON")

        texto = opcion.get("texto")
        correcta = opcion.get("correcta")

        if not isinstance(texto, str) or not texto.strip():
            raise ValueError("Una opción no contiene texto válido")
        if not isinstance(correcta, bool):
            raise ValueError("El campo correcta debe ser booleano")

        textos.append(texto.strip())
        correctas += correcta

    if len(set(textos)) != 4:
        raise ValueError("Las opciones no son únicas")
    if correctas != 1:
        raise ValueError("La respuesta no contiene exactamente una opción correcta")

    evidencia = trivia.get("evidencia")
    if not isinstance(evidencia, str) or not evidencia.strip():
        raise ValueError("La respuesta no contiene evidencia")
    if evidencia not in articulo["texto"]:
        raise ValueError("La evidencia no coincide exactamente con el artículo")

    dificultad = trivia.get("dificultad")
    if dificultad not in DIFICULTADES:
        raise ValueError("La dificultad debe ser facil, media o dificil")

    tema = trivia.get("tema")
    subtema = trivia.get("subtema")
    if tema not in TEMAS:
        raise ValueError("El tema no pertenece a la clasificación permitida")
    if not isinstance(subtema, str) or not subtema.strip():
        raise ValueError("El subtema no puede estar vacío")

    return trivia


def generar_con_proveedores(prompt, validar=None):
    global gemini_disponible_desde
    global groq_disponible_desde
    global gemini_cuota_diaria_agotada
    global groq_cuota_diaria_agotada

    ahora = time.time()

    orden = []

    if not gemini_cuota_diaria_agotada and ahora >= gemini_disponible_desde:
        orden.append("gemini")

    if not groq_cuota_diaria_agotada and ahora >= groq_disponible_desde:
        orden.append("groq")

    # Si ambos están en recuperación, utilizar el que se libere primero.
    if not orden:
        candidatos = []
        if not gemini_cuota_diaria_agotada:
            candidatos.append((gemini_disponible_desde, "gemini"))
        if not groq_cuota_diaria_agotada:
            candidatos.append((groq_disponible_desde, "groq"))

        if not candidatos:
            raise RuntimeError("Se agotó la cuota diaria de todos los proveedores")

        disponible_desde, proveedor = min(candidatos)
        espera = max(0, disponible_desde - ahora)

        print(f"  Ambos proveedores en espera. Pausa de {int(espera)} segundos.")
        time.sleep(espera)

        if proveedor == "gemini":
            orden.append("gemini")
        else:
            orden.append("groq")

    errores = []
    intentos = []

    for proveedor in orden:
        try:
            print(f"  Probando {proveedor.upper()}...")

            if proveedor == "gemini":
                contenido = generar_gemini(prompt)
            else:
                contenido = generar_groq(prompt)

            if validar is not None:
                resultado = validar(contenido)
                intentos.append({"proveedor": proveedor, "resultado": "ok"})
                return contenido, proveedor, resultado, intentos

            intentos.append({"proveedor": proveedor, "resultado": "ok"})
            return contenido, proveedor, None, intentos

        except Exception as e:
            tipo = clasificar_error(e)
            intentos.append({
                "proveedor": proveedor,
                "resultado": "error",
                "tipo_error": tipo,
                "detalle": str(e)[:300]
            })
            errores.append(f"{proveedor}: {e}")

            print(f"  {proveedor.upper()} falló ({tipo}): {str(e)[:250]}")

            # Una respuesta inválida puede deberse al modelo, no al proveedor.
            # Se prueba el siguiente proveedor sin aplicar cooldown.
            if validar is not None and isinstance(e, (ValueError, json.JSONDecodeError)):
                continue

            ahora = time.time()

            if proveedor == "gemini":
                if tipo == "cuota_diaria":
                    gemini_cuota_diaria_agotada = True
                    print("  Gemini desactivado por cuota diaria.")

                elif tipo in ("503", "conexion"):
                    gemini_disponible_desde = ahora + COOLDOWN_GEMINI_503
                    print("  Gemini en recuperación durante 15 minutos.")

                elif tipo == "429":
                    gemini_disponible_desde = ahora + COOLDOWN_GEMINI_429
                    print("  Gemini en recuperación durante 30 minutos.")

                elif tipo == "rate_limit":
                    gemini_disponible_desde = ahora + COOLDOWN_GEMINI_429
                    print("  Gemini en recuperación durante 30 minutos.")
                else:
                    raise

            else:
                if tipo == "cuota_diaria":
                    groq_cuota_diaria_agotada = True
                    print("  Groq desactivado por cuota diaria.")
                elif tipo in ("429", "rate_limit", "503", "conexion"):
                    groq_disponible_desde = ahora + COOLDOWN_GROQ
                    print("  Groq en recuperación durante 5 minutos.")
                else:
                    raise

    error = RuntimeError("Fallaron los proveedores: " + " | ".join(errores))
    error.intentos = intentos
    raise error


# ==========================================
# PROMPT
# ==========================================

prompt_base = """
Sos un especialista en creación de trivias deportivas e históricas
de Argentina y Olavarría.

Analizá el artículo y generá UNA pregunta de trivia.

ARTÍCULO:
TITULO_ARTICULO

CONTENIDO:
CONTENIDO_ARTICULO

REGLAS:
1. Elegí un hecho histórico o un dato permanente.
2. Priorizá deportes, cultura e historia de Olavarría y la zona,
   historia argentina y argentinos destacados en el mundo.
3. No generes preguntas de cultura general amplia sobre arte, cine, música,
   literatura, pintura, teatro, religión o temas similares, salvo que la
   fuente trate específicamente sobre Olavarría y la zona.
4. No preguntes por situaciones actuales o variables.
5. No inventes información.
6. Generá cuatro opciones y una sola correcta.
7. Los distractores deben ser creíbles.
8. La explicación debe coincidir con la fuente.
9. Incluí una evidencia textual EXACTA del artículo.
10. Clasificá el tema principal usando exactamente uno de estos valores:
   deportes, olavarria_zona, argentina, argentinos_mundo.
11. Indicá un subtema concreto, por ejemplo:
   fútbol, básquet, historia_local, geografía, personajes, trayectoria.
12. Clasificá la dificultad como:
   facil, media o dificil.
13. Si no encontrás un dato confiable o el artículo es de cultura general,
    devolvé un JSON con:
    {"error": "No se encontró un dato confiable"}

JSON requerido:

{
  "categoria": "...",
    "tema": "deportes|olavarria_zona|argentina|argentinos_mundo",
  "subtema": "...",
  "dificultad": "facil|media|dificil",
  "pregunta": "...",
  "opciones": [
    {"texto": "...", "correcta": false},
    {"texto": "...", "correcta": true},
    {"texto": "...", "correcta": false},
    {"texto": "...", "correcta": false}
  ],
  "explicacion": "...",
  "evidencia": "..."
}
"""

# ==========================================
# PROCESAMIENTO
# ==========================================

print("--------------------------------")
print("GENERADOR DE TRIVIAS")
print("--------------------------------")
print(f"Artículos pendientes: {len(articulos)}")
print(f"Gemini: {GEMINI_MODELO}")
print(f"Groq: {GROQ_MODELO}")
print(f"Espera entre artículos: {ESPERA_ENTRE_ARTICULOS}s")
if errores_lectura:
    print(f"Archivos no legibles: {len(errores_lectura)}")
    for error in errores_lectura:
        print(f"  - {error}")
print("--------------------------------")

for i, articulo in enumerate(articulos, 1):

    print(f"\n[{i}/{len(articulos)}] {articulo['titulo']}")

    prompt = prompt_base.replace(
        "TITULO_ARTICULO", articulo["titulo"]
    ).replace(
        "CONTENIDO_ARTICULO", articulo["texto"][:7000]
    )

    registro = {
        "archivo": articulo["archivo"],
        "titulo": articulo["titulo"]
    }

    try:
        contenido, proveedor, trivia, intentos = generar_con_proveedores(
            prompt,
            validar=lambda respuesta: validar_trivia(respuesta, articulo)
        )

        opciones = trivia["opciones"]
        # El modelo tiende a poner la correcta en la segunda posición
        # (copia el ejemplo del prompt): mezclar siempre en código.
        random.shuffle(opciones)
        correctas = [o for o in opciones if o["correcta"] is True]

        evidencia = trivia.get("evidencia", "")

        evidencia_valida = (
            isinstance(evidencia, str)
            and bool(evidencia)
            and evidencia in articulo["texto"]
        )

        estructura_valida = (
            len(opciones) == 4
            and len(correctas) == 1
            and bool(trivia.get("pregunta"))
        )

        registro.update({
            clave: valor
            for clave, valor in trivia.items()
            if clave not in {"archivo", "titulo", "estado", "error"}
        })
        registro["proveedor"] = proveedor
        registro["modelo"] = (
            GEMINI_MODELO if proveedor == "gemini" else GROQ_MODELO
        )
        registro["evidencia_valida"] = evidencia_valida
        registro["estructura_valida"] = estructura_valida
        registro["intentos"] = intentos

        preguntas_existentes.append({
            "normalizada": normalizar_pregunta(trivia["pregunta"]),
            "pregunta": trivia["pregunta"],
            "archivo": articulo["archivo"],
        })

        if estructura_valida and evidencia_valida:
            registro["estado"] = "aprobada_automaticamente"
        else:
            registro["estado"] = "requiere_revision"

        print(f"  Proveedor: {proveedor}")
        print(f"  Pregunta: {trivia.get('pregunta', 'Sin pregunta')}")
        print(f"  Evidencia exacta: {evidencia_valida}")
        print(f"  Estructura válida: {estructura_valida}")
        print(f"  Estado: {registro['estado']}")

    except Exception as e:
        registro["estado"] = "error"
        registro["error"] = str(e)
        registro["intentos"] = getattr(e, "intentos", [])
        print(f"  ERROR: {e}")

    guardar_registro(registro)

    if i < len(articulos):
        print(f"  Pausa de {ESPERA_ENTRE_ARTICULOS} segundos...")
        time.sleep(ESPERA_ENTRE_ARTICULOS)

print("\n--------------------------------")
print("PROCESO FINALIZADO")
print(f"Artículos revisados en esta ejecución: {len(articulos)}")
print(f"Preguntas acumuladas: {len(resultados)}")
print(f"Archivo generado: {SALIDA}")
print("--------------------------------")
