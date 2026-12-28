import pytest

from almacen import db


def _trivia(trivia_id, **extra):
    return {
        "id": trivia_id, "origen": "agente", "titulo": "Artículo", "pregunta": f"¿{trivia_id}?",
        "opciones": [{"texto": "a", "correcta": True}, {"texto": "b", "correcta": False}],
        "correcta_idx": 0, "evidencia": "texto", "estado": "a_revision", **extra,
    }


def test_exportar_e_importar_devuelve_lo_mismo(tmp_path):
    origen = db.conectar(tmp_path / "a.db")
    db.guardar_trivia(origen, _trivia("z-original", creado_en="2026-01-02T00:00:00+00:00"))
    db.guardar_trivia(origen, _trivia("a-version", version_de="z-original",
                                      creado_en="2026-01-01T00:00:00+00:00"))
    db.guardar_etiqueta(origen, "z-original", False, "obvia", revisado_por="yo")
    db.guardar_etiqueta(origen, "z-original", True, ronda="consistencia")
    db.exportar_jsonl(origen, tmp_path / "a.jsonl")
    origen.close()

    destino = db.conectar(tmp_path / "b.db")
    assert db.importar_jsonl(destino, tmp_path / "a.jsonl") == (2, 2)
    db.exportar_jsonl(destino, tmp_path / "b.jsonl")
    with pytest.raises(ValueError):
        db.importar_jsonl(destino, tmp_path / "a.jsonl")
    destino.close()
    assert (tmp_path / "b.jsonl").read_bytes() == (tmp_path / "a.jsonl").read_bytes()


def test_sin_base_y_con_export_no_crea_una_vacia(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "RUTA_DB", tmp_path / "trivias.db")
    monkeypatch.setattr(db, "RUTA_JSONL", tmp_path / "trivias.jsonl")
    (tmp_path / "trivias.jsonl").write_text("{}\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="almacen.importar"):
        db.conectar()
    assert not (tmp_path / "trivias.db").exists()
