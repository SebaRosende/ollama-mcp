"""Guardar dos veces la misma pregunta en un lote no pisa la que ya estaba."""
from agente import tools
from almacen import db
from tests.test_agente_tools import ARCHIVO, entorno, trivia  # noqa: F401


def guardar(conn, **extra):
    return tools.evaluar_y_guardar(conn, trivia(**extra), ARCHIVO, lote_id="L1")


def test_repetir_el_guardado_no_la_rechaza_como_duplicada_de_si_misma(entorno):
    primera = guardar(entorno)
    antes = db.obtener_trivia(entorno, primera["id"])
    segunda = guardar(entorno)
    assert segunda["id"] == primera["id"]
    assert segunda["estado"] == "pendiente" and segunda["motivo_rechazo"] is None
    assert db.obtener_trivia(entorno, primera["id"]) == antes


def test_repetir_el_guardado_no_revive_la_que_rechazo_el_revisor(entorno):
    primera = guardar(entorno)
    veredicto = {"sustenta_respuesta": False, "unica_correcta": True, "motivo": "no sustenta"}
    db.guardar_veredicto_revisor(entorno, primera["id"], veredicto, "modelo", "openrouter")
    segunda = guardar(entorno)
    assert segunda["estado"] == "rechazada"
    assert db.obtener_trivia(entorno, primera["id"])["veredicto_revisor"]["motivo"] == "no sustenta"


def test_la_rechazada_por_codigo_se_puede_corregir(entorno):
    primera = guardar(entorno, evidencia="fueron campeonas en 2002")
    assert primera["estado"] == "rechazada"
    segunda = guardar(entorno)
    assert segunda["id"] == primera["id"] and segunda["estado"] == "pendiente"
