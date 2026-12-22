"""T3: revisión con el middleware de reflexión RubricMiddleware de DeepAgents."""

from deepagents.middleware import RubricMiddleware

from agente import config, revisor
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


def crear_middleware_rubrica(
    proveedor_gen=None,
    proveedor_rev=None,
    max_iterations=None,
    on_evaluation=None,
    model=None,
):
    """Construye RubricMiddleware usando un proveedor distinto al generador."""
    proveedor = proveedor_rev or config.proveedor_evaluador_distinto(proveedor_gen)
    modelo = model or config.modelo_revisor(proveedor)
    nombre_modelo = (
        config.MODELO_REV if proveedor == "openrouter" else config.MODELO_REV_RESPALDO
    )
    mw = RubricMiddleware(
        model=modelo,
        max_iterations=max_iterations or config.RUBRICA_MAX_ITERACIONES,
        on_evaluation=on_evaluation,
    )
    return mw, proveedor, nombre_modelo


def persistir_evaluacion(conn, trivia_id, evaluacion, proveedor, modelo, leer_fn=None):
    """Guarda el veredicto de la rúbrica en SQLite; si hubo error del juez, cae a revisor.py."""
    if evaluacion and evaluacion.get("result") != "grader_error":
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
