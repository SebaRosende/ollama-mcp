import json
import re

from almacen import db
from juego import exportar as ex

OPCIONES = [{"texto": t, "correcta": t == "B"} for t in "ABCD"]
CAMPOS = {"id", "deporte", "grupo", "superficie", "tipo_tema", "pregunta", "opciones", "correcta",
          "explicacion", "evidencia", "fuente"}


def _guardar(conn, id_, publicable=None, **cambios):
    db.guardar_trivia(conn, {
        "id": id_, "origen": "agente", "estado": "a_revision", "titulo": "Artículo", "deporte": "rugby",
        "pregunta": f"¿Pregunta {id_}?", "opciones": OPCIONES, "evidencia": "cita", "revision_id": 123, **cambios})
    if publicable is not None:
        with conn:
            conn.execute("INSERT INTO etiquetas (trivia_id, ronda, publicable, motivo, revisado_en) "
                         "VALUES (?, 'principal', ?, ?, '2026-01-01')",
                         (id_, publicable, None if publicable else "obvia"))


def test_solo_exporta_lo_publicado_y_sin_campos_internos(tmp_path):
    base = tmp_path / "t.db"
    conn = db.conectar(base)
    _guardar(conn, "si", 1)
    _guardar(conn, "no", 0)
    _guardar(conn, "sin-etiqueta")
    _guardar(conn, "sin-version", 1, revision_id=None)
    _guardar(conn, "sin-cita", 1, evidencia="")
    _guardar(conn, "dos-correctas", 1, opciones=[{"texto": t, "correcta": t in "AB"} for t in "ABCD"])
    _guardar(conn, "del-baseline", 1, origen="baseline")
    _guardar(conn, "rechazada", 1, estado="rechazada")
    conn.close()

    _, preguntas, descartadas = ex.exportar(base, tmp_path / "p.json")
    assert [p["id"] for p in preguntas] == ["si"] and descartadas == 3
    guardada = json.loads((tmp_path / "p.json").read_text(encoding="utf-8"))["preguntas"][0]
    assert set(guardada) == CAMPOS
    assert guardada["correcta"] == 1 and guardada["opciones"] == list("ABCD")
    assert guardada["fuente"]["url_version"].endswith("?oldid=123")


def test_un_grupo_se_ofrece_solo_si_alcanza(tmp_path):
    base = tmp_path / "t.db"
    conn = db.conectar(base)
    for i in range(ex.MIN_GRUPO):
        _guardar(conn, f"r{i}", 1)
    _guardar(conn, "h", 1, deporte="hockey")
    conn.close()
    grupos, preguntas, _ = ex.exportar(base, tmp_path / "p.json")
    assert [g["id"] for g in grupos] == ["rugby"] and len(preguntas) == ex.MIN_GRUPO + 1


def test_toda_superficie_y_grupo_tiene_dibujo():
    codigo = (ex.RAIZ / "juego" / "canchas.js").read_text(encoding="utf-8")
    dibujadas = set(re.findall(r"^    (\w+): \{ w:", codigo, re.M))
    assert set(ex.SUPERFICIE_DE.values()) | {"neutra"} <= dibujadas
    app = (ex.RAIZ / "juego" / "app.js").read_text(encoding="utf-8")
    assert all(re.search(rf"\b{g}: \"", app) for g in ex.GRUPOS)
