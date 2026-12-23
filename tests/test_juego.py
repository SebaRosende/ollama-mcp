import json
import threading
import urllib.error
import urllib.request
from datetime import datetime

import pytest

from almacen import db
from juego import preguntas, reglas
from juego.__main__ import crear_servidor

OPCIONES = [{"texto": t, "correcta": t == "B"} for t in "ABCD"]
MARTES = datetime(2026, 12, 22, 12, tzinfo=reglas.ARGENTINA).timestamp()
DIA = 86400


def banco(n=60):
    return lambda: [{"id": f"p{i}", "deporte": f"D{i % 15}", "pregunta": f"¿Pregunta {i}?", "opciones": list("ABCD"), "correcta": i % 4,
                     "explicacion": "x", "evidencia": "cita", "titulo": f"T{i}", "url": "https://es.wikipedia.org/"} for i in range(n)]


@pytest.fixture
def conn(tmp_path):
    c = reglas.conectar(tmp_path / "juego.db")
    yield c
    c.close()


def nuevo(conn, apodo, visible=True):
    return reglas.jugador_de(conn, reglas.crear_jugador(conn, apodo, visible, MARTES))["id"]


def jugar(conn, jugador, ahora, aciertos=10, demora=0):
    r = None
    for k in range(10):
        q = reglas.pregunta_actual(conn, jugador, banco(), ahora)
        buena = reglas.desafio(conn, jugador, q["fecha"], banco())[q["i"]]["correcta"]
        r = reglas.responder(conn, jugador, q["fecha"], q["i"], buena if k < aciertos else (buena + 1) % 4, banco(), ahora + demora)
    return r


def test_solo_entra_lo_publicado(tmp_path):
    base = tmp_path / "t.db"
    c = db.conectar(base)

    def guardar(id_, publicable=None, **cambios):
        db.guardar_trivia(c, {"id": id_, "origen": "agente", "estado": "a_revision", "titulo": "Artículo", "deporte": "rugby",
                              "pregunta": f"¿Pregunta {id_}?", "opciones": OPCIONES, "evidencia": "cita", "revision_id": 123, **cambios})
        if publicable is not None:
            with c:
                c.execute("INSERT INTO etiquetas (trivia_id, ronda, publicable, motivo, revisado_en) VALUES (?, 'principal', ?, ?, 'x')",
                          (id_, publicable, None if publicable else "obvia"))
    guardar("si", 1)
    guardar("no", 0)
    guardar("sin-etiqueta")
    guardar("sin-version", 1, revision_id=None)
    guardar("sin-cita", 1, evidencia="")
    guardar("dos-correctas", 1, opciones=[{"texto": t, "correcta": t in "AB"} for t in "ABCD"])
    guardar("del-baseline", 1, origen="baseline")
    guardar("rechazada", 1, estado="rechazada")
    c.close()
    (p,) = preguntas.publicadas(base)
    assert p["id"] == "si" and p["correcta"] == 1 and p["url"].endswith("?oldid=123")


def test_la_pregunta_no_trae_la_correcta_y_hay_un_intento_por_dia(conn):
    ana = nuevo(conn, "Ana")
    q = reglas.pregunta_actual(conn, ana, banco(), MARTES)
    assert not {"correcta", "explicacion", "evidencia", "titulo", "url", "id"} & set(q)
    r = jugar(conn, ana, MARTES)
    assert r["total"] == 1500 and "debut" in r["nuevas"] and "perfecta" in r["nuevas"]
    with pytest.raises(reglas.Rechazo):
        reglas.pregunta_actual(conn, ana, banco(), MARTES + 60)
    assert reglas.pregunta_actual(conn, ana, banco(), MARTES + DIA)["i"] == 0


