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


def test_leer_articulo_acepta_nombre_de_archivo(entorno):
    assert tools.leer_articulo("Las_Leonas__rev1.json")["titulo"] == "Las Leonas"


def test_parafrasis_se_guarda_rechazada_con_motivo(entorno):
    r = tools.evaluar_y_guardar(entorno, trivia(evidencia="fueron campeonas en 2002"), ARCHIVO)
    assert r["estado"] == "rechazada"
    assert "evidencia" in r["motivo_rechazo"]
    assert db.obtener_trivia(entorno, r["id"])["semilla"] is None


def test_duplicada_se_rechaza(entorno):
    tools.evaluar_y_guardar(entorno, trivia(), ARCHIVO, lote_id="L1")
    r = tools.evaluar_y_guardar(entorno, trivia(), ARCHIVO, lote_id="L2")
    assert r["estado"] == "rechazada" and "duplicada" in r["motivo_rechazo"]


def test_nueva_version_no_se_compara_con_su_familia(entorno):
    original = tools.evaluar_y_guardar(entorno, trivia(), ARCHIVO, lote_id="L-original")
    entorno.execute(
        "UPDATE trivias SET estado = 'a_revision' WHERE id = ?",
        (original["id"],),
    )
    db.guardar_etiqueta(
        entorno, original["id"], False, motivo="redaccion",
    )

    version = tools.evaluar_y_guardar(
        entorno,
        trivia(),
        ARCHIVO,
        lote_id="L-version",
        version_de=original["id"],
    )
    hermana = tools.evaluar_y_guardar(
        entorno,
        trivia(),
        ARCHIVO,
        lote_id="L-hermana",
        version_de=original["id"],
    )

    assert version["estado"] == "pendiente"
    assert hermana["estado"] == "pendiente"
    assert db.obtener_trivia(entorno, version["id"])["version_de"] == original["id"]
    assert db.etiquetas(entorno)[original["id"]]["motivo"] == "redaccion"


def test_nueva_version_sigue_comparandose_con_trivias_ajenas(entorno):
    original = tools.evaluar_y_guardar(entorno, trivia(), ARCHIVO, lote_id="L-original")
    entorno.execute(
        "UPDATE trivias SET estado = 'a_revision' WHERE id = ?",
        (original["id"],),
    )
    db.guardar_etiqueta(
        entorno, original["id"], False, motivo="redaccion",
    )
    db.guardar_trivia(entorno, {
        "id": "otra-trivia",
        "origen": "agente",
        "estado": "a_revision",
        "pregunta": trivia()["pregunta"],
    })

    version = tools.evaluar_y_guardar(
        entorno,
        trivia(),
        ARCHIVO,
        lote_id="L-version",
        version_de=original["id"],
    )

    assert version["estado"] == "rechazada"
    assert "duplicada" in version["motivo_rechazo"]


def test_familia_de_versiones_incluye_ancestros_y_descendientes(entorno):
    db.guardar_trivia(entorno, {
        "id": "original",
        "origen": "agente",
        "estado": "a_revision",
    })
    db.guardar_trivia(entorno, {
        "id": "version-1",
        "origen": "agente",
        "estado": "a_revision",
        "version_de": "original",
    })
    db.guardar_trivia(entorno, {
        "id": "version-2",
        "origen": "agente",
        "estado": "a_revision",
        "version_de": "version-1",
    })
    db.guardar_trivia(entorno, {
        "id": "hermana",
        "origen": "agente",
        "estado": "a_revision",
        "version_de": "original",
    })

    assert db.familia_versiones(entorno, "version-1") == {
        "original",
        "version-1",
        "version-2",
        "hermana",
    }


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


# ------------------------------------------------------------------ T0b

