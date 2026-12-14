from types import SimpleNamespace

from agente import revisor
from almacen import db


def registro_pendiente():
    return {
        "id": "t1",
        "origen": "agente",
        "estado": "pendiente",
        "archivo": "articulo.json",
        "pregunta": "¿Cuál es la respuesta?",
        "opciones": [{"texto": "A", "correcta": True}],
        "correcta_idx": 0,
        "evidencia": "La respuesta es A.",
        "explicacion": "El texto indica A.",
    }


def test_revisor_devuelve_salida_estructurada(monkeypatch):
    esperado = {
        "sustenta_respuesta": True,
        "unica_correcta": True,
        "ambiguedad": None,
        "dificultad_sugerida": "facil",
        "motivo": "La evidencia es suficiente.",
    }

    class RevisorFalso:
        def invoke(self, mensaje):
            assert "La respuesta es A." in mensaje
            return SimpleNamespace(model_dump=lambda: esperado)

    monkeypatch.setattr(revisor, "crear_revisor", lambda *args: RevisorFalso())
    resultado = revisor.revisar_trivia(
        registro_pendiente(), {"texto": "La respuesta es A."}
    )

    assert resultado == esperado


def test_guardar_veredicto_aprueba_para_revision(tmp_path):
    conn = db.conectar(tmp_path / "trivias.db")
    db.guardar_trivia(conn, registro_pendiente())
    veredicto = {
        "sustenta_respuesta": True,
        "unica_correcta": True,
        "ambiguedad": None,
        "dificultad_sugerida": "media",
        "motivo": "Correcta.",
    }

    db.guardar_veredicto_revisor(conn, "t1", veredicto, "gpt-5.4-mini")
    resultado = db.obtener_trivia(conn, "t1")

    assert resultado["estado"] == "a_revision"
    assert resultado["proveedor_rev"] == "openrouter"
    assert resultado["veredicto_revisor"] == veredicto
    assert resultado["dificultad_revisor"] == "media"


def test_guardar_veredicto_rechaza(tmp_path):
    conn = db.conectar(tmp_path / "trivias.db")
    db.guardar_trivia(conn, registro_pendiente())
    veredicto = {
        "sustenta_respuesta": False,
        "unica_correcta": True,
        "ambiguedad": None,
        "dificultad_sugerida": "dificil",
        "motivo": "La evidencia no sustenta la opción.",
    }

    db.guardar_veredicto_revisor(conn, "t1", veredicto, "gpt-5.4-mini")
    resultado = db.obtener_trivia(conn, "t1")

    assert resultado["estado"] == "rechazada"
    assert resultado["motivo_rechazo"] == veredicto["motivo"]
