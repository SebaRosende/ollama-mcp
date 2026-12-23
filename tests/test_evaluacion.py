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


def test_cohen_kappa():
    assert evaluar.cohen_kappa(20, 5, 10, 15) == pytest.approx(0.4, abs=1e-3)
    assert evaluar.cohen_kappa(10, 0, 0, 10) == pytest.approx(1.0)


def test_resumen_humano_acuerdo_y_reportes(tmp_path, monkeypatch):
    ruta_db = tmp_path / "juguete.db"
    conn = db.conectar(ruta_db)
    regs = [
        {
            "id": "a1", "origen": "agente", "estado": "a_revision", "pregunta": "p1",
            "correcta_idx": 0, "proveedor_gen": "gemini", "proveedor_rev": "openrouter",
            "veredicto_codigo": {"estructura": True, "evidencia": True, "duplicado": True},
            "veredicto_revisor": {"sustenta_respuesta": True, "unica_correcta": True},
        },
        {
            "id": "a2", "origen": "agente", "estado": "a_revision", "pregunta": "p2",
            "correcta_idx": 1, "proveedor_gen": "gemini", "proveedor_rev": "openrouter",
            "veredicto_codigo": {"estructura": True, "evidencia": True, "duplicado": True},
            "veredicto_revisor": {"sustenta_respuesta": True, "unica_correcta": True},
        },
        {
            "id": "a3", "origen": "agente", "estado": "rechazada", "pregunta": "p3",
            "correcta_idx": 2, "proveedor_gen": "groq", "proveedor_rev": "groq",
            "veredicto_codigo": {"estructura": True, "evidencia": True, "duplicado": True},
            "veredicto_revisor": {"sustenta_respuesta": False, "unica_correcta": True},
        },
        {
            "id": "a4", "origen": "agente", "estado": "rechazada", "pregunta": "p4",
            "correcta_idx": 3, "proveedor_gen": "gemini",
            "veredicto_codigo": {"estructura": True, "evidencia": False, "duplicado": True},
        },
    ]
    for r in regs:
        db.guardar_trivia(conn, r)
    db.guardar_etiqueta(conn, "a1", True)
    db.guardar_etiqueta(conn, "a2", False, motivo="poco_interesante")
    db.guardar_etiqueta(conn, "a3", False, motivo="redaccion")
    conn.close()

    reportes = tmp_path / "reportes"
    monkeypatch.setattr(evaluar, "TRIVIAS_DB", ruta_db)
    monkeypatch.setattr(evaluar, "REPORTES", reportes)
    monkeypatch.setattr(evaluar, "ROOT", tmp_path)

    evaluar.main()
    tabla_md = (reportes / "tabla_filtros.md").read_text(encoding="utf-8")
    resumen_md = (reportes / "resumen_agente.md").read_text(encoding="utf-8")

    assert "Mismo proveedor (gen == rev)" in tabla_md
    assert "1/3 = 33%" in tabla_md
    assert "κ de Cohen" in resumen_md
    assert "revisor_ia | 1" in resumen_md
    assert "| groq | 1 | 0 | 0 | 0 | 1 |" in resumen_md
    assert "| openrouter | 2 | 1 | 1 | 0 | 0 |" in resumen_md
    assert "codigo:evidencia_no_textual | 1" in resumen_md
    assert "poco_interesante | 1" in resumen_md
    assert "1/3 = 33%" in resumen_md



OK = {"estructura": True, "evidencia": True, "duplicado": True, "hecho_nuevo": True}


def test_posicion_solo_cuenta_las_mezcladas():
    registros = [
        {"pregunta": f"p{i}", "correcta_idx": i % 4, "semilla": i, "estado": "pendiente",
         "veredicto_codigo": OK} for i in range(8)
    ] + [
        {"pregunta": f"r{i}", "correcta_idx": 0, "semilla": None, "estado": "rechazada",
         "veredicto_codigo": dict(OK, evidencia=False)} for i in range(5)
    ]
    tabla = evaluar.tabla_brazo(registros)
    assert tabla["posiciones"] == [2, 2, 2, 2]
    assert tabla["p"] == pytest.approx(1.0)
    assert tabla["posiciones_sin_mezclar"] == [5, 0, 0, 0]


def test_rechazo_automatico_no_depende_del_estado():
    # "No publicar" humano que pisó el estado: ningún filtro la rechazó.
    humana = {"pregunta": "p", "estado": "rechazada", "veredicto_codigo": OK}
    assert evaluar.clasificar_motivo_rechazo(humana) is None
    # Rechazada por código y reabierta después: sigue siendo un rechazo automático.
    reabierta = {"pregunta": "p", "estado": "a_revision", "veredicto_codigo": dict(OK, evidencia=False)}
    assert evaluar.clasificar_motivo_rechazo(reabierta) == "codigo:evidencia_no_textual"
    assert evaluar.clasificar_motivo_rechazo({"pregunta": None, "estado": "rechazada"}) == "error_generacion"


def test_pasa_todos_incluye_hecho_nuevo():
    registros = [
        {"pregunta": "a", "estado": "rechazada", "veredicto_codigo": dict(OK, hecho_nuevo=False)},
        {"pregunta": "b", "estado": "pendiente", "veredicto_codigo": OK},
        {"pregunta": "c", "estado": "pendiente",  # anterior a la regla de mismo hecho
         "veredicto_codigo": {"estructura": True, "evidencia": True, "duplicado": True}},
    ]
    filas = dict(evaluar.tabla_brazo(registros)["filas"])
    assert filas["Pasa todos los filtros de código"].startswith("2/3")


def test_h2_compara_solo_articulos_con_etiqueta_en_ambos_brazos():
    def fila(id_, origen, titulo, gen="gemini"):
        return {"id": id_, "origen": origen, "titulo": titulo, "proveedor_gen": gen}
    filas, etiquetas = [], {}
    for i in range(20):
        filas += [fila(f"a{i}", "agente", f"T{i}"), fila(f"b{i}", "baseline", f"T{i}", "groq")]
        etiquetas[f"a{i}"] = {"publicable": i >= 10, "motivo": None if i >= 10 else "redaccion"}
        etiquetas[f"b{i}"] = {"publicable": True, "motivo": None}
    filas += [fila("respaldo", "agente", "T0", "openrouter"), fila("sin-par", "agente", "T99"), fila("fuera", "agente", "Otro")]
    etiquetas |= {i: {"publicable": False, "motivo": "obvia"} for i in ("respaldo", "sin-par", "fuera")}
    titulos = {f"T{i}" for i in range(100)}
    h = evaluar.comparar_h2(filas, etiquetas, titulos, repeticiones=500)
    assert (h["articulos"], h["agente"], h["baseline"]) == (20, (10, 20), (20, 20))
    assert h["diferencia"] == -0.5 and h["ic"][1] < 0 and h["motivos"]["agente"] == {"redaccion": 10}
    assert "H2 no se sostiene" in evaluar.a_markdown_h2(h)
    assert evaluar.comparar_h2(filas, {}, titulos) is None
