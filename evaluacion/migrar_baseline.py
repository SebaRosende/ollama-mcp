"""Importa las trivias del baseline (datos/resultados_trivia.json) a la base
SQLite (datos/trivias.db), con el veredicto de los validadores nuevos, y
regenera el export datos/trivias.jsonl.

- No modifica resultados_trivia.json ni mezcla las opciones: el baseline se
  mide tal como se generó (incluido el sesgo de posición).
- Es idempotente: reemplaza solo las trivias con origen "baseline" y conserva
  las del agente. Ojo: borrar el baseline borra también sus etiquetas humanas,
  así que no se vuelve a correr una vez que se empezó a etiquetar.

    python evaluacion/migrar_baseline.py
"""

import hashlib
import json
from datetime import datetime, timedelta, timezone

from comun import DATOS, TRIVIAS_DB, TRIVIAS_JSONL  # primero: arma el sys.path
from almacen import db  # noqa: E402
from duplicados import UMBRAL_DEFECTO, buscar_duplicado
from validar import validar_trivia

ENTRADA = DATOS / "resultados_trivia.json"
ARTICULOS = DATOS / "wikipedia"
ORIGEN_FECHAS = datetime(2026, 1, 1, tzinfo=timezone.utc)

# Estados del baseline → estados nuevos.
# "aprobada_automaticamente" no pasó por revisión humana.
ESTADOS = {
    "aprobada": "aprobada",
    "aprobada_automaticamente": "a_revision",
    "error": "rechazada",
}


def cargar_articulo(archivo):
    ruta = ARTICULOS / archivo
    if not ruta.exists():
        return None
    return json.loads(ruta.read_text(encoding="utf-8"))


def motivo_rechazo(registro, veredicto, duplicado):
    if registro.get("estado") == "error":
        return registro.get("error") or "error de generación"
    motivos = list(veredicto["errores_estructura"])
    if not veredicto["evidencia"]:
        motivos.append("la evidencia no está en el artículo")
    if duplicado["duplicada"]:
        motivos.append(f"duplicada ({duplicado['similitud']:.0%}): {duplicado['contra']}")
    return "; ".join(motivos) or None


def convertir(registro, preguntas_previas, indice):
    articulo = cargar_articulo(registro["archivo"])
    texto = articulo["texto"] if articulo else ""
    veredicto = validar_trivia(registro, texto)
    if articulo is None:
        veredicto["errores_estructura"].append("artículo no disponible")

    pregunta = registro.get("pregunta")
    if pregunta:
        duplicado = buscar_duplicado(pregunta, preguntas_previas, UMBRAL_DEFECTO)
    else:
        duplicado = {"duplicada": False, "similitud": 0.0, "contra": None}
    veredicto["duplicado"] = not duplicado["duplicada"]  # True = pasa el filtro
    veredicto["similitud_max"] = duplicado["similitud"]

    opciones = registro.get("opciones")
    correctas = [i for i, o in enumerate(opciones or []) if o.get("correcta") is True]
    estado = ESTADOS.get(registro.get("estado"), "a_revision")

    # El índice evita choques si el baseline repite archivo y pregunta.
    clave = f"{indice}|{registro['archivo']}|{pregunta or ''}"
    return {
        "id": "baseline-" + hashlib.sha1(clave.encode("utf-8")).hexdigest()[:12],
        "origen": "baseline",
        "archivo": registro["archivo"],
        "titulo": registro.get("titulo"),
        "url": articulo.get("url") if articulo else None,
        "revision_id": None,  # el recolector viejo no la guardaba
        "categoria": registro.get("categoria"),
        "tema": registro.get("tema"),
        "subtema": registro.get("subtema"),
        "pregunta": pregunta,
        "opciones": opciones,
        "correcta_idx": correctas[0] if len(correctas) == 1 else None,
        "evidencia": registro.get("evidencia"),
        "explicacion": registro.get("explicacion"),
        "proveedor_gen": registro.get("proveedor"),
        "modelo_gen": registro.get("modelo"),
        "proveedor_rev": None,
        "veredicto_codigo": veredicto,
        "veredicto_revisor": None,
        "estado": estado,
        "estado_original": registro.get("estado"),
        "motivo_rechazo": motivo_rechazo(registro, veredicto, duplicado),
        "dificultad_llm": registro.get("dificultad"),
        "dificultad_revisor": None,
        "semilla": None,  # el baseline no mezclaba
        # Fecha ficticia que conserva el orden original del baseline.
        "creado_en": (ORIGEN_FECHAS + timedelta(seconds=indice)).isoformat(),
        "timestamps": {"revisado_en": registro.get("revisado_en")},
    }


def main():
    baseline = json.loads(ENTRADA.read_text(encoding="utf-8"))

    convertidos = []
    preguntas_previas = []
    for indice, registro in enumerate(baseline):
        convertidos.append(convertir(registro, preguntas_previas, indice))
        if registro.get("estado") != "error" and registro.get("pregunta"):
            preguntas_previas.append(registro["pregunta"])

    conn = db.conectar(TRIVIAS_DB)
    try:
        etiquetadas = conn.execute(
            "SELECT COUNT(*) FROM etiquetas e JOIN trivias t ON t.id = e.trivia_id"
            " WHERE t.origen = 'baseline'"
        ).fetchone()[0]
        if etiquetadas:
            raise SystemExit("El baseline ya tiene etiquetas humanas: no se re-migra para no borrarlas.")
        db.borrar_origen(conn, "baseline")
        for registro in convertidos:
            db.guardar_trivia(conn, registro)
        total = db.exportar_jsonl(conn, TRIVIAS_JSONL)
    finally:
        conn.close()

    print(f"Baseline migrado: {len(convertidos)} trivias → {TRIVIAS_DB.relative_to(DATOS.parent)}")
    print(f"Export: {total} trivias en total → {TRIVIAS_JSONL.relative_to(DATOS.parent)}")


if __name__ == "__main__":
    main()
