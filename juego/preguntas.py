"""Preguntas del juego: las trivias que el usuario marcó «Publicar». Solo lectura, sin LLM."""

import json
import sqlite3
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "datos" / "trivias.db"


def convertir(fila):
    """Fila de la base -> pregunta del juego, o None si no cumple lo mínimo."""
    opciones = json.loads(fila["opciones"] or "[]")
    correctas = [i for i, o in enumerate(opciones) if o.get("correcta") is True]
    if len(opciones) != 4 or len(correctas) != 1 or not fila["evidencia"] or not fila["revision_id"]:
        return None
    deporte = fila["deporte"] or "multideporte"
    return {
        "id": fila["id"],
        "deporte": deporte[0].upper() + deporte[1:],
        "pregunta": fila["pregunta"],
        "opciones": [o["texto"] for o in opciones],
        "correcta": correctas[0],
        "explicacion": fila["explicacion"] or "",
        "evidencia": fila["evidencia"],
        "titulo": fila["titulo"],
        "url": f"https://es.wikipedia.org/w/index.php?oldid={int(fila['revision_id'])}",
    }


def publicadas(base=BASE):
    if not Path(base).exists():
        raise SystemExit("Falta datos/trivias.db: corré primero `python -m almacen.importar`.")
    conn = sqlite3.connect(f"{Path(base).resolve().as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        filas = conn.execute("""
            SELECT t.* FROM trivias t
            JOIN etiquetas e ON e.trivia_id = t.id AND e.ronda = 'principal' AND e.publicable = 1
            WHERE t.origen = 'agente' AND t.estado IN ('a_revision', 'aprobada')
            ORDER BY t.id""").fetchall()
    finally:
        conn.close()
    return [p for p in map(convertir, filas) if p]
