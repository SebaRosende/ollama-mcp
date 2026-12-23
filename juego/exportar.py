"""Exporta a juego/datos/preguntas.json las trivias que el usuario marcó «Publicar».

    python -m juego.exportar

Lee la base en solo lectura. No llama a ningún LLM (docs/SPEC_front_trivia.md, 7).
"""

import json
import sqlite3
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "datos" / "trivias.db"
SALIDA = RAIZ / "juego" / "datos" / "preguntas.json"
MIN_GRUPO = 20

GRUPOS = {
    "futbol": ("Fútbol", ["fútbol", "futsal", "fútbol playa", "fútbol para ciegos", "fútbol-tenis"]),
    "basquet": ("Básquet", ["básquet", "básquet adaptado"]),
    "rugby": ("Rugby", ["rugby"]),
    "raquetas": ("Tenis y raquetas", [
        "tenis", "tenis adaptado", "tenis de mesa", "tenis de mesa adaptado", "pádel", "squash",
        "bádminton", "pickleball", "pelota paleta", "pelota vasca"]),
    "hockey": ("Hockey", ["hockey", "hockey sobre patines", "hockey sobre hielo"]),
    "voley": ("Vóley", ["vóley", "vóley adaptado", "vóley de playa"]),
    "motor": ("Motor", ["automovilismo", "motociclismo", "karting", "cuatriciclos", "automodelismo"]),
    "combate": ("Combate", [
        "boxeo", "judo", "jiu-jitsu", "karate", "taekwondo", "lucha", "muay thai", "kung-fu",
        "aikido", "artes marciales", "capoeira", "esgrima", "defensa personal"]),
    "agua": ("Agua", [
        "natación", "natación adaptada", "waterpolo", "remo", "canotaje", "vela", "surf",
        "windsurf", "kitesurf", "buceo", "gimnasia acuática"]),
    "pista": ("Atletismo y ciclismo", [
        "atletismo", "atletismo paralímpico", "running", "ciclismo", "BMX", "triatlón", "acuatlón"]),
}
GRUPO_DE = {deporte: clave for clave, (_, deportes) in GRUPOS.items() for deporte in deportes}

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
        "grupo": GRUPO_DE.get(deporte),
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
    totales = Counter(p["grupo"] for p in preguntas)
    grupos = [{"id": clave, "nombre": nombre, "total": totales[clave]}
              for clave, (nombre, _) in GRUPOS.items() if totales[clave] >= MIN_GRUPO]
    salida = Path(salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps({"grupos": grupos, "preguntas": preguntas}, ensure_ascii=False, indent=1),
                      encoding="utf-8")
    return grupos, preguntas, len(filas) - len(preguntas)


if __name__ == "__main__":
    grupos, preguntas, descartadas = exportar()
    print(f"{len(preguntas)} preguntas exportadas, {descartadas} descartadas por datos incompletos.")
    for g in grupos:
        print(f"  {g['nombre']}: {g['total']}")