def test_mismo_hecho_con_otra_redaccion_se_rechaza(entorno):
    primera = tools.evaluar_y_guardar(entorno, trivia(), ARCHIVO, lote_id="L1")
    assert primera["estado"] == "pendiente"
    otra = trivia(pregunta="¿Cuándo consiguieron Las Leonas su primera Copa Mundial de Hockey?")
    r = tools.evaluar_y_guardar(entorno, otra, ARCHIVO, lote_id="L2")
    assert r["estado"] == "rechazada"
    assert r["veredicto_codigo"]["duplicado"] is True  # no es copia literal…
    assert r["veredicto_codigo"]["hecho_nuevo"] is False  # …pero es el mismo hecho
    assert r["motivo_rechazo"].startswith("mismo hecho (misma respuesta y misma evidencia)")


def test_otro_hecho_del_mismo_articulo_pasa(entorno):
    tools.evaluar_y_guardar(entorno, trivia(), ARCHIVO, lote_id="L1")
    otra = trivia(
        pregunta="¿En qué ciudad ganaron Las Leonas la Copa Mundial de Hockey de 2002?",
        opciones=[
            {"texto": "Perth", "correcta": True}, {"texto": "Sídney", "correcta": False},
            {"texto": "Utrecht", "correcta": False}, {"texto": "Madrid", "correcta": False},
        ],
        evidencia="en 2002 en Perth",
    )
    r = tools.evaluar_y_guardar(entorno, otra, ARCHIVO, lote_id="L2")
    assert r["estado"] == "pendiente", r["motivo_rechazo"]


def test_tool_informar_tema_agotado(entorno, tmp_path):
    csv = tmp_path / "temas.csv"
    csv.write_text("tema,deporte,tipo,ambito,prioridad\nLas Leonas,hockey,seleccion,local,1\n", encoding="utf-8")
    db.importar_temas(entorno, csv)
    informar = {t.name: t for t in tools.crear_tools(tmp_path / "t.db", "L1")}["informar_tema_agotado"]
    salida = json.loads(informar.invoke({"tema_id": 1, "motivo": "artículo corto"}))
    assert salida["estado"] == "agotado"
    tema = db.obtener_tema(entorno, 1)
    assert tema["estado"] == "agotado" and tema["motivo_agotado"] == "agente: artículo corto"
    assert "error" in json.loads(informar.invoke({"tema_id": 99, "motivo": "x"}))


def test_elegir_temas_saltea_agotados_y_prefiere_los_menos_usados():
    temas = [
        {"id": 1, "deporte": "fútbol", "prioridad": 1, "n_trivias": 50},
        {"id": 2, "deporte": "fútbol", "prioridad": 1, "n_trivias": 0},
        {"id": 3, "deporte": "fútbol", "prioridad": 1, "n_trivias": 0, "estado": "agotado"},
    ]
    elegidos = [elegir_temas(temas, set(), 1, semilla)[0]["id"] for semilla in range(200)]
    assert 3 not in elegidos
    assert elegidos.count(2) > elegidos.count(1) * 10


def test_pedido_lista_lo_ya_preguntado_y_los_rechazos(entorno, tmp_path):
    from agente.generar import armar_pedido

    csv = tmp_path / "temas.csv"
    csv.write_text("tema,deporte,tipo,ambito,prioridad\nLas Leonas,hockey,seleccion,local,1\n", encoding="utf-8")
    db.importar_temas(entorno, csv)
    tools.evaluar_y_guardar(entorno, trivia(), ARCHIVO, tema_id=1, lote_id="L1")
    tools.evaluar_y_guardar(entorno, trivia(evidencia="fueron campeonas"), ARCHIVO, tema_id=1, lote_id="L2")
    pedido = armar_pedido(entorno, db.temas_disponibles(entorno))
    assert "tema_id=1: Las Leonas" in pedido
    assert "Ya preguntado de este tema" in pedido
    assert "¿En qué año ganaron Las Leonas su primer Mundial? → 2002" in pedido
    assert "Errores recientes" in pedido and "evidencia no aparece textual" in pedido
    assert "informar_tema_agotado" in pedido
