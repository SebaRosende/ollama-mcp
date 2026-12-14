import json

import pytest

import evaluar
import migrar_baseline
from almacen import db


def test_chi2_uniforme_perfecto():
    x, p = evaluar.chi2_uniforme([10, 10, 10, 10])
    assert x == 0
    assert p == pytest.approx(1.0)


def test_chi2_valor_conocido():
    # [25, 5, 5, 5]: esperado 10 → χ² = (225 + 25·3) / 10 = 30.
    x, p = evaluar.chi2_uniforme([25, 5, 5, 5])
    assert x == pytest.approx(30.0)
    assert p < 0.001


def test_p_valor_en_el_critico_del_5_por_ciento(monkeypatch):
    # 7,815 es el valor crítico de χ² al 5 % con gl = 3: se arman conteos con
    # n = 4000 cuyo χ² sea ≈ 7,815 y se compara el p-valor.
    # Con esperado 1000 y desvíos (+d, −d, 0, 0): χ² = 2·d²/1000 → d ≈ 62,5.
    x, p = evaluar.chi2_uniforme([1062.5, 937.5, 1000, 1000])
    assert x == pytest.approx(7.8125)
    assert p == pytest.approx(0.05, abs=1e-3)


def test_wilson():
    bajo, alto = evaluar.wilson(50, 100)
    assert bajo == pytest.approx(0.404, abs=1e-3)
    assert alto == pytest.approx(0.596, abs=1e-3)


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    articulos = tmp_path / "wikipedia"
    articulos.mkdir()
    (articulos / "Club.json").write_text(json.dumps({
        "titulo": "Club", "url": "https://es.wikipedia.org/wiki/Club",
        "texto": "El club fue fundado en 1920 en Olavarría.",
    }), encoding="utf-8")
    base = {
        "archivo": "Club.json", "titulo": "Club", "categoria": "deporte",
        "tema": "deportes", "subtema": "fútbol", "dificultad": "media",
        "explicacion": "x", "evidencia": "fue fundado en 1920",
        "opciones": [
            {"texto": "1910", "correcta": False},
            {"texto": "1920", "correcta": True},
            {"texto": "1930", "correcta": False},
            {"texto": "1940", "correcta": False},
        ],
    }
    baseline = [
        dict(base, pregunta="¿En qué año se fundó el club?", estado="aprobada", revisado_en="2026-01-01"),
        dict(base, pregunta="¿En qué año se fundó el club?", estado="aprobada_automaticamente"),
        dict(base, pregunta="¿Dónde se fundó?", estado="aprobada_automaticamente", evidencia="parafraseado"),
        {"archivo": "Club.json", "titulo": "Club", "estado": "error", "error": "sin dato"},
    ]
    entrada = tmp_path / "resultados_trivia.json"
    entrada.write_text(json.dumps(baseline), encoding="utf-8")
    salida = tmp_path / "trivias.jsonl"
    base_db = tmp_path / "trivias.db"
    conn = db.conectar(base_db)
    db.guardar_trivia(conn, {"id": "agente-1", "origen": "agente", "estado": "pendiente",
                             "creado_en": "2026-12-15T00:00:00+00:00"})
    conn.close()

    monkeypatch.setattr(migrar_baseline, "ENTRADA", entrada)
    monkeypatch.setattr(migrar_baseline, "ARTICULOS", articulos)
    monkeypatch.setattr(migrar_baseline, "TRIVIAS_JSONL", salida)
    monkeypatch.setattr(migrar_baseline, "TRIVIAS_DB", base_db)
    monkeypatch.setattr(evaluar, "TRIVIAS_DB", base_db)
    monkeypatch.setattr(migrar_baseline, "DATOS", tmp_path)
    return salida


def leer(ruta):
    return [json.loads(l) for l in ruta.read_text(encoding="utf-8").splitlines() if l.strip()]


def test_migracion(entorno):
    migrar_baseline.main()
    registros = leer(entorno)
    baseline = [r for r in registros if r["origen"] == "baseline"]
    assert [r["origen"] for r in registros].count("agente") == 1

    primero, repetida, parafrasis, error = baseline
    assert primero["estado"] == "aprobada"
    assert primero["correcta_idx"] == 1  # el baseline no se mezcla
    assert primero["url"] == "https://es.wikipedia.org/wiki/Club"
    assert primero["motivo_rechazo"] is None
    assert primero["veredicto_codigo"]["duplicado"] is True

    assert len({r["id"] for r in baseline}) == 4
    assert repetida["estado"] == "a_revision"
    assert repetida["veredicto_codigo"]["duplicado"] is False
    assert "duplicada" in repetida["motivo_rechazo"]

    assert parafrasis["veredicto_codigo"]["evidencia"] is False
    assert error["estado"] == "rechazada"
    assert error["motivo_rechazo"] == "sin dato"


def test_migracion_idempotente(entorno):
    migrar_baseline.main()
    primera = entorno.read_text(encoding="utf-8")
    migrar_baseline.main()
    assert entorno.read_text(encoding="utf-8") == primera


def test_no_remigra_si_hay_etiquetas(entorno, tmp_path):
    migrar_baseline.main()
    conn = db.conectar(tmp_path / "trivias.db")
    primera = db.listar_trivias(conn, origen="baseline")[0]
    db.guardar_etiqueta(conn, primera["id"], publicable=True)
    conn.close()
    with pytest.raises(SystemExit):
        migrar_baseline.main()


def test_evaluar_lee_la_base(entorno):
    migrar_baseline.main()
    origenes = {r["origen"] for r in evaluar.cargar()}
    assert origenes == {"baseline", "agente"}


def test_tabla_brazo(entorno):
    migrar_baseline.main()
    registros = [r for r in leer(entorno) if r["origen"] == "baseline"]
    tabla = evaluar.tabla_brazo(registros)
    assert tabla["n_con_trivia"] == 3
    assert tabla["errores_generacion"] == 1
    assert tabla["posiciones"] == [0, 3, 0, 0]
    filas = dict(tabla["filas"])
    assert filas["Revisor LLM"] == "n/a (sin datos)"
    assert filas["Pasa todos los filtros de código"].startswith("1/3")
