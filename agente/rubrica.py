"""T3: revisión con el middleware de reflexión RubricMiddleware de DeepAgents.

El middleware corre cuando el agente termina, sobre la corrida entera. Cuando la
corrida es de un tema y hay una única trivia pendiente, el juez ve solo esa trivia
y su tramo del artículo, y el veredicto se guarda en ella. En los lotes más grandes
quedan `pendiente` para agente.revisar.
"""

import json

from deepagents.middleware import RubricMiddleware
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import HumanMessage

from agente import config, revisor
from agente.tools import leer_articulo
from almacen import db

RUBRICA_TRIVIAS = """Evaluá cada trivia generada con estos 2 criterios obligatorios:
1. Evidencia respalda la respuesta: la evidencia textual copiada del artículo sustenta de forma directa la opción marcada como correcta, sin inventar datos.
2. Única opción correcta: de las 4 opciones, exactamente una es correcta y ningún distractor es también verdadero ni ambiguo.
"""


def veredicto_desde_evaluacion(evaluacion):
    """Convierte un RubricEvaluation al esquema estructurado de revisor.py."""
    resultado = evaluacion.get("result")
    explicacion = (evaluacion.get("explanation") or "").strip() or f"Resultado rúbrica: {resultado}"
    criterios = evaluacion.get("criteria") or []
    unverified = bool(evaluacion.get("unverified"))

    if resultado == "satisfied" and not unverified:
        sustenta = True
        unica = True
    elif len(criterios) >= 2:
        sustenta = bool(criterios[0].get("passed"))
        unica = bool(criterios[1].get("passed"))
    else:
        sustenta = False
        unica = False

    return {
        "sustenta_respuesta": sustenta,
        "unica_correcta": unica,
        "ambiguedad": None if unica else explicacion,
        "dificultad_sugerida": "media",
        "motivo": explicacion,
        "rubrica_resultado": resultado,
    }


class _ModeloQueRespondio(BaseCallbackHandler):
    """Anota qué modelo contestó: con `route=fallback` puede no ser el configurado."""

    modelo = None

    def on_llm_end(self, response, **_):
        for generaciones in response.generations:
            for generacion in generaciones:
                nombre = revisor.modelo_desde_metadatos(getattr(generacion, "message", None))
                if nombre:
                    self.modelo = nombre


def trivia_de_la_corrida(ruta_db, lote_id):
    """La única pendiente de una corrida de un tema, o None."""
    conn = db.conectar(ruta_db)
    try:
        temas = conn.execute(
            "SELECT count(*) FROM lote_temas WHERE lote_id = ?", (lote_id,)).fetchone()[0]
        pendientes = db.listar_trivias(conn, lote_ids=[lote_id], estados=["pendiente"])
    finally:
        conn.close()
    return pendientes[0] if temas <= 1 and len(pendientes) == 1 else None


# El middleware recorta cada mensaje a 4000 caracteres: la trivia va primero.
FRAGMENTO_ARTICULO = 2500


def lo_que_ve_el_juez(ruta_db, lote_id):
    """Reemplaza la conversación por la trivia a juzgar y su contexto en el artículo."""

    def preparar(mensajes):
        trivia = trivia_de_la_corrida(ruta_db, lote_id)
        if trivia is None:
            return mensajes
        texto = leer_articulo(trivia["archivo"])["texto"]
        desde = max(0, texto.find(trivia.get("evidencia") or "") - 800)
        datos = {c: trivia.get(c) for c in ("pregunta", "opciones", "evidencia", "explicacion")}
        return [HumanMessage(content=(
            "Trivia a evaluar (la opción marcada como correcta tiene `correcta: true`):\n"
            f"{json.dumps(datos, ensure_ascii=False)}\n\n"
            f"Tramo del artículo:\n{texto[desde:desde + FRAGMENTO_ARTICULO]}"
        ))]

    return preparar


def guardar_en_lote(ruta_db, lote_id, proveedor, juez):
    """Callback on_evaluation que guarda el veredicto en la trivia de la corrida."""

    def al_evaluar(evaluacion):
        trivia = trivia_de_la_corrida(ruta_db, lote_id)
        if trivia is None:
            return
        conn = db.conectar(ruta_db)
        try:
            persistir_evaluacion(
                conn, trivia["id"], evaluacion, proveedor,
                juez.modelo or "desconocido", leer_fn=leer_articulo,
            )
        finally:
            conn.close()

    return al_evaluar


def crear_middleware_rubrica(
    proveedor_gen=None,
    proveedor_rev=None,
    max_iterations=None,
    on_evaluation=None,
    model=None,
    ruta_db=None,
    lote_id=None,
):
    """Construye RubricMiddleware usando un proveedor distinto al generador."""
    proveedor = proveedor_rev or config.proveedor_evaluador_distinto(proveedor_gen)
    modelo = model or config.modelo_revisor(proveedor)
    nombre_modelo = (
        config.MODELO_REV if proveedor == "openrouter" else config.MODELO_REV_RESPALDO
    )
    preparar = None
    if on_evaluation is None and lote_id:
        juez = _ModeloQueRespondio()
        modelo.callbacks = [juez]
        on_evaluation = guardar_en_lote(ruta_db, lote_id, proveedor, juez)
        preparar = lo_que_ve_el_juez(ruta_db, lote_id)
    mw = RubricMiddleware(
        model=modelo,
        max_iterations=max_iterations or config.RUBRICA_MAX_ITERACIONES,
        on_evaluation=on_evaluation,
        prepare_messages_for_grader=preparar,
    )
    return mw, proveedor, nombre_modelo


def persistir_evaluacion(conn, trivia_id, evaluacion, proveedor, modelo, leer_fn=None):
    """Guarda el veredicto de la rúbrica en SQLite; si el juez no pudo, cae a revisor.py."""
    if evaluacion and evaluacion.get("result") not in {"grader_error", "failed"}:
        veredicto = veredicto_desde_evaluacion(evaluacion)
        db.guardar_veredicto_revisor(conn, trivia_id, veredicto, modelo, proveedor)
        return veredicto, proveedor, modelo

    trivia = db.obtener_trivia(conn, trivia_id)
    if not trivia or not trivia.get("archivo") or not leer_fn:
        raise ValueError(f"No se pudo respaldar la revisión de {trivia_id}")
    articulo = leer_fn(trivia["archivo"])
    veredicto, prov_respaldo, mod_respaldo = revisor.revisar_trivia_con_metadatos(trivia, articulo)
    db.guardar_veredicto_revisor(conn, trivia_id, veredicto, mod_respaldo, prov_respaldo)
    return veredicto, prov_respaldo, mod_respaldo
