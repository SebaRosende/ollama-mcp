import subprocess
from types import SimpleNamespace

import pytest

from almacen import db
from scripts import revisar_trivias


def test_reabrir_revision_limpia_etiqueta_principal(tmp_path):
    conn = db.conectar(tmp_path / "trivias.db")
    db.guardar_trivia(conn, {"id": "trivia-1", "origen": "agente", "estado": "rechazada"})
    db.guardar_etiqueta(conn, "trivia-1", False, motivo="ambigua")

    revisar_trivias.reabrir_revision(conn, "trivia-1")

    assert db.obtener_trivia(conn, "trivia-1")["estado"] == "a_revision"
    assert db.etiquetas(conn) == {}
    conn.close()


def test_etiqueta_no_publicable_requiere_motivo():
    with pytest.raises(ValueError, match="Elige un motivo"):
        revisar_trivias.validar_etiqueta({"publicable": False})


def test_motivo_otro_requiere_comentario():
    with pytest.raises(ValueError, match="requiere un comentario"):
        revisar_trivias.validar_etiqueta({"publicable": False, "motivo": "otro"})

    resultado = revisar_trivias.validar_etiqueta({
        "publicable": False, "motivo": "otro", "comentario": "Pregunta ambigua",
    })
    assert resultado == (False, "otro", "Pregunta ambigua")


def test_vista_rechazadas_revisor_omite_trivias_etiquetadas_por_usuario():
    rechazada_por_revisor = {
        "id": "ia-1", "estado": "rechazada", "proveedor_rev": "openrouter",
    }
    rechazada_por_usuario = {
        "id": "humana-1", "estado": "rechazada", "proveedor_rev": "openrouter",
    }

    assert revisar_trivias.es_rechazada_por_revisor(rechazada_por_revisor, {})
    assert not revisar_trivias.es_rechazada_por_revisor(
        rechazada_por_usuario, {"humana-1": {"publicable": False}},
    )
    assert revisar_trivias.es_no_publicable_por_usuario(
        rechazada_por_usuario, {"humana-1": {"publicable": False}},
    )
    assert not revisar_trivias.es_no_publicable_por_usuario(rechazada_por_revisor, {})


def test_decision_humana_no_cambia_estado_del_revisor(tmp_path, monkeypatch):
    ruta_jsonl = tmp_path / "trivias.jsonl"
    monkeypatch.setattr(db, "RUTA_JSONL", ruta_jsonl)
    conn = db.conectar(tmp_path / "trivias.db")
    db.guardar_trivia(conn, {
        "id": "trivia-1",
        "origen": "agente",
        "estado": "a_revision",
        "proveedor_rev": "openrouter",
    })

    revisar_trivias.guardar_decision_humana(
        conn, "trivia-1", False, "redaccion", "Error de redacción",
    )

    trivia = db.obtener_trivia(conn, "trivia-1")
    assert trivia["estado"] == "a_revision"
    assert db.etiquetas(conn)["trivia-1"]["motivo"] == "redaccion"
    assert not revisar_trivias.es_rechazada_por_revisor(trivia, db.etiquetas(conn))
    assert revisar_trivias.es_no_publicable_por_usuario(trivia, db.etiquetas(conn))
    assert '"estado": "a_revision"' in ruta_jsonl.read_text(encoding="utf-8")
    conn.close()


def test_filtro_a_revision_excluye_trivias_ya_etiquetadas():
    pendientes = [
        {"id": "pendiente", "estado": "a_revision"},
        {"id": "etiquetada", "estado": "a_revision"},
    ]

    resultado = revisar_trivias.filtrar_por_estado(
        pendientes,
        "a_revision",
        {"etiquetada": {"publicable": False}},
    )

    assert [trivia["id"] for trivia in resultado] == ["pendiente"]


def test_enriquecer_muestra_el_titulo_de_la_version_original():
    version = {"id": "version-1", "version_de": "original-1"}
    originales = {"original-1": {"id": "original-1", "titulo": "Fabricio Oberto"}}

    resultado = revisar_trivias.enriquecer(version, {}, originales)

    assert resultado["version_de_titulo"] == "Fabricio Oberto"


def test_generacion_se_ejecuta_con_limite_mayor_a_cinco_minutos(monkeypatch):
    job_id = "prueba"
    monkeypatch.setattr(
        revisar_trivias,
        "GENERACIONES",
        {job_id: {"job_id": job_id, "estado": "ejecutando"}},
    )
    monkeypatch.setattr(
        revisar_trivias,
        "GENERACIONES_LOCK",
        revisar_trivias.threading.Lock(),
    )
    monkeypatch.setattr(
        revisar_trivias,
        "GENERACION_ACTIVA",
        {"job_id": job_id},
    )
    llamada = {}

    def ejecutar(*args, **kwargs):
        llamada.update(kwargs)
        return SimpleNamespace(
            stdout="Generación lista: lote-20261216-123456",
            stderr="",
            returncode=0,
        )

    monkeypatch.setattr(revisar_trivias.subprocess, "run", ejecutar)

    revisar_trivias.ejecutar_generacion(job_id)

    assert llamada["timeout"] == 20 * 60
    assert revisar_trivias.GENERACIONES[job_id] == {
        "job_id": job_id,
        "estado": "terminado",
        "lote_id": "lote-20261216-123456",
    }
    assert revisar_trivias.GENERACION_ACTIVA["job_id"] is None


