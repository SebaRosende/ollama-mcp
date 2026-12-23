"""Exporta a juego/datos/preguntas.json las trivias que el usuario marcó «Publicar».

    python -m juego.exportar

Lee la base en solo lectura. No llama a ningún LLM (docs/SPEC_front_trivia.md, 7).
"""

import json
import sqlite3
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "datos" / "trivias.db"
SALIDA = RAIZ / "juego" / "datos" / "preguntas.json"

# Superficie dibujada en juego/canchas.js. Lo que no figura usa la pista neutra.
SUPERFICIE_DE = {
    "fútbol": "futbol", "fútbol para ciegos": "futsal", "futsal": "futsal", "handball": "futsal",
    "rugby": "rugby", "tenis": "tenis", "tenis adaptado": "tenis",
    "básquet": "basquet", "básquet adaptado": "basquet", "vóley": "voley", "vóley adaptado": "voley",
    "hockey": "hockey", "natación": "pileta", "natación adaptada": "pileta",
    "boxeo": "ring", "judo": "tatami", "jiu-jitsu": "tatami", "karate": "tatami", "aikido": "tatami",
    "automovilismo": "asfalto", "motociclismo": "asfalto", "karting": "asfalto",
    "atletismo": "pista", "atletismo paralímpico": "pista",
}
TIPOS = {"deportista": "Deportista", "club": "Club", "torneo": "Torneo",
         "seleccion": "Selección", "disciplina": "Disciplina"}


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
        "superficie": SUPERFICIE_DE.get(deporte, "neutra"),
        "tipo_tema": TIPOS.get(fila["tipo"]),
        "pregunta": fila["pregunta"],
        "opciones": [o["texto"] for o in opciones],
        "correcta": correctas[0],
        "explicacion": fila["explicacion"] or "",
        "evidencia": fila["evidencia"],
        "fuente": {
            "titulo": fila["titulo"],
            "url_version": f"https://es.wikipedia.org/w/index.php?oldid={int(fila['revision_id'])}",
            "revision_id": int(fila["revision_id"]),
        },
    }


def exportar(base=BASE, salida=SALIDA):
    conn = sqlite3.connect(f"{Path(base).resolve().as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        filas = conn.execute("""
            SELECT t.*, temas.tipo FROM trivias t
            JOIN etiquetas e ON e.trivia_id = t.id AND e.ronda = 'principal' AND e.publicable = 1
            LEFT JOIN temas ON temas.id = t.tema_id
            WHERE t.origen = 'agente' AND t.estado IN ('a_revision', 'aprobada')
            ORDER BY t.id""").fetchall()
    finally:
        conn.close()
    preguntas = [p for p in map(convertir, filas) if p]
    salida = Path(salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps({"preguntas": preguntas}, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    return preguntas, len(filas) - len(preguntas)


if __name__ == "__main__":
    preguntas, descartadas = exportar()
    print(f"{len(preguntas)} preguntas exportadas, {descartadas} descartadas por datos incompletos.")
