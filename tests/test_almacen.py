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


# ------------------------------------------------- T0b: búsqueda y temas

def hecho(id_, pregunta, correcta, evidencia, **extra):
    return trivia(
        id_, pregunta=pregunta, evidencia=evidencia, correcta_idx=0,
        opciones=[{"texto": correcta, "correcta": True}, {"texto": "otra", "correcta": False}],
        **extra,
    )


def test_buscar_parecidas_ordena_por_bm25_y_filtra_estados(conn):
    db.guardar_trivia(conn, hecho("afa", "¿En qué año se fundó la Asociación del Fútbol Argentino?", "1893",
                                  "La AFA fue fundada en 1893"))
    db.guardar_trivia(conn, hecho("messi", "¿En qué club debutó Lionel Messi?", "Barcelona",
                                  "Messi debutó en el Barcelona"))
    db.guardar_trivia(conn, hecho("rech", "¿Cuándo se fundó la Asociación del Fútbol Argentino?", "1893",
                                  "fundada en 1893", estado="rechazada"))
    filas = db.buscar_parecidas(conn, "¿Cuándo fue fundada la Asociación del Fútbol Argentino?")
    assert [f["id"] for f in filas][0] == "afa"
    assert "rech" not in {f["id"] for f in filas}  # las rechazadas no bloquean
    assert db.buscar_parecidas(conn, "fundación", excluir={"afa"}) == []
    # La respuesta correcta queda indexada (sale de opciones[correcta_idx]).
    assert [f["id"] for f in db.buscar_parecidas(conn, "Barcelona", columna="correcta")] == ["messi"]


def test_indice_sigue_a_updates_y_borrados(conn):
    db.guardar_trivia(conn, hecho("t1", "¿Quién ganó el Mundial 1978?", "Argentina", "Argentina ganó"))
    db.guardar_trivia(conn, hecho("t1", "¿Quién ganó el Mundial 1986?", "Argentina", "Argentina ganó"))
    assert db.buscar_parecidas(conn, "1978") == []
    assert [f["id"] for f in db.buscar_parecidas(conn, "1986")] == ["t1"]
    db.borrar_origen(conn, "agente")
    assert db.buscar_parecidas(conn, "1986") == []
    assert conn.execute("SELECT count(*) FROM trivias_fts_ids").fetchone()[0] == 0


def test_base_sin_indice_se_reindexa_al_conectar(tmp_path):
    ruta = tmp_path / "t.db"
    c = db.conectar(ruta)
    db.guardar_trivia(c, hecho("t1", "¿Dónde nació Fangio?", "Balcarce", "nació en Balcarce"))
    c.execute("DELETE FROM trivias_fts")
    c.execute("DELETE FROM trivias_fts_ids")
    c.commit()
    c.close()
    c = db.conectar(ruta)
    assert [f["id"] for f in db.buscar_parecidas(c, "Fangio Balcarce")] == ["t1"]
    c.close()


def test_temas_viejos_ganan_estado_y_importar_no_lo_pisa(tmp_path):
    ruta = tmp_path / "vieja.db"
    vieja = sqlite3.connect(ruta)
    vieja.execute("""CREATE TABLE temas (id INTEGER PRIMARY KEY, tema TEXT NOT NULL UNIQUE,
        deporte TEXT NOT NULL, tipo TEXT NOT NULL CHECK (tipo IN ('deportista', 'club', 'torneo', 'seleccion', 'disciplina')),
        ambito TEXT NOT NULL, prioridad INTEGER NOT NULL DEFAULT 1)""")
    vieja.execute("INSERT INTO temas VALUES (1, 'Messi', 'fútbol', 'deportista', 'exterior', 1)")
    vieja.commit()
    vieja.close()
    c = db.conectar(ruta)
    assert db.obtener_tema(c, 1)["estado"] == "activo"
    db.marcar_tema_agotado(c, 1, "sin hechos nuevos")
    csv = tmp_path / "temas.csv"
    csv.write_text("tema,deporte,tipo,ambito,prioridad\nMessi,fútbol,deportista,exterior,1\n", encoding="utf-8")
    db.importar_temas(c, csv)
    assert db.obtener_tema(c, 1)["estado"] == "agotado"
    assert db.temas_disponibles(c) == []
    c.close()
    c = db.conectar(ruta)  # idempotente
    assert db.obtener_tema(c, 1)["motivo_agotado"] == "sin hechos nuevos"
    c.close()


def importar(conn, tmp_path, *temas):
    csv = tmp_path / "temas.csv"
    csv.write_text("tema,deporte,tipo,ambito,prioridad\n" + "".join(
        f"{t},fútbol,deportista,local,1\n" for t in temas), encoding="utf-8")
    db.importar_temas(conn, csv)
    return {t["tema"]: t["id"] for t in db.listar_temas(conn)}