def test_generacion_informa_si_alcanza_el_limite(monkeypatch):
    job_id = "timeout"
    monkeypatch.setattr(
        revisar_trivias,
        "GENERACIONES",
        {job_id: {"job_id": job_id, "estado": "ejecutando"}},
    )
    monkeypatch.setattr(
        revisar_trivias,
        "GENERACIONES_LOCK",
        revisar_trivias.threading.Lock(),
    )
    monkeypatch.setattr(
        revisar_trivias,
        "GENERACION_ACTIVA",
        {"job_id": job_id},
    )

    def agotar_tiempo(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])

    monkeypatch.setattr(revisar_trivias.subprocess, "run", agotar_tiempo)

    revisar_trivias.ejecutar_generacion(job_id)

    assert revisar_trivias.GENERACIONES[job_id]["estado"] == "error"
    assert "20 minutos" in revisar_trivias.GENERACIONES[job_id]["error"]
    assert revisar_trivias.GENERACION_ACTIVA["job_id"] is None


def test_regeneracion_separa_estado_del_trabajo_y_estado_de_la_trivia(monkeypatch):
    job_id = "regeneracion"
    monkeypatch.setattr(
        revisar_trivias,
        "GENERACIONES",
        {job_id: {"job_id": job_id, "estado": "ejecutando"}},
    )
    monkeypatch.setattr(
        revisar_trivias,
        "GENERACIONES_LOCK",
        revisar_trivias.threading.Lock(),
    )
    monkeypatch.setattr(
        revisar_trivias,
        "GENERACION_ACTIVA",
        {"job_id": job_id},
    )

    def ejecutar(corutina):
        corutina.close()
        return {
            "id": "version-1",
            "estado": "pendiente",
            "lote_id": "lote-regeneracion",
            "version_de": "original-1",
            "advertencia": "RateLimitError",
        }

    monkeypatch.setattr(revisar_trivias.asyncio, "run", ejecutar)
    revisar_trivias.ejecutar_regeneracion(job_id, "original-1", "lote-regeneracion")

    assert revisar_trivias.GENERACIONES[job_id]["estado"] == "terminado"
    assert revisar_trivias.GENERACIONES[job_id]["estado_trivia"] == "pendiente"
    assert revisar_trivias.GENERACIONES[job_id]["trivia_id"] == "version-1"
    assert revisar_trivias.GENERACIONES[job_id]["advertencia"] == "RateLimitError"
    assert revisar_trivias.GENERACION_ACTIVA["job_id"] is None


def test_api_revisar_le_pasa_al_revisor_el_articulo_completo(tmp_path, monkeypatch):
    import json
    import threading
    import urllib.error
    import urllib.request
    from http.server import ThreadingHTTPServer

    from agente import revisor, tools

    monkeypatch.setattr(db, "RUTA_DB", tmp_path / "t.db")
    monkeypatch.setattr(db, "RUTA_JSONL", tmp_path / "t.jsonl")
    conn = db.conectar()
    base = {"origen": "agente", "estado": "pendiente", "opciones": [{"texto": "a", "correcta": True}]}
    db.guardar_trivia(conn, dict(base, id="con", pregunta="¿1?", archivo="Messi__rev1.json", evidencia="ev"))
    db.guardar_trivia(conn, dict(base, id="sin", pregunta="¿2?", evidencia="ev"))
    conn.close()
    def leer(archivo):
        if not archivo:
            raise ValueError("sin archivo")
        return {"texto": "ARTÍCULO COMPLETO"}

    monkeypatch.setattr(tools, "leer_articulo", leer)
    vistos = []

    def falso(trivia, articulo, proveedores=None):
        vistos.append(articulo["texto"])
        return ({"sustenta_respuesta": True, "unica_correcta": True,
                 "dificultad_sugerida": "media", "motivo": "ok"}, "openrouter", "m")

    monkeypatch.setattr(revisor, "revisar_trivia_con_metadatos", falso)
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), revisar_trivias.Handler)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        pedido = urllib.request.Request(f"http://127.0.0.1:{servidor.server_port}/api/revisar",
                                        data=b"{}", method="POST")
        respuesta = json.loads(urllib.request.urlopen(pedido).read())
    finally:
        servidor.shutdown()
    assert vistos == ["ARTÍCULO COMPLETO"]
    assert respuesta["revisadas"] == 1 and respuesta["detalle"]["sin_articulo"] == 1