def test_reloj_puntos_y_respuesta_unica(conn):
    ana = nuevo(conn, "Ana")
    q = reglas.pregunta_actual(conn, ana, banco(), MARTES)
    buena = reglas.desafio(conn, ana, q["fecha"], banco())[0]["correcta"]
    # Volver a pedirla no regala tiempo.
    assert reglas.pregunta_actual(conn, ana, banco(), MARTES + 5)["restan"] == q["segundos"] - 5
    r = reglas.responder(conn, ana, q["fecha"], 0, buena, banco(), MARTES + q["segundos"] - 5)
    assert r["puntos"] == 125
    assert reglas.responder(conn, ana, q["fecha"], 0, (buena + 1) % 4, banco(), MARTES + 1)["opcion"] == buena  # no se cambia
    with pytest.raises(reglas.Rechazo):
        reglas.responder(conn, ana, q["fecha"], 1, 0, banco(), MARTES)  # todavía no se entregó
    q = reglas.pregunta_actual(conn, ana, banco(), MARTES + 100)
    buena = reglas.desafio(conn, ana, q["fecha"], banco())[1]["correcta"]
    r = reglas.responder(conn, ana, q["fecha"], 1, buena, banco(), MARTES + 100 + q["segundos"] + 3)
    assert r["opcion"] == reglas.SIN_RESPUESTA and r["puntos"] == 0


def test_no_repite_hasta_usar_todas_y_varia_los_deportes(conn):
    ana = nuevo(conn, "Ana")
    lista = lambda d, fuente=banco(): reglas.desafio(conn, ana, reglas.correr("2026-12-22", d), fuente)
    dias = [[p["id"] for p in lista(d)] for d in range(12)]
    assert len({p["deporte"] for p in lista(0)}) == 10
    assert len({i for dia in dias[:6] for i in dia}) == 60  # las 60 antes de repetir una
    for d in range(6, 12):  # y después tardan en volver
        assert not set(dias[d]) & {i for dia in dias[d - 3:d] for i in dia}
    assert [p["id"] for p in lista(0, lambda: [])] == dias[0]  # ya elegidas, no cambian


def test_cada_persona_recibe_otras_preguntas(conn):
    personas = [nuevo(conn, f"Persona {n}") for n in range(6)]
    for d in range(3):
        dia = [p["id"] for j in personas for p in reglas.desafio(conn, j, reglas.correr("2026-12-22", d), banco(200))]
        assert len(set(dia)) == 60


def test_el_mismo_hecho_con_otras_palabras_cuenta_como_repetido(conn):
    ana = nuevo(conn, "Ana")
    gemelas = lambda: [{**p, "titulo": f"T{int(p['id'][1:]) % 30}", "correcta": 0} for p in banco()()]
    hechos = [p["titulo"] for d in range(3) for p in reglas.desafio(conn, ana, reglas.correr("2026-12-22", d), gemelas)]
    assert len(set(hechos)) == 30


def test_racha_y_medianoche(conn):
    ana = nuevo(conn, "Ana")
    for d in range(3):
        r = jugar(conn, ana, MARTES + d * DIA)
    assert "ritmo" in r["nuevas"] and reglas.avance(conn, ana, MARTES + 3 * DIA)["racha"] == 3
    assert reglas.avance(conn, ana, MARTES + 4 * DIA)["racha"] == 0
    casi = MARTES + 5 * DIA + 12 * 3600 - 5
    q = reglas.pregunta_actual(conn, ana, banco(), casi)
    assert reglas.pregunta_actual(conn, ana, banco(), casi + 10)["fecha"] == q["fecha"]


def test_ranking_del_dia_y_de_la_semana(conn):
    ana, beto, caro, dani = nuevo(conn, "Ana"), nuevo(conn, "Beto"), nuevo(conn, "Caro"), nuevo(conn, "Dani", visible=False)
    jugar(conn, ana, MARTES - DIA, 9)       # lunes
    jugar(conn, ana, MARTES - 2 * DIA, 10)  # domingo: otra semana
    jugar(conn, ana, MARTES, 5)
    jugar(conn, beto, MARTES, 8)
    jugar(conn, caro, MARTES, 8)
    jugar(conn, dani, MARTES, 10)
    reglas.pregunta_actual(conn, nuevo(conn, "Eva"), banco(), MARTES)  # sin terminar: no figura
    dia = reglas.ranking(conn, "dia", ana, MARTES)
    assert [(p["puesto"], p["apodo"]) for p in dia["puestos"]] == [(1, "Beto"), (1, "Caro"), (3, "Ana")]
    semana = reglas.ranking(conn, "semana", ana, MARTES)
    assert semana["propio"]["puesto"] == 1 and semana["propio"]["puntos"] == 14 * 150
    propia = reglas.ranking(conn, "dia", dani, MARTES)["propio"]
    assert propia["puesto"] == 1 and propia["oculto"]


