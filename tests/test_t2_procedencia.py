"""Tests de T2: procedencia real de modelo/proveedor y campo mismo_proveedor."""

import sqlite3
from types import SimpleNamespace

from langchain_core.messages import AIMessage

from agente import reanudar, revisor, tools
from almacen import db
from evaluacion import evaluar


def test_revisor_usa_modelo_real_de_metadatos(monkeypatch):
    esperado = {
        "sustenta_respuesta": True,
        "unica_correcta": True,
        "ambiguedad": None,
        "dificultad_sugerida": "media",
        "motivo": "Correcta.",
    }

    class RevisorConRaw:
        def invoke(self, _):
            return {
                "raw": AIMessage(
                    content="{}",
                    response_metadata={"model_name": "qwen/qwen3-32b:free"},
                ),
                "parsed": SimpleNamespace(model_dump=lambda: esperado),
                "parsing_error": None,
            }

    monkeypatch.setattr(revisor, "crear_revisor", lambda *_: RevisorConRaw())
    veredicto, proveedor, modelo = revisor.revisar_trivia_con_metadatos(
        {"pregunta": "¿?"}, {"texto": "algo"}, proveedores=("openrouter",)
    )
    assert veredicto == esperado
    assert proveedor == "openrouter"
    assert modelo == "qwen/qwen3-32b:free"


def test_revisor_sin_metadato_guarda_desconocido(monkeypatch):
    class RevisorSinMeta:
        def invoke(self, _):
            return {
                "raw": AIMessage(content="{}", response_metadata={}),
                "parsed": SimpleNamespace(
                    model_dump=lambda: {
                        "sustenta_respuesta": True,
                        "unica_correcta": True,
                        "ambiguedad": None,
                        "dificultad_sugerida": "facil",
                        "motivo": "OK",
                    }
                ),
                "parsing_error": None,
            }

    monkeypatch.setattr(revisor, "crear_revisor", lambda *_: RevisorSinMeta())
    _, _, modelo = revisor.revisar_trivia_con_metadatos(
        {"pregunta": "¿?"}, {"texto": "algo"}, proveedores=("groq",)
    )
    assert modelo == "desconocido"


def test_procedencia_desde_estado_hitl():
    msg_mcp = AIMessage(
        content="",
        tool_calls=[{"name": "obtener_articulo", "args": {}, "id": "1"}],
        response_metadata={"model_name": "gemini-3.5-flash-lite"},
    )
    msg_reg = AIMessage(
        content="",
        tool_calls=[{"name": "registrar_trivia", "args": {}, "id": "2"}],
        response_metadata={"model_name": "qwen/qwen3-32b:free"},
    )
    estado = SimpleNamespace(values={"messages": [msg_mcp, msg_reg]})
    prov, modelo = reanudar.procedencia_desde_estado(estado)
    assert prov == "openrouter"
    assert modelo == "qwen/qwen3-32b:free"


def test_evaluar_y_guardar_modelo_gen_y_desconocido(tmp_path, monkeypatch):
    art_dir = tmp_path / "articulos"
    art_dir.mkdir()
    (art_dir / "Art__rev1.json").write_text(
        '{"titulo": "Art", "url": "https://x", "revision_id": 1, '
        '"texto": "Lionel Messi ganó ocho Balones de Oro."}',
        encoding="utf-8",
    )
    monkeypatch.setattr(tools.config, "ARTICULOS", art_dir)
    monkeypatch.setattr(tools.config, "ROOT", tmp_path)

    conn = db.conectar(tmp_path / "trivias.db")
    trivia = {
        "categoria": "Deportes",
        "tema": "Fútbol",
        "subtema": "Fútbol",
        "pregunta": "¿Cuántos Balones de Oro ganó Lionel Messi?",
        "opciones": [
            {"texto": "Ocho", "correcta": True},
            {"texto": "Siete", "correcta": False},
            {"texto": "Seis", "correcta": False},
            {"texto": "Cinco", "correcta": False},
        ],
        "evidencia": "Lionel Messi ganó ocho Balones de Oro.",
        "explicacion": "Dato del texto.",
        "dificultad": "facil",
    }

    r1 = tools.evaluar_y_guardar(
        conn, trivia, "Art__rev1.json", lote_id="l1",
        proveedor_gen="groq", modelo_gen="llama-3.3-70b-versatile",
    )
    assert db.obtener_trivia(conn, r1["id"])["modelo_gen"] == "llama-3.3-70b-versatile"

    r2 = tools.evaluar_y_guardar(
        conn,
        {**trivia, "pregunta": "¿Qué premio ganó Lionel Messi ocho veces?"},
        "Art__rev1.json",
        lote_id="l2",
        proveedor_gen="gemini",
        modelo_gen=None,
    )
    assert db.obtener_trivia(conn, r2["id"])["modelo_gen"] == "desconocido"


def test_migracion_y_calculo_mismo_proveedor(tmp_path):
    ruta = tmp_path / "vieja.db"
    conn_init = db.conectar(ruta)
    conn_init.execute("ALTER TABLE trivias DROP COLUMN mismo_proveedor")
    conn_init.execute(
        "INSERT INTO trivias (id, origen, estado, creado_en, proveedor_gen, proveedor_rev) "
        "VALUES ('a', 'agente', 'a_revision', '2026-01-01', 'groq', 'groq')"
    )
    conn_init.execute(
        "INSERT INTO trivias (id, origen, estado, creado_en, proveedor_gen, proveedor_rev) "
        "VALUES ('b', 'agente', 'a_revision', '2026-01-01', 'gemini', 'openrouter')"
    )
    conn_init.commit()
    conn_init.close()

    conn = db.conectar(ruta)
    assert db.obtener_trivia(conn, "a")["mismo_proveedor"] is True
    assert db.obtener_trivia(conn, "b")["mismo_proveedor"] is False

    # Al guardar veredicto sobre una nueva trivia, mismo_proveedor se actualiza solo
    db.guardar_trivia(conn, {
        "id": "c", "origen": "agente", "estado": "pendiente",
        "proveedor_gen": "openrouter", "modelo_gen": "m1",
    })
    assert db.obtener_trivia(conn, "c")["mismo_proveedor"] is None
    db.guardar_veredicto_revisor(
        conn, "c",
        {"sustenta_respuesta": True, "unica_correcta": True, "ambiguedad": None, "dificultad_sugerida": "facil", "motivo": "ok"},
        "m2", proveedor="openrouter",
    )
    assert db.obtener_trivia(conn, "c")["mismo_proveedor"] is True

    # evaluar.py reporta mismo_proveedor
    resumen = evaluar.tabla_brazo([
        {"pregunta": "p1", "veredicto_codigo": {}, "correcta_idx": 0, "estado": "a_revision", "mismo_proveedor": True},
        {"pregunta": "p2", "veredicto_codigo": {}, "correcta_idx": 1, "estado": "a_revision", "mismo_proveedor": False},
    ])
    assert resumen["mismo_proveedor"].startswith("1/2 = 50%")
