import json

from almacen import db
from juego import preguntas
from scripts import revisar_trivias


def trivia():
    return {
        "id": "agente-1", "origen": "agente", "titulo": "Tenis", "deporte": "tenis",
        "pregunta": "¿Cuánto?", "evidencia": "frase", "revision_id": 1, "estado": "a_revision",
        "opciones": [{"texto": str(i), "correcta": i == 0} for i in range(4)],
        "veredicto_revisor": {"motivo": "original"}, "proveedor_rev": "openrouter",
    }


def preparar(tmp_path):
    base = tmp_path / "t.db"
    conn = db.conectar(base)
    db.guardar_trivia(conn, trivia())
    db.guardar_etiqueta(conn, "agente-1", True)
    return base, conn


def test_rechazo_de_calidad_saca_del_juego_sin_pisar_nada_y_se_deshace(tmp_path):
    base, conn = preparar(tmp_path)
    assert len(preguntas.publicadas(base)) == 1

    assert db.rechazar_por_calidad(conn, "agente-1", "redacción", "repite", "anthropic", "modelo")
    assert not db.rechazar_por_calidad(conn, "agente-1", "otra", "otra", "anthropic", "modelo")

    t = db.obtener_trivia(conn, "agente-1")
    assert t["estado"] == "rechazada" and t["revision_calidad"]["estado_anterior"] == "a_revision"
    assert t["veredicto_revisor"] == {"motivo": "original"} and t["proveedor_rev"] == "openrouter"
    assert preguntas.publicadas(base) == []
    assert revisar_trivias.es_rechazada_por_revisor(t, db.etiquetas(conn))

    revisar_trivias.reabrir_revision(conn, "agente-1")
    t = db.obtener_trivia(conn, "agente-1")
    assert t["estado"] == "a_revision" and t["revision_calidad"] is None
    assert db.etiquetas(conn)["agente-1"]["publicable"]
    assert len(preguntas.publicadas(base)) == 1


def test_el_rechazo_viaja_en_el_export_solo_en_las_sacadas(tmp_path):
    _, conn = preparar(tmp_path)
    ruta = tmp_path / "t.jsonl"
    db.exportar_jsonl(conn, ruta)
    assert "revision_calidad" not in json.loads(ruta.read_text(encoding="utf-8"))

    db.rechazar_por_calidad(conn, "agente-1", "redacción", "repite", "anthropic", "modelo")
    db.exportar_jsonl(conn, ruta)
    otra = db.conectar(tmp_path / "otra.db")
    db.importar_jsonl(otra, ruta)
    assert db.obtener_trivia(otra, "agente-1")["revision_calidad"]["motivo"] == "repite"
