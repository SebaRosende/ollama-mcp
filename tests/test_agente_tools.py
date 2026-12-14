import json

import pytest

from agente import config, tools
from agente.generar import elegir_temas
from almacen import db

TEXTO = "Las Leonas ganaron la Copa Mundial de Hockey en 2002 en Perth."


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    articulos = tmp_path / "datos" / "articulos"
    articulos.mkdir(parents=True)
    (articulos / "Las_Leonas__rev1.json").write_text(json.dumps({
        "titulo": "Las Leonas", "url": "https://es.wikipedia.org/wiki/Las_Leonas",
        "revision_id": 1, "texto": TEXTO,
    }), encoding="utf-8")
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(config, "ARTICULOS", articulos)
    conn = db.conectar(tmp_path / "t.db")
    yield conn
    conn.close()


def trivia(**extra):
    return {
        "tema": "deportes", "subtema": "hockey", "dificultad": "media",
        "pregunta": "¿En qué año ganaron Las Leonas su primer Mundial?",
        "opciones": [
            {"texto": "2002", "correcta": True}, {"texto": "1998", "correcta": False},
            {"texto": "2006", "correcta": False}, {"texto": "2010", "correcta": False},
        ],
        "explicacion": "Ganaron en Perth en 2002.",
        "evidencia": "ganaron la Copa Mundial de Hockey en 2002", **extra,
    }


ARCHIVO = "datos/articulos/Las_Leonas__rev1.json"


def test_valida_mezcla_y_guarda_pendiente(entorno):
    r = tools.evaluar_y_guardar(entorno, trivia(), ARCHIVO, lote_id="L1")
    assert r["estado"] == "pendiente"
    guardada = db.obtener_trivia(entorno, r["id"])
    assert guardada["semilla"] is not None
    assert guardada["opciones"][guardada["correcta_idx"]]["texto"] == "2002"
    assert guardada["revision_id"] == 1 and guardada["lote_id"] == "L1"


def test_parafrasis_se_guarda_rechazada_con_motivo(entorno):
    r = tools.evaluar_y_guardar(entorno, trivia(evidencia="fueron campeonas en 2002"), ARCHIVO)
    assert r["estado"] == "rechazada"
    assert "evidencia" in r["motivo_rechazo"]
    assert db.obtener_trivia(entorno, r["id"])["semilla"] is None


def test_duplicada_se_rechaza(entorno):
    tools.evaluar_y_guardar(entorno, trivia(), ARCHIVO, lote_id="L1")
    r = tools.evaluar_y_guardar(entorno, trivia(), ARCHIVO, lote_id="L2")
    assert r["estado"] == "rechazada" and "duplicada" in r["motivo_rechazo"]


def test_archivo_fuera_de_articulos(entorno):
    with pytest.raises(ValueError):
        tools.evaluar_y_guardar(entorno, trivia(), "../.env")


def test_tool_devuelve_error_legible_con_json_invalido(entorno, tmp_path):
    registrar = tools.crear_tools(tmp_path / "t.db", "L1")[0]
    salida = json.loads(registrar.invoke({"trivia_json": "{no", "archivo": ARCHIVO, "tema_id": 1}))
    assert "JSON inválido" in salida["error"]


def test_elegir_temas_varia_deportes_y_saltea_usados():
    temas = [
        {"id": i, "deporte": d, "prioridad": 1}
        for i, d in enumerate(["fútbol"] * 6 + ["hockey", "tenis", "rugby"])
    ]
    elegidos = elegir_temas(temas, usados={6}, n=3, semilla=1)
    assert len({t["deporte"] for t in elegidos}) == 3
    assert all(t["id"] != 6 for t in elegidos)
    assert elegidos == elegir_temas(temas, usados={6}, n=3, semilla=1)
