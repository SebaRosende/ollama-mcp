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


UMBRAL_EVIDENCIA = 0.80
UMBRAL_PREGUNTA_PALABRAS = 0.60
PALABRAS_VACIAS = frozenset("""
a al ante cada como con cual cuales cuando cuantos cuantas de del desde donde durante
el ella ellos en entre era es esta este fue fueron ha han hasta la las le lo los mas
para pero por que quien quienes se segun ser si sin sobre su sus un una uno unos y ya
ano anos
""".split())


def respuesta_correcta(trivia):
    """Texto de la opción correcta: por `correcta_idx` o por la marca `correcta`."""
    opciones = trivia.get("opciones") or []
    idx = trivia.get("correcta_idx")
    if isinstance(idx, int) and 0 <= idx < len(opciones):
        opcion = opciones[idx]
        return opcion.get("texto") if isinstance(opcion, dict) else str(opcion)
    marcadas = [o for o in opciones if isinstance(o, dict) and o.get("correcta") is True]
    return marcadas[0].get("texto") if len(marcadas) == 1 else None


def _palabras(texto):
    return {p for p in normalizar_pregunta(texto or "").split() if p not in PALABRAS_VACIAS}


def mismo_hecho(nueva, otra):
    """Regla por código: ¿`nueva` pregunta el mismo hecho que `otra`?

    Exige la misma respuesta correcta (normalizada) y además alguna de estas:
    - mismo artículo (`titulo`), aunque la evidencia y la pregunta sean otras;
    - evidencias casi iguales (una contiene a la otra o se parecen >= 80 %);
    - preguntas que comparten >= 60 % de sus palabras con contenido
      (sin contar palabras vacías ni "año": con 50 % se confundían, por
      ejemplo, "¿En qué año se fundó Boca?" y "… Independiente?", ambas 1905).
    Devuelve el motivo (str) si es el mismo hecho, o None.
    """
    r1 = normalizar_pregunta(respuesta_correcta(nueva) or "")
    r2 = normalizar_pregunta(respuesta_correcta(otra) or "")
    if not r1 or r1 != r2:
        return None
    e1 = normalizar_pregunta(nueva.get("evidencia") or "")
    e2 = normalizar_pregunta(otra.get("evidencia") or "")
    if e1 and e2 and (
        e1 in e2 or e2 in e1 or SequenceMatcher(None, e1, e2).ratio() >= UMBRAL_EVIDENCIA
    ):
        return "misma respuesta y misma evidencia"
    p1, p2 = _palabras(nueva.get("pregunta")), _palabras(otra.get("pregunta"))
    if p1 and p2 and len(p1 & p2) / len(p1 | p2) >= UMBRAL_PREGUNTA_PALABRAS:
        return "misma respuesta y pregunta equivalente"
    if nueva.get("titulo") and nueva.get("titulo") == otra.get("titulo"):
        return "misma respuesta y mismo artículo"
    return None


def buscar_mismo_hecho(nueva, candidatas):
    """Primera candidata que pregunta el mismo hecho: {"motivo", "contra"} o None."""
    for otra in candidatas:
        motivo = mismo_hecho(nueva, otra)
        if motivo:
            return {"motivo": motivo, "contra": otra.get("pregunta")}
    return None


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
