import pytest

from agente import revisar
from agente.revisor import ProveedoresAgotados
from almacen import db

VIEJO = "2026-01-01T00:00:00+00:00"
OK = {"sustenta_respuesta": True, "unica_correcta": True, "dificultad_sugerida": "media", "motivo": "ok"}
MAL = dict(OK, unica_correcta=False, motivo="dos correctas")


@pytest.fixture
def base(tmp_path, monkeypatch):
    monkeypatch.setattr(revisar, "ARCHIVO_PARAR", tmp_path / "PARAR_REVISION")
    monkeypatch.setattr(revisar.config, "PAUSA_ENTRE_CONSULTAS", 0)
    monkeypatch.setattr(db, "RUTA_JSONL", tmp_path / "t.jsonl")
    ruta = tmp_path / "t.db"
    conn = db.conectar(ruta)
    for i in range(3):
        db.guardar_trivia(conn, {
            "id": f"t{i}", "origen": "agente", "estado": "pendiente", "pregunta": f"¿{i}?",
            "archivo": "X.json", "opciones": [{"texto": "a", "correcta": True}]})
    conn.execute("UPDATE trivias SET creado_en = ?", (VIEJO,))
    conn.commit()
    conn.close()
    return ruta


def estados(ruta):
    conn = db.conectar(ruta)
    try:
        return {t["id"]: t["estado"] for t in db.listar_trivias(conn)}
    finally:
        conn.close()


def correr(ruta, respuestas, **extra):
    esperas = []
    cola = list(respuestas)

    def revisar_fn(trivia, articulo):
        r = cola.pop(0)
        if isinstance(r, Exception):
            raise r
        return r, "groq", "m"

    conteo = revisar.correr(ruta_db=ruta, revisar_fn=revisar_fn, leer_fn=lambda a: {"texto": ""},
                            dormir=esperas.append, log=lambda *_: None, **extra)
    return conteo, esperas


def test_revisa_todas_y_guarda_el_estado(base):
    conteo, _ = correr(base, [OK, MAL, OK])
    assert conteo == {"a_revision": 2, "rechazada": 1}
    assert estados(base) == {"t0": "a_revision", "t1": "rechazada", "t2": "a_revision"}
    assert (base.parent / "t.jsonl").exists()


def test_sin_cuota_espera_y_sigue_donde_quedo(base):
    sin_cuota = ProveedoresAgotados(["OpenRouter: límite de uso alcanzado (429); probá más tarde"])
    conteo, esperas = correr(base, [OK, sin_cuota, sin_cuota, OK, OK])
    assert conteo["a_revision"] == 3
    assert [e for e in esperas if e] == [60, 120]  # retroceso exponencial


def test_limite_diario_espera_una_hora(base):
    diario = ProveedoresAgotados(["Groq: se alcanzó el límite diario de consultas"])
    _, esperas = correr(base, [diario, OK, OK, OK])
    assert revisar.ESPERA_DIARIA in esperas


def test_error_de_la_trivia_la_saltea_sin_esperar(base):
    roto = ProveedoresAgotados(["Groq: error inesperado (ValidationError)"])
    conteo, esperas = correr(base, [roto, OK, OK, roto])
    assert conteo["a_revision"] == 2
    assert estados(base)["t0"] == "pendiente"
    assert not [e for e in esperas if e]


def test_respeta_limite_y_margen(base):
    conteo, _ = correr(base, [OK, OK, OK], limite=2)
    assert sum(conteo.values()) == 2
    conn = db.conectar(base)
    conn.execute("UPDATE trivias SET creado_en = '2999-01-01T00:00:00+00:00' WHERE id = 't2'")
    conn.commit()
    conn.close()
    conteo, _ = correr(base, [OK])
    assert sum(conteo.values()) == 0  # t2 es "reciente": la deja para agente.lotes


def test_ids_vuelve_a_revisar_aunque_ya_tengan_veredicto(base):
    correr(base, [OK, OK, OK])
    conteo, _ = correr(base, [MAL], ids=["t1", "no-existe"])
    assert conteo == {"a_revision": 0, "rechazada": 1}
    assert estados(base) == {"t0": "a_revision", "t1": "rechazada", "t2": "a_revision"}
