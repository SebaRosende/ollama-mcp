"""Detección de preguntas duplicadas o casi iguales.

Misma regla que el baseline (scripts/generar_lote.py): se normaliza la
pregunta (sin tildes, minúsculas, solo letras y números) y se compara con
SequenceMatcher contra las preguntas ya guardadas.

    python duplicados.py "¿Pregunta nueva?" trivias.jsonl
"""

import json
import re
import sys
import unicodedata
from difflib import SequenceMatcher

UMBRAL_DEFECTO = 0.90


def normalizar_pregunta(texto):
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    texto = re.sub(r"[^a-zA-Z0-9]+", " ", texto.lower())
    return " ".join(texto.split())


def buscar_duplicado(pregunta, existentes, umbral=UMBRAL_DEFECTO):
    """Compara `pregunta` con una lista de preguntas (str).

    Devuelve {"duplicada": bool, "similitud": float, "contra": str|None} con la
    más parecida (la primera que llegue al umbral).
    """
    normalizada = normalizar_pregunta(pregunta)
    mejor = {"duplicada": False, "similitud": 0.0, "contra": None}
    for existente in existentes:
        otra = normalizar_pregunta(existente)
        similitud = 1.0 if otra == normalizada else SequenceMatcher(
            None, normalizada, otra
        ).ratio()
        if similitud >= umbral:
            return {"duplicada": True, "similitud": round(similitud, 4), "contra": existente}
        if similitud > mejor["similitud"]:
            mejor = {"duplicada": False, "similitud": round(similitud, 4), "contra": existente}
    return mejor


ESTADOS_QUE_CUENTAN = ("pendiente", "aprobada", "a_revision")


def preguntas_de(registros, estados=ESTADOS_QUE_CUENTAN):
    """Preguntas de una lista de trivias (dicts) que cuentan para duplicados
    (las rechazadas no bloquean una pregunta nueva)."""
    return [
        r["pregunta"] for r in registros
        if r.get("estado") in estados and r.get("pregunta")
    ]


def preguntas_guardadas(ruta_jsonl, estados=ESTADOS_QUE_CUENTAN):
    """Igual que preguntas_de, leyendo un .jsonl (el export de la base)."""
    with open(ruta_jsonl, encoding="utf-8") as f:
        registros = [json.loads(linea) for linea in f if linea.strip()]
    return preguntas_de(registros, estados)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit('Uso: python duplicados.py "pregunta" trivias.jsonl')
    resultado = buscar_duplicado(sys.argv[1], preguntas_guardadas(sys.argv[2]))
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