def test_cerrar_lote_agota_recien_al_segundo_fallo_seguido(conn, tmp_path):
    ids = importar(conn, tmp_path, "A", "B", "C")
    db.registrar_temas_lote(conn, "L1", ids.values())
    db.guardar_trivia(conn, trivia("a1", tema_id=ids["A"], lote_id="L1"))
    db.guardar_trivia(conn, trivia("b1", tema_id=ids["B"], lote_id="L1", estado="rechazada",
                                   motivo_rechazo="duplicada (95%) de: ¿x?"))
    assert db.cerrar_lote(conn, "L1") == []  # primer fallo: todavía no
    db.registrar_temas_lote(conn, "L2", ids.values())
    db.guardar_trivia(conn, trivia("a2", tema_id=ids["A"], lote_id="L2"))
    assert db.cerrar_lote(conn, "L2") == ["B", "C"]
    assert [t["tema"] for t in db.temas_disponibles(conn)] == ["A"]
    assert db.temas_disponibles(conn)[0]["n_trivias"] == 2


def test_rechazo_por_evidencia_no_cuenta_como_fallo(conn, tmp_path):
    ids = importar(conn, tmp_path, "A", "B")
    for lote in ("L1", "L2"):
        db.registrar_temas_lote(conn, lote, ids.values())
        db.guardar_trivia(conn, trivia(f"b-{lote}", tema_id=ids["B"], lote_id=lote, estado="rechazada",
                                       motivo_rechazo="la evidencia no aparece textual en el artículo"))
    assert db.cerrar_lote(conn, "L1") == []
    assert db.cerrar_lote(conn, "L2") == ["A"]


def test_un_lote_ok_corta_la_racha(conn, tmp_path):
    ids = importar(conn, tmp_path, "A", "Z")
    for lote, ok in (("L1", False), ("L2", True), ("L3", False)):
        db.registrar_temas_lote(conn, lote, ids.values())
        db.guardar_trivia(conn, trivia(f"z-{lote}", tema_id=ids["Z"], lote_id=lote))
        if ok:
            db.guardar_trivia(conn, trivia(f"a-{lote}", tema_id=ids["A"], lote_id=lote))
        db.cerrar_lote(conn, lote)
    assert {t["tema"] for t in db.temas_disponibles(conn)} == {"A", "Z"}


def test_reevaluar_agotados_reactiva_y_respeta_al_agente(conn, tmp_path):
    ids = importar(conn, tmp_path, "A", "B", "C", "Z")
    for lote in ("L1", "L2"):
        db.registrar_temas_lote(conn, lote, [ids["B"], ids["Z"]])
        db.guardar_trivia(conn, trivia(f"z-{lote}", tema_id=ids["Z"], lote_id=lote))
    db.registrar_temas_lote(conn, "L1", [ids["A"]])
    db.marcar_tema_agotado(conn, ids["A"], "el lote L1 no logró trivias nuevas")  # regla vieja
    db.marcar_tema_agotado(conn, ids["B"], "el lote L2 no logró trivias nuevas")
    db.marcar_tema_agotado(conn, ids["C"], "agente: artículo corto")
    assert db.reevaluar_agotados(conn) == (["A"], ["B"])
    assert {t["tema"] for t in db.temas_disponibles(conn)} == {"A", "Z"}


def test_cerrar_lote_vacio_no_agota_nada(conn, tmp_path):
    ids = importar(conn, tmp_path, "A")
    db.registrar_temas_lote(conn, "L1", ids.values())
    assert db.cerrar_lote(conn, "L1") == []
    assert len(db.temas_disponibles(conn)) == 1


def test_hechos_de_tema_y_rechazadas_recientes(conn, tmp_path):
    ids = importar(conn, tmp_path, "A")
    db.guardar_trivia(conn, hecho("a1", "¿Dónde nació?", "Rosario", "nació en Rosario", tema_id=ids["A"]))
    db.guardar_trivia(conn, hecho("a2", "¿Otra?", "x", "x", tema_id=ids["A"], estado="rechazada",
                                  motivo_rechazo="la evidencia no aparece textual en el artículo"))
    db.guardar_trivia(conn, hecho("a3", "¿Revisor?", "y", "y", estado="rechazada",
                                  veredicto_revisor={"motivo": "ambigua"}))
    assert db.hechos_de_tema(conn, ids["A"]) == [{"pregunta": "¿Dónde nació?", "correcta": "Rosario"}]
    motivos = {r["pregunta"]: r["motivo"] for r in db.rechazadas_recientes(conn)}
    assert motivos == {"¿Otra?": "la evidencia no aparece textual en el artículo", "¿Revisor?": "ambigua"}
