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
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Uso: python validar.py trivia.json articulo.txt")
    with open(sys.argv[1], encoding="utf-8") as f:
        trivia = json.load(f)
    with open(sys.argv[2], encoding="utf-8") as f:
        texto = f.read()
    print(json.dumps(validar_trivia(trivia, texto), ensure_ascii=False, indent=2))
