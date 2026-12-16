import asyncio
from types import SimpleNamespace

import pytest

from agente import regenerar as modulo_regenerar
from agente.regenerar import _familia_prompt, _prompt_sistema, regenerar_trivia
from almacen import db


def test_prompt_explica_motivo_sin_exigir_comentario():
    trivia = {
        "id": "original-1",
        "titulo": "Fabricio Oberto",
        "pregunta": "¿En qué fecha nació Fabricio Oberto?",
        "archivo": "Fabricio_Oberto__rev1.json",
    }

    pedido = _familia_prompt(trivia, "redaccion", None, None)
    sistema = _prompt_sistema("redaccion")

    assert '"motivo_humano": "redaccion"' in pedido
    assert '"archivo": "datos/articulos/Fabricio_Oberto__rev1.json"' in pedido
    assert "infiere qué parte necesita mejora" in pedido
    assert "etiqueta humana de la trivia original" in sistema
    assert "no solo el nombre del archivo" in sistema
    assert '"comentario_humano": null' in pedido


def test_no_permite_regenerar_una_trivia_publicable(tmp_path):
    ruta_db = tmp_path / "trivias.db"
    conn = db.conectar(ruta_db)
    db.guardar_trivia(conn, {
        "id": "publicable-1",
        "origen": "agente",
        "estado": "a_revision",
        "pregunta": "¿Pregunta?",
    })
    db.guardar_etiqueta(conn, "publicable-1", publicable=True)
    conn.close()

    with pytest.raises(ValueError, match="marcada No publicar"):
        asyncio.run(regenerar_trivia("publicable-1", "lote-regeneracion", ruta_db))


def test_no_permite_regenerar_trivia_de_otro_origen(tmp_path):
    ruta_db = tmp_path / "trivias.db"
    conn = db.conectar(ruta_db)
    db.guardar_trivia(conn, {
        "id": "baseline-1",
        "origen": "baseline",
        "estado": "a_revision",
        "pregunta": "¿Pregunta?",
    })
    db.guardar_etiqueta(conn, "baseline-1", False, motivo="redaccion")
    conn.close()

    with pytest.raises(ValueError, match="generadas por el agente"):
        asyncio.run(regenerar_trivia("baseline-1", "lote-regeneracion", ruta_db))


@pytest.mark.parametrize("falla_despues_de_guardar", [False, True])
def test_regeneracion_guarda_version_vinculada_y_conserva_etiqueta(
    tmp_path, monkeypatch, falla_despues_de_guardar
):
    ruta_db = tmp_path / "trivias.db"
    conn = db.conectar(ruta_db)
    db.guardar_trivia(conn, {
        "id": "original-1",
        "origen": "agente",
        "estado": "a_revision",
        "archivo": "original.json",
        "pregunta": "¿Pregunta original?",
    })
    db.guardar_etiqueta(conn, "original-1", False, motivo="redaccion")
    conn.close()

    articulos = tmp_path / "articulos"
    articulos.mkdir()
    (articulos / "original.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(modulo_regenerar.config, "ARTICULOS", articulos)
    monkeypatch.setattr(modulo_regenerar.config, "PROVEEDOR_GEN", "fake")
    monkeypatch.setattr(modulo_regenerar.config, "PROVEEDOR_RESPALDO", "fake")
    monkeypatch.setattr(db, "exportar_jsonl", lambda _conn: None)

    class Checkpointer:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

    class FakeAgent:
        async def ainvoke(self, entrada, config):
            if isinstance(entrada, dict):
                return None
            conexion = db.conectar(ruta_db)
            db.guardar_trivia(conexion, {
                "id": "version-1",
                "origen": "agente",
                "estado": "pendiente",
                "lote_id": "lote-regeneracion",
                "version_de": "original-1",
            })
            conexion.close()
            if falla_despues_de_guardar:
                class RateLimitError(Exception):
                    pass

                raise RateLimitError("rate limit")

        async def aget_state(self, _config):
            interrupcion = SimpleNamespace(
                value={"action_requests": [{"name": "registrar_trivia"}]}
            )
            tarea = SimpleNamespace(interrupts=[interrupcion])
            return SimpleNamespace(tasks=[tarea])

    async def crear_agente_falso(*_args, **_kwargs):
        return FakeAgent(), None

    monkeypatch.setattr(modulo_regenerar, "abrir_checkpointer", Checkpointer)
    monkeypatch.setattr(modulo_regenerar, "crear_agente", crear_agente_falso)

    resultado = asyncio.run(
        regenerar_trivia("original-1", "lote-regeneracion", ruta_db)
    )

    assert {
        clave: valor for clave, valor in resultado.items()
        if clave != "advertencia"
    } == {
        "id": "version-1",
        "estado": "pendiente",
        "lote_id": "lote-regeneracion",
        "version_de": "original-1",
    }
    if falla_despues_de_guardar:
        assert "RateLimitError" in resultado["advertencia"]
    else:
        assert "advertencia" not in resultado
    conn = db.conectar(ruta_db)
    try:
        assert db.obtener_trivia(conn, "version-1")["version_de"] == "original-1"
        assert db.etiquetas(conn)["original-1"]["motivo"] == "redaccion"
    finally:
        conn.close()