@pytest.mark.parametrize("apodo", ["", "ab", "x" * 17, "<b>hola</b>", "ana@mail.com", None])
def test_apodo_invalido(conn, apodo):
    with pytest.raises(reglas.Rechazo):
        reglas.crear_jugador(conn, apodo, True, MARTES)


def test_apodo_repetido_y_clave_sin_guardar(conn):
    clave = reglas.crear_jugador(conn, "La Ñata", True, MARTES)
    with pytest.raises(reglas.Rechazo):
        reglas.crear_jugador(conn, "la  ñata", True, MARTES)
    assert clave not in str([tuple(f) for f in conn.execute("SELECT * FROM jugadores")])


def test_servidor_no_expone_codigo_ni_bases_y_exige_apodo(tmp_path):
    s = crear_servidor(0, base=tmp_path / "j.db", fuente=banco())
    threading.Thread(target=s.serve_forever, daemon=True).start()

    def pedir(ruta, datos=None, **cabeceras):
        pedido = urllib.request.Request(f"http://127.0.0.1:{s.server_port}{ruta}", headers=cabeceras,
                                        data=None if datos is None else json.dumps(datos).encode())
        try:
            with urllib.request.urlopen(pedido) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()
    tipo = {"Content-Type": "application/json"}
    try:
        assert pedir("/")[0] == 200
        for ruta in ("/reglas.py", "/../reglas.py", "/%2e%2e/reglas.py", "/marca/", "/../../datos/trivias.db"):
            assert pedir(ruta)[0] == 404, ruta
        assert pedir("/api/pregunta", {}, **tipo)[0] == 401
        assert pedir("/api/jugador", {"apodo": "Ana"})[0] == 400                      # sin tipo JSON
        assert pedir("/api/estado", Host="otro.sitio")[0] == 403
        clave = json.loads(pedir("/api/jugador", {"apodo": "Ana", "visible": True}, **tipo)[1])["clave"]
        codigo, texto = pedir("/api/pregunta", {}, **tipo, **{"X-Jugador": clave})
        assert codigo == 200 and "correcta" not in texto
        assert pedir("/api/responder", {"fecha": 1, "i": "0", "opcion": 9}, **tipo, **{"X-Jugador": clave})[0] == 409
    finally:
        s.shutdown()
        s.server_close()


def test_reiniciar_el_dia_cambia_las_preguntas_y_no_toca_a_otros(conn):
    ana, beto = nuevo(conn, "Ana"), nuevo(conn, "Beto")
    ids = lambda j: {p["id"] for p in reglas.desafio(conn, j, "2026-12-22", banco())}
    jugar(conn, beto, MARTES)
    vistas, de_beto = set(), ids(beto)
    for _ in range(4):
        jugar(conn, ana, MARTES)
        assert not vistas & ids(ana)
        vistas |= ids(ana)
        reglas.reiniciar_dia(conn, ana, MARTES)
        assert reglas.avance(conn, ana, MARTES)["hechos"] == 0
    assert ids(beto) == de_beto and reglas.avance(conn, beto, MARTES)["hechos"] == 1


@pytest.mark.parametrize("en_red, codigo", [(False, 200), (True, 404)])
def test_reiniciar_no_existe_en_red(tmp_path, en_red, codigo):
    base = tmp_path / "j.db"
    c = reglas.conectar(base)
    clave = reglas.crear_jugador(c, "Ana", True, MARTES)
    c.close()
    s = crear_servidor(0, base=base, fuente=banco(), en_red=en_red)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    pedido = urllib.request.Request(f"http://127.0.0.1:{s.server_port}/api/reiniciar", data=b"{}",
                                    headers={"Content-Type": "application/json", "X-Jugador": clave})
    try:
        with urllib.request.urlopen(pedido) as r:
            obtenido = r.status
    except urllib.error.HTTPError as e:
        obtenido = e.code
    finally:
        s.shutdown()
        s.server_close()
    assert obtenido == codigo
