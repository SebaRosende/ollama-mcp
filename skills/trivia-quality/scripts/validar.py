"""Validadores de trivias en código puro (sin LLM).

Se usan como módulo (tools del agente, evaluación, tests) o por línea de
comandos:

    python validar.py trivia.json articulo.txt

Imprime un JSON con el veredicto de cada filtro.
"""

import json
import re
import sys
import unicodedata

DIFICULTADES = {"facil", "media", "dificil"}
TEMAS = {"deportes", "olavarria_zona", "argentina", "argentinos_mundo"}

# Variantes tipográficas que no cambian el contenido de la evidencia.
_COMILLAS = str.maketrans({
    "“": '"', "”": '"', "„": '"', "«": '"', "»": '"', "‟": '"',
    "‘": "'", "’": "'", "‚": "'", "‛": "'", "´": "'", "`": "'",
})
_GUIONES = re.compile(r"[‐‑‒–—―−]")
_ESPACIOS = re.compile(r"\s+")


def normalizar_evidencia(texto):
    """Normaliza espacios, comillas y guiones. No toca palabras ni mayúsculas:
    una paráfrasis sigue sin coincidir."""
    texto = unicodedata.normalize("NFC", texto).translate(_COMILLAS)
    texto = _GUIONES.sub("-", texto)
    return _ESPACIOS.sub(" ", texto).strip()


def _texto_opcion(opcion):
    return " ".join(opcion["texto"].split()).casefold()


def validar_estructura(trivia):
    """Devuelve la lista de errores de forma (vacía si está bien)."""
    if not isinstance(trivia, dict):
        return ["la trivia no es un objeto"]

    errores = []
    if trivia.get("error"):
        errores.append(f"el generador devolvió error: {trivia['error']}")

    for campo in ("pregunta", "explicacion", "evidencia"):
        valor = trivia.get(campo)
        if not isinstance(valor, str) or not valor.strip():
            errores.append(f"falta {campo}")

    opciones = trivia.get("opciones")
    if not isinstance(opciones, list) or len(opciones) != 4:
        errores.append("no hay exactamente 4 opciones")
    else:
        bien_formadas = all(
            isinstance(o, dict)
            and isinstance(o.get("texto"), str)
            and o["texto"].strip()
            and isinstance(o.get("correcta"), bool)
            for o in opciones
        )
        if not bien_formadas:
            errores.append("hay opciones sin texto o sin 'correcta' booleano")
        else:
            if len({_texto_opcion(o) for o in opciones}) != 4:
                errores.append("las opciones no son únicas")
            correctas = sum(o["correcta"] for o in opciones)
            if correctas != 1:
                errores.append(f"hay {correctas} opciones correctas (debe haber 1)")

    if trivia.get("dificultad") not in DIFICULTADES:
        errores.append("dificultad fuera de facil|media|dificil")
    if trivia.get("tema") not in TEMAS:
        errores.append("tema fuera de la clasificación permitida")
    subtema = trivia.get("subtema")
    if not isinstance(subtema, str) or not subtema.strip():
        errores.append("falta subtema")

    return errores


def validar_evidencia(evidencia, texto_articulo):
    """Compara la evidencia con el artículo.

    Devuelve {"exacta": bool, "normalizada": bool}. "exacta" es la regla del
    baseline (subcadena literal); "normalizada" tolera solo diferencias de
    espacios, comillas y guiones. El filtro de evidencia usa "normalizada".
    """
    if not isinstance(evidencia, str) or not evidencia.strip():
        return {"exacta": False, "normalizada": False}
    exacta = evidencia in texto_articulo
    normalizada = exacta or (
        normalizar_evidencia(evidencia) in normalizar_evidencia(texto_articulo)
    )
    return {"exacta": exacta, "normalizada": normalizada}


# El jugador no ve el artículo: la pregunta no puede remitirse a él.
_CITA_FUENTE = re.compile(
    r"\bsegun (el|este) (articulo|texto)\b|\ben el (articulo|texto)\b|\bse (menciona|mencionan|cita|citan)\b")
_VACIAS = frozenset("a al con de del el en la las los por un una y o".split())


def _llano(texto):
    """Sin tildes, en minúsculas y solo letras y números."""
    texto = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^a-zA-Z0-9]+", " ", texto.lower()).split())


def _en_pregunta(respuesta, pregunta):
    """¿Están en la pregunta todas las palabras de la respuesta (o junta, «medio tubo»)?"""
    palabras = [p for p in _llano(respuesta).split() if p not in _VACIAS]
    if not palabras:
        return False
    junta = _llano(respuesta).replace(" ", "")
    return set(palabras) <= set(pregunta.split()) or (len(junta) > 6 and junta in pregunta.replace(" ", ""))


def validar_enunciado(trivia):
    """Errores de redacción que se pueden ver por código (vacía si no hay)."""
    if not isinstance(trivia, dict) or not isinstance(trivia.get("pregunta"), str):
        return []  # ya lo informa validar_estructura
    pregunta = _llano(trivia["pregunta"])
    errores = []
    if _CITA_FUENTE.search(pregunta):
        errores.append("la pregunta remite al artículo, que el jugador no ve")
    opciones = [o for o in trivia.get("opciones") or [] if isinstance(o, dict) and isinstance(o.get("texto"), str)]
    correctas = [o["texto"] for o in opciones if o.get("correcta") is True]
    # Si la pregunta nombra todas las opciones («¿A o B?»), no regala nada.
    if len(correctas) == 1 and _en_pregunta(correctas[0], pregunta) \
            and not all(_en_pregunta(o["texto"], pregunta) for o in opciones):
        errores.append("la respuesta correcta está en la pregunta")
    return errores


def validar_trivia(trivia, texto_articulo):
    """Veredicto de código para una trivia (sin el filtro de duplicados,
    que depende de las trivias ya guardadas: ver duplicados.py)."""
    errores_estructura = validar_estructura(trivia)
    evidencia = validar_evidencia(
        trivia.get("evidencia") if isinstance(trivia, dict) else None,
        texto_articulo,
    )
    return {
        "estructura": not errores_estructura,
        "errores_estructura": errores_estructura,
        "evidencia_exacta": evidencia["exacta"],
        "evidencia": evidencia["normalizada"],
        "enunciado": not (errores_enunciado := validar_enunciado(trivia)),
        "errores_enunciado": errores_enunciado,
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Uso: python validar.py trivia.json articulo.txt")
    with open(sys.argv[1], encoding="utf-8") as f:
        trivia = json.load(f)
    with open(sys.argv[2], encoding="utf-8") as f:
        texto = f.read()
    print(json.dumps(validar_trivia(trivia, texto), ensure_ascii=False, indent=2))
