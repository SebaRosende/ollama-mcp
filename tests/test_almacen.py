import json
import sqlite3

import pytest

from almacen import db


@pytest.fixture
def conn(tmp_path):
    c = db.conectar(tmp_path / "t.db")
    yield c
    c.close()


def trivia(id_, **extra):
    return {
        "id": id_, "origen": "agente", "estado": "pendiente", "pregunta": f"¿{id_}?",
        "opciones": [{"texto": "a", "correcta": True}],
        "veredicto_codigo": {"estructura": True}, **extra,
    }


def test_guardar_y_leer_decodifica_json(conn):
    db.guardar_trivia(conn, trivia("t1"))
    leida = db.obtener_trivia(conn, "t1")
    assert leida["opciones"] == [{"texto": "a", "correcta": True}]
    assert leida["veredicto_codigo"] == {"estructura": True}
    assert leida["veredicto_revisor"] is None
    assert leida["creado_en"]


def test_guardar_reemplaza_por_id(conn):
    db.guardar_trivia(conn, trivia("t1"))
    db.guardar_trivia(conn, trivia("t1", estado="aprobada"))
    assert [t["estado"] for t in db.listar_trivias(conn)] == ["aprobada"]


def test_estado_invalido(conn):
    with pytest.raises(ValueError):
        db.guardar_trivia(conn, trivia("t1", estado="eliminada"))


def test_listar_filtra(conn):
    db.guardar_trivia(conn, trivia("a", creado_en="2026-01-01T00:00:00+00:00"))
    db.guardar_trivia(conn, trivia("b", origen="baseline", estado="aprobada",
                                   creado_en="2026-01-02T00:00:00+00:00"))
    db.guardar_trivia(conn, trivia("c", estado="rechazada", creado_en="2026-01-03T00:00:00+00:00"))
    assert [t["id"] for t in db.listar_trivias(conn)] == ["c", "b", "a"]
    assert [t["id"] for t in db.listar_trivias(conn, origen="agente")] == ["c", "a"]
    assert [t["id"] for t in db.listar_trivias(conn, estados=["aprobada", "rechazada"])] == ["c", "b"]


def test_etiqueta_publicable_descarta_motivo(conn):
    db.guardar_trivia(conn, trivia("t1"))
    db.guardar_etiqueta(conn, "t1", publicable=True, motivo="obvia")
    assert db.etiquetas(conn)["t1"]["motivo"] is None


def test_etiqueta_no_publicable_exige_motivo_valido(conn):
    db.guardar_trivia(conn, trivia("t1"))
    with pytest.raises(ValueError):
        db.guardar_etiqueta(conn, "t1", publicable=False)
    with pytest.raises(ValueError):
        db.guardar_etiqueta(conn, "t1", publicable=False, motivo="fea")
    with pytest.raises(ValueError):
        db.guardar_etiqueta(conn, "t1", publicable=False, motivo="otro", comentario="  ")
    db.guardar_etiqueta(conn, "t1", publicable=False, motivo="otro", comentario="raro")
    assert db.etiquetas(conn)["t1"]["comentario"] == "raro"


def test_etiqueta_se_corrige_y_las_rondas_son_independientes(conn):
    db.guardar_trivia(conn, trivia("t1"))
    db.guardar_etiqueta(conn, "t1", publicable=True)
    db.guardar_etiqueta(conn, "t1", publicable=False, motivo="obvia")
    db.guardar_etiqueta(conn, "t1", publicable=True, ronda="consistencia")
    assert db.etiquetas(conn)["t1"]["publicable"] is False
    assert db.etiquetas(conn, "consistencia")["t1"]["publicable"] is True


def test_esquema_rechaza_etiqueta_incoherente_directa(conn):
    db.guardar_trivia(conn, trivia("t1"))
    with pytest.raises(sqlite3.IntegrityError):
        with conn:
            conn.execute(
                "INSERT INTO etiquetas (trivia_id, ronda, publicable, motivo, revisado_en)"
                " VALUES ('t1', 'principal', 0, NULL, 'x')"
            )


