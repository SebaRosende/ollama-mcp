import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

import evaluar
from almacen import db
from scripts import revisar_trivias
from test_web_tarjeta import TRIVIA, ejecutar

VIEJA = "2026-01-01T00:00:00+00:00"


def cargar(conn, n, fecha=VIEJA, prefijo="t"):
    for i in range(n):
        db.guardar_trivia(conn, {
            "id": f"{prefijo}{i}", "origen": "agente", "estado": "rechazada", "pregunta": f"p{i}",
            "motivo_rechazo": "secreto", "veredicto_revisor": {"motivo": "secreto"},
            "opciones": TRIVIA["opciones"], "correcta_idx": 1,
        })
        db.guardar_etiqueta(conn, f"{prefijo}{i}", False, motivo="obvia", comentario="secreto")
    with conn:
        conn.execute("UPDATE etiquetas SET revisado_en = ? WHERE trivia_id LIKE ?", (fecha, prefijo + "%"))


@pytest.fixture
def conn(tmp_path):
    conn = db.conectar(tmp_path / "trivias.db")
    yield conn
    conn.close()


def test_sortea_una_vez_solo_entre_las_etiquetadas_hace_dias(conn):
    cargar(conn, 5)
    cargar(conn, 5, fecha=db.ahora(), prefijo="reciente")
    with pytest.raises(ValueError, match="hacen falta 6"):
        db.iniciar_consistencia(conn, n=6)
    db.iniciar_consistencia(conn, n=4, semilla=1)
    ids = [t["id"] for t in db.pendientes_consistencia(conn)]
    assert len(ids) == 4 and not any(i.startswith("reciente") for i in ids)
    with pytest.raises(ValueError, match="ya está iniciada"):
        db.iniciar_consistencia(conn, n=1)


def test_segunda_etiqueta_no_pisa_la_primera(conn, tmp_path, monkeypatch):
    monkeypatch.setattr(db, "RUTA_JSONL", tmp_path / "t.jsonl")
    cargar(conn, 3)
    db.iniciar_consistencia(conn, n=2, semilla=1)
    elegida = db.pendientes_consistencia(conn)[0]["id"]
    revisar_trivias.guardar_decision_humana(conn, elegida, True, None, None, "consistencia")
    assert db.etiquetas(conn)[elegida]["publicable"] is False
    assert db.etiquetas(conn, "consistencia")[elegida]["publicable"] is True
    assert db.estado_consistencia(conn)["hechas"] == 1
    with pytest.raises(ValueError, match="no está pendiente"):
        revisar_trivias.guardar_decision_humana(conn, elegida, True, None, None, "consistencia")


def test_kappa_intra_anotador():
    def e(publicable, fecha):
        return {"publicable": publicable, "revisado_en": fecha}
    principal = {"a": e(True, "1"), "b": e(False, "1"), "c": e(True, "1"), "d": e(True, "9")}
    segunda = {"a": e(True, "2"), "b": e(False, "2"), "c": e(False, "2"), "d": e(True, "2")}
    r = evaluar.consistencia_etiquetador(principal, segunda)
    assert (r["n"], r["iguales"]) == (3, 2)  # "d" se re-etiquetó después: no cuenta
    assert r["kappa"] == pytest.approx(0.4)
    assert "Sin datos" in "\n".join(
        evaluar.a_markdown_consistencia(evaluar.consistencia_etiquetador(principal, {})))


def test_api_consistencia_es_ciega_de_punta_a_punta(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "RUTA_DB", tmp_path / "trivias.db")
    monkeypatch.setattr(db, "RUTA_JSONL", tmp_path / "trivias.jsonl")
    conn = db.conectar()
    cargar(conn, 45)
    conn.close()
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), revisar_trivias.Handler)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()

    def pedir(ruta, metodo="GET", cuerpo=None):
        pedido = urllib.request.Request(
            f"http://127.0.0.1:{servidor.server_port}{ruta}", method=metodo,
            data=json.dumps(cuerpo).encode() if cuerpo is not None else None)
        try:
            with urllib.request.urlopen(pedido, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    vista = "/api/trivias?vista=consistencia&limite=500&estado=pendiente"
    try:
        assert pedir(vista)[1]["trivias"] == []
        assert pedir("/api/consistencia", "POST")[0] == 201
        assert pedir("/api/consistencia", "POST")[0] == 409
        trivias = pedir(vista)[1]["trivias"]
        assert len(trivias) == 40  # el filtro por estado no se aplica
        assert set(trivias[0]) == {*revisar_trivias.CAMPOS_CIEGOS, "ronda"}
        assert "secreto" not in json.dumps(trivias)
        ruta = f"/api/trivias/{trivias[0]['id']}"
        cuerpo = {"publicable": True, "ronda": "consistencia"}
        assert pedir(ruta, "PATCH", cuerpo) == (200, {"ok": True, "id": trivias[0]["id"]})
        assert pedir(ruta, "PATCH", cuerpo)[0] == 409
        assert pedir(ruta, "PATCH", {"publicable": True, "ronda": "x"})[0] == 400
        assert pedir(vista)[1]["resumen"]["consistencia"]["hechas"] == 1
    finally:
        servidor.shutdown()
        servidor.server_close()


def test_tarjeta_ciega_marca_la_correcta_y_no_da_pistas(tmp_path):
    html = ejecutar(tmp_path, {**TRIVIA, "ronda": "consistencia"})
    assert html.count("<b>Correcta</b>") == 1
    assert 'data-ronda="consistencia"' in html
    assert "status" not in html and "badge" not in html and "Eliminar" not in html
