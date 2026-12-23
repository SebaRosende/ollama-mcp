import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

from almacen import db
from scripts import revisar_trivias
from test_web_tarjeta import TRIVIA


def test_la_vista_de_comparacion_solo_trae_lo_que_mide_h2(tmp_path, monkeypatch):
    titulo = sorted(revisar_trivias.titulos_comparacion())[0]
    ruta = tmp_path / "t.db"
    conn = db.conectar(ruta)

    def guardar(id_, **cambios):
        db.guardar_trivia(conn, {"id": id_, "origen": "agente", "estado": "a_revision", "titulo": titulo, "proveedor_gen": "gemini",
                                 "pregunta": f"p {id_}", "opciones": TRIVIA["opciones"], "correcta_idx": 1, **cambios})
    guardar("si")
    guardar("ya-etiquetada")
    guardar("otro-articulo", titulo="Artículo cualquiera")
    guardar("modelo-de-respaldo", proveedor_gen="openrouter")
    guardar("rechazada", estado="rechazada")
    guardar("baseline", origen="baseline")
    db.guardar_etiqueta(conn, "ya-etiquetada", True)
    conn.close()

    conectar = db.conectar
    monkeypatch.setattr(revisar_trivias.db, "conectar", lambda *_: conectar(ruta))
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), revisar_trivias.Handler)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{servidor.server_port}/api/trivias?vista=comparacion") as r:
            datos = json.load(r)
    finally:
        servidor.shutdown()
        servidor.server_close()
    assert [t["id"] for t in datos["trivias"]] == ["si"]
    assert datos["resumen"]["comparacion_pendiente"] == 1