def test_borrar_origen_borra_etiquetas(conn):
    db.guardar_trivia(conn, trivia("t1", origen="baseline"))
    db.guardar_etiqueta(conn, "t1", publicable=True)
    db.borrar_origen(conn, "baseline")
    assert db.listar_trivias(conn) == []
    assert db.etiquetas(conn) == {}


def test_importar_temas_actualiza_por_tema(conn, tmp_path):
    csv = tmp_path / "temas.csv"
    csv.write_text(
        "tema,deporte,tipo,ambito,prioridad\n"
        "Lionel Messi,fútbol,deportista,exterior,1\n"
        "Las Leonas,hockey,seleccion,local,\n",
        encoding="utf-8-sig",
    )
    assert db.importar_temas(conn, csv) == 2
    csv.write_text("tema,deporte,tipo,ambito,prioridad\nLionel Messi,fútbol,deportista,exterior,3\n",
                   encoding="utf-8")
    db.importar_temas(conn, csv)
    temas = {t["tema"]: t for t in db.listar_temas(conn)}
    assert len(temas) == 2
    assert temas["Lionel Messi"]["prioridad"] == 3
    assert temas["Las Leonas"]["prioridad"] == 1


def test_importar_temas_rechaza_tipo_invalido(conn, tmp_path):
    csv = tmp_path / "temas.csv"
    csv.write_text("tema,deporte,tipo,ambito,prioridad\nX,fútbol,hincha,local,1\n", encoding="utf-8")
    with pytest.raises(sqlite3.IntegrityError):
        db.importar_temas(conn, csv)


def test_exportar_jsonl_incluye_etiquetas(conn, tmp_path):
    db.guardar_trivia(conn, trivia("t1"))
    db.guardar_trivia(conn, trivia("t2"))
    db.guardar_etiqueta(conn, "t1", publicable=False, motivo="ambigua")
    ruta = tmp_path / "export.jsonl"
    assert db.exportar_jsonl(conn, ruta) == 2
    registros = {json.loads(l)["id"]: json.loads(l) for l in ruta.read_text(encoding="utf-8").splitlines()}
    assert registros["t1"]["etiqueta_humana"]["motivo"] == "ambigua"
    assert registros["t2"]["etiqueta_humana"] is None
    assert registros["t1"]["etiqueta_consistencia"] is None


def test_conectar_migra_esquema_sin_version_de(tmp_path):
    ruta = tmp_path / "anterior.db"
    conn = sqlite3.connect(ruta)
    esquema_anterior = db.ESQUEMA.replace(
        "    timestamps         TEXT,\n    version_de         TEXT REFERENCES trivias (id) ON DELETE SET NULL\n",
        "    timestamps         TEXT\n",
    )
    conn.executescript(esquema_anterior)
    conn.close()

    conn = db.conectar(ruta)
    columnas = {fila["name"] for fila in conn.execute("PRAGMA table_info(trivias)")}
    assert "version_de" in columnas
    conn.close()


def test_migra_base_vieja_para_aceptar_disciplina(tmp_path):
    import sqlite3

    ruta = tmp_path / "vieja.db"
    vieja = sqlite3.connect(ruta)
    vieja.executescript(db.ESQUEMA.replace(", 'disciplina'", ""))
    vieja.execute("INSERT INTO temas (id, tema, deporte, tipo, ambito) VALUES (7, 'Messi', 'fútbol', 'deportista', 'exterior')")
    vieja.execute("INSERT INTO trivias (id, origen, tema_id, estado, creado_en) VALUES ('t1', 'agente', 7, 'pendiente', 'x')")
    vieja.commit()
    vieja.close()

    conn = db.conectar(ruta)
    assert db.obtener_tema(conn, 7)["tema"] == "Messi"
    assert db.obtener_trivia(conn, "t1")["tema_id"] == 7
    csv = tmp_path / "temas.csv"
    csv.write_text("tema,deporte,tipo,ambito,prioridad\nBaloncesto,básquet,disciplina,local,1\n", encoding="utf-8")
    db.importar_temas(conn, csv)
    assert any(t["tipo"] == "disciplina" for t in db.listar_temas(conn))
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    conn.close()
    conn = db.conectar(ruta)  # idempotente
    assert len(db.listar_temas(conn)) == 2
    conn.close()
