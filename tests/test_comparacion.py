from agente import comparacion, config, tools
from agente.generar import armar_pedido, cadena_proveedores
from almacen import db


def test_temas_reservados_no_entran_en_la_rotacion_y_se_cubren(tmp_path):
    conn = db.conectar(tmp_path / "t.db")
    temas = comparacion.elegir(conn, 3, 1)
    assert len(temas) == 3 and temas == comparacion.elegir(conn, 3, 1)  # misma semilla, mismos temas
    assert db.temas_disponibles(conn) == []
    assert db.reevaluar_agotados(conn) == ([], [])

    total = len(db.temas_sin_comparar(conn))
    base = {"origen": "agente", "titulo": temas[0]["tema"], "tema_id": temas[0]["id"]}
    db.guardar_trivia(conn, {**base, "id": "mala", "estado": "rechazada"})
    assert len(db.temas_sin_comparar(conn)) == total  # una rechazada no cubre el artículo
    db.guardar_trivia(conn, {**base, "id": "buena", "estado": "pendiente"})
    assert len(db.temas_sin_comparar(conn)) == total - 1

    pedido = armar_pedido(conn, temas, una_por_tema=True)
    assert "exactamente UNA trivia por tema" in pedido
    assert "informar_tema_agotado" not in pedido
    assert "informar_tema_agotado" in armar_pedido(conn, temas)
    conn.close()


def test_con_revision_externa_el_agente_no_tiene_la_tool_revisora(tmp_path, monkeypatch):
    nombres = lambda: {t.name for t in tools.crear_tools(tmp_path / "t.db", "lote")}
    assert "revisar_trivia" in nombres()
    monkeypatch.setattr(config, "REVISION_MODO", "externa")
    assert "revisar_trivia" not in nombres()


def test_la_comparacion_no_cambia_de_generador(monkeypatch):
    monkeypatch.setattr(config, "PROVEEDOR_GEN", "gemini")
    monkeypatch.setattr(config, "PROVEEDOR_RESPALDO", "groq")
    assert cadena_proveedores() == ["gemini", "groq", "openrouter"]
    assert cadena_proveedores(con_respaldo=False) == ["gemini"]
