"""Reglas del juego y ranking. Todo se calcula acá: el navegador nunca recibe la correcta antes de responder."""

import hashlib
import json
import math
import re
import secrets
import sqlite3
from collections import Counter
from datetime import date, datetime, timedelta, timezone

LARGO = 10
LETRAS_POR_SEGUNDO = 17   # lectura cómoda; ese tiempo no descuenta puntos
PARA_RESPONDER = 10       # segundos después de leer, en los que baja el bono
TOLERANCIA = 1.0          # demora de red
PUNTOS_ACIERTO, PUNTOS_BONO = 100, 50
SIN_RESPUESTA = -1
PUESTOS = 20
ARGENTINA = timezone(timedelta(hours=-3))  # sin horario de verano; evita depender de tzdata en Windows

ESQUEMA = """
CREATE TABLE IF NOT EXISTS jugadores (
    id INTEGER PRIMARY KEY, clave TEXT NOT NULL UNIQUE, apodo TEXT NOT NULL, apodo_norm TEXT NOT NULL UNIQUE,
    visible INTEGER NOT NULL DEFAULT 1, creado REAL NOT NULL);
-- Copia de las preguntas del día: no cambia aunque después se despublique una.
-- Cada persona tiene las suyas, para que no se junten a responder.
CREATE TABLE IF NOT EXISTS desafios_jugador (
    jugador INTEGER NOT NULL REFERENCES jugadores (id), fecha TEXT NOT NULL, preguntas TEXT NOT NULL,
    PRIMARY KEY (jugador, fecha));
CREATE TABLE IF NOT EXISTS intentos (
    jugador INTEGER NOT NULL REFERENCES jugadores (id), fecha TEXT NOT NULL, terminado REAL,
    puntos INTEGER NOT NULL DEFAULT 0, aciertos INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (jugador, fecha));
CREATE TABLE IF NOT EXISTS respuestas (
    jugador INTEGER NOT NULL, fecha TEXT NOT NULL, i INTEGER NOT NULL, pregunta TEXT NOT NULL, deporte TEXT NOT NULL,
    vence REAL NOT NULL, opcion INTEGER, acierto INTEGER, puntos INTEGER, fuente INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (jugador, fecha, i), FOREIGN KEY (jugador, fecha) REFERENCES intentos (jugador, fecha));
"""

# (id, nombre, cómo se gana, meta, dato que cuenta)
INSIGNIAS = [
    ("debut", "Debut", "Completá un desafío del día", 1, "hechos"),
    ("ritmo", "Buen ritmo", "Hacé el desafío 3 días seguidos", 3, "mejor_racha"),
    ("constancia", "Constancia", "Hacé el desafío 7 días seguidos", 7, "mejor_racha"),
    ("perfecta", "Partida perfecta", f"Acertá las {LARGO} de un desafío", 1, "perfectas"),
    ("reflejos", "Reflejos", "Cobrá 20 bonos completos por rapidez", 20, "rapidas"),
    ("polideportivo", "Polideportivo", "Acertá en 25 deportes distintos", 25, "deportes"),
    ("cien", "Cien aciertos", "Llegá a 100 respuestas correctas", 100, "aciertos"),
    ("fuente", "Voy a la fuente", "Abrí la fuente de 10 respuestas", 10, "fuentes"),
]


class Rechazo(Exception):
    """Pedido que no se puede cumplir; el texto se le muestra a la persona."""


def conectar(ruta):
    conn = sqlite3.connect(ruta, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(ESQUEMA)
    return conn


def fecha_de(ahora):
    return datetime.fromtimestamp(ahora, ARGENTINA).date().isoformat()


def correr(fecha, dias):
    return (date.fromisoformat(fecha) + timedelta(days=dias)).isoformat()


# --- Jugadores ---
def _resumen(clave):
    return hashlib.sha256(clave.encode()).hexdigest()


def crear_jugador(conn, apodo, visible, ahora):
    apodo = " ".join(str(apodo or "").split())
    if not re.fullmatch(r"[^\W_][\w .-]{1,14}[\w.]", apodo):
        raise Rechazo("El apodo lleva de 3 a 16 letras o números.")
    clave = secrets.token_urlsafe(24)
    try:
        conn.execute("INSERT INTO jugadores (clave, apodo, apodo_norm, visible, creado) VALUES (?, ?, ?, ?, ?)",
                     (_resumen(clave), apodo, apodo.casefold(), int(bool(visible)), ahora))
    except sqlite3.IntegrityError:
        raise Rechazo("Ese apodo ya está en uso. Probá con otro.") from None
    return clave


def jugador_de(conn, clave):
    return conn.execute("SELECT * FROM jugadores WHERE clave = ?", (_resumen(clave or ""),)).fetchone()


# --- Desafío del día ---
def _hecho(p):
    """Dos preguntas del mismo artículo con la misma respuesta cuentan como una sola."""
    return p["titulo"], p["opciones"][p["correcta"]].casefold()


def desafio(conn, jugador, fecha, preguntas):
    """Las preguntas de esa persona en esa fecha. La primera vez las elige.

    Evita las que ese día le tocaron a otra. No repite ninguna hasta haber usado todas; después vuelven las más viejas. Dentro de eso, los deportes más variados posible.
    """
    guardadas = lambda: conn.execute("SELECT preguntas FROM desafios_jugador WHERE jugador = ? AND fecha = ?",
                                     (jugador, fecha)).fetchone()
    if fila := guardadas():
        return json.loads(fila["preguntas"])
    usos, ultimo, n = {}, {}, 0
    for n, (texto,) in enumerate(conn.execute(
            "SELECT preguntas FROM desafios_jugador WHERE jugador = ? ORDER BY rowid", (jugador,)), 1):
        for p in json.loads(texto):
            usos[_hecho(p)] = usos.get(_hecho(p), 0) + 1
            ultimo[_hecho(p)] = n
    ajenas = {_hecho(p) for (texto,) in conn.execute(
        "SELECT preguntas FROM desafios_jugador WHERE fecha = ? AND jugador <> ?", (fecha, jugador)) for p in json.loads(texto)}
    azar = lambda texto: int.from_bytes(hashlib.sha256(f"{fecha} {jugador} {texto}".encode()).digest()[:6]) / 2**48
    unicas = {_hecho(p): p for p in sorted(preguntas(), key=lambda p: azar(p["id"]))}
    # Primero las menos usadas que hoy no tenga otra persona; al empezar otra vuelta, las recientes esperan.
    reciente = n - len(unicas) // LARGO // 2
    turno = {h: (usos.get(h, 0), h in ajenas, h in ultimo and ultimo[h] > reciente) for h in unicas}
    orden = sorted(unicas.values(), key=lambda p: turno[_hecho(p)])
    # Los deportes con más preguntas por usar salen más seguido: así no se juntan todas al final.
    quedan = Counter(p["deporte"] for p in orden if turno[_hecho(p)] == turno[_hecho(orden[0])])
    # Una por deporte; dos o más solo si tiene tantas que con una por día sobrarían.
    van, primero, resto = Counter(), [], []
    for p in orden:
        cabe = van[p["deporte"]] < max(1, math.ceil(quedan[p["deporte"]] * LARGO / quedan.total()))
        (primero if cabe else resto).append(p)
        van[p["deporte"]] += 1
    primero.sort(key=lambda p: -azar(p["deporte"] + p["id"]) ** (1 / max(1, quedan[p["deporte"]])))
    elegidas = sorted(primero + resto, key=lambda p: turno[_hecho(p)])[:LARGO]
    if len(elegidas) < LARGO:
        raise Rechazo("Todavía no hay preguntas suficientes para el desafío.")
    conn.execute("INSERT OR IGNORE INTO desafios_jugador VALUES (?, ?, ?)",
                 (jugador, fecha, json.dumps(elegidas, ensure_ascii=False)))
    return json.loads(guardadas()["preguntas"])


def segundos_de(p):
    return math.ceil((len(p["pregunta"]) + len(" ".join(p["opciones"]))) / LETRAS_POR_SEGUNDO) + PARA_RESPONDER


def puntos_de(acierto, restan):
    return PUNTOS_ACIERTO + round(PUNTOS_BONO * min(1, max(0, restan) / PARA_RESPONDER)) if acierto else 0


def _intento_abierto(conn, jugador, ahora):
    """Hoy; o ayer, si la medianoche encontró a la persona jugando."""
    hoy = fecha_de(ahora)
    ayer = conn.execute("""
        SELECT i.fecha FROM intentos i WHERE i.jugador = ? AND i.fecha = ? AND i.terminado IS NULL
          AND (SELECT max(vence) FROM respuestas r WHERE r.jugador = i.jugador AND r.fecha = i.fecha) > ?""",
                        (jugador, correr(hoy, -1), ahora - 600)).fetchone()
    return ayer["fecha"] if ayer else hoy


def pregunta_actual(conn, jugador, preguntas, ahora):
    """Empieza o sigue el desafío. Devuelve la pregunta sin la correcta; el reloj arranca al entregarla."""
    fecha = _intento_abierto(conn, jugador, ahora)
    lista = desafio(conn, jugador, fecha, preguntas)
    conn.execute("INSERT OR IGNORE INTO intentos (jugador, fecha) VALUES (?, ?)", (jugador, fecha))
    if conn.execute("SELECT terminado FROM intentos WHERE jugador = ? AND fecha = ?", (jugador, fecha)).fetchone()[0]:
        raise Rechazo("Ya hiciste el desafío de hoy.")
    abierta = conn.execute("SELECT i FROM respuestas WHERE jugador = ? AND fecha = ? AND opcion IS NULL",
                           (jugador, fecha)).fetchone()
    i = abierta["i"] if abierta else conn.execute(
        "SELECT count(*) FROM respuestas WHERE jugador = ? AND fecha = ?", (jugador, fecha)).fetchone()[0]
    p = lista[i]
    if not abierta:
        conn.execute("INSERT OR IGNORE INTO respuestas (jugador, fecha, i, pregunta, deporte, vence) VALUES (?, ?, ?, ?, ?, ?)",
                     (jugador, fecha, i, p["id"], p["deporte"], ahora + segundos_de(p)))
    vence = conn.execute("SELECT vence FROM respuestas WHERE jugador = ? AND fecha = ? AND i = ?",
                         (jugador, fecha, i)).fetchone()[0]
    marcas = [bool(f[0]) for f in conn.execute(
        "SELECT acierto FROM respuestas WHERE jugador = ? AND fecha = ? AND opcion IS NOT NULL ORDER BY i", (jugador, fecha))]
    puntos = conn.execute("SELECT puntos FROM intentos WHERE jugador = ? AND fecha = ?", (jugador, fecha)).fetchone()[0]
    return {"fecha": fecha, "i": i, "largo": LARGO, "deporte": p["deporte"], "pregunta": p["pregunta"],
            "opciones": p["opciones"], "segundos": segundos_de(p), "restan": max(0, vence - ahora),
            "marcas": marcas, "puntos": puntos}


def responder(conn, jugador, fecha, i, opcion, preguntas, ahora):
    if not (isinstance(i, int) and isinstance(opcion, int) and -1 <= opcion <= 3 and isinstance(fecha, str)):
        raise Rechazo("Respuesta inválida.")
    antes = ganadas(conn, jugador, ahora)
    fila = conn.execute("SELECT * FROM respuestas WHERE jugador = ? AND fecha = ? AND i = ?", (jugador, fecha, i)).fetchone()
    if not fila:
        raise Rechazo("Esa pregunta no está en juego.")
    p = desafio(conn, jugador, fecha, preguntas)[i]
    if fila["opcion"] is None:
        restan = fila["vence"] - ahora
        if restan < -TOLERANCIA:
            opcion = SIN_RESPUESTA
        acierto = opcion == p["correcta"]
        # La condición `opcion IS NULL` deja pasar un solo envío aunque lleguen dos juntos.
        cambio = conn.execute("""UPDATE respuestas SET opcion = ?, acierto = ?, puntos = ?
                                 WHERE jugador = ? AND fecha = ? AND i = ? AND opcion IS NULL""",
                              (opcion, int(acierto), puntos_de(acierto, restan), jugador, fecha, i)).rowcount
        if cambio:
            conn.execute("""UPDATE intentos SET
                puntos = (SELECT coalesce(sum(puntos), 0) FROM respuestas r WHERE r.jugador = intentos.jugador AND r.fecha = intentos.fecha),
                aciertos = (SELECT coalesce(sum(acierto), 0) FROM respuestas r WHERE r.jugador = intentos.jugador AND r.fecha = intentos.fecha),
                terminado = CASE WHEN ? THEN ? END WHERE jugador = ? AND fecha = ?""",
                         (i == LARGO - 1, ahora, jugador, fecha))
        fila = conn.execute("SELECT * FROM respuestas WHERE jugador = ? AND fecha = ? AND i = ?", (jugador, fecha, i)).fetchone()
    total = conn.execute("SELECT puntos FROM intentos WHERE jugador = ? AND fecha = ?", (jugador, fecha)).fetchone()[0]
    return {"i": i, "opcion": fila["opcion"], "correcta": p["correcta"], "puntos": fila["puntos"], "total": total,
            "explicacion": p["explicacion"], "titulo": p["titulo"], "url": p["url"], "id": p["id"],
            "nuevas": sorted(ganadas(conn, jugador, ahora) - antes)}


def reiniciar_dia(conn, jugador, ahora):
    """Para probar: borra el intento de hoy. El próximo pedido elige otras preguntas."""
    hoy = fecha_de(ahora)
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute("DELETE FROM respuestas WHERE jugador = ? AND fecha = ?", (jugador, hoy))
        conn.execute("DELETE FROM intentos WHERE jugador = ? AND fecha = ?", (jugador, hoy))
        # El descartado se guarda: así cuenta como usado y sus preguntas no vuelven enseguida.
        conn.execute("UPDATE desafios_jugador SET fecha = ? WHERE jugador = ? AND fecha = ?",
                     (f"descartado {ahora} {secrets.token_hex(4)}", jugador, hoy))
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise


def abrir_fuente(conn, jugador, fecha, i):
    conn.execute("UPDATE respuestas SET fuente = 1 WHERE jugador = ? AND fecha = ? AND i = ? AND opcion IS NOT NULL",
                 (jugador, fecha, i))


# --- Avance e insignias: se calculan de las respuestas ---
def avance(conn, jugador, ahora):
    t = conn.execute("""SELECT coalesce(sum(acierto), 0) aciertos, coalesce(sum(puntos), 0) puntos, coalesce(sum(fuente), 0) fuentes,
        coalesce(sum(puntos = ?), 0) rapidas, count(DISTINCT CASE WHEN acierto THEN deporte END) deportes
        FROM respuestas WHERE jugador = ?""", (PUNTOS_ACIERTO + PUNTOS_BONO, jugador)).fetchone()
    hechos = conn.execute("SELECT fecha, aciertos FROM intentos WHERE jugador = ? AND terminado IS NOT NULL ORDER BY fecha",
                          (jugador,)).fetchall()
    racha = mejor = 0
    anterior = None
    for h in hechos:
        racha = racha + 1 if anterior and correr(anterior, 1) == h["fecha"] else 1
        mejor, anterior = max(mejor, racha), h["fecha"]
    if anterior and anterior < correr(fecha_de(ahora), -1):
        racha = 0
    return {**dict(t), "hechos": len(hechos), "perfectas": sum(h["aciertos"] == LARGO for h in hechos),
            "racha": racha, "mejor_racha": mejor}


def insignias(conn, jugador, ahora):
    van = avance(conn, jugador, ahora) if jugador else {}
    return [{"id": id_, "nombre": nombre, "como": como, "meta": meta, "van": min(meta, van.get(dato, 0)),
             "ganada": van.get(dato, 0) >= meta} for id_, nombre, como, meta, dato in INSIGNIAS]


def ganadas(conn, jugador, ahora):
    return {i["id"] for i in insignias(conn, jugador, ahora) if i["ganada"]}


# --- Ranking ---
def ranking(conn, tabla, jugador, ahora):
    """Del día o de la semana (lunes a domingo). Cuentan los desafíos completos. Mismo puntaje y aciertos, mismo puesto."""
    hoy = fecha_de(ahora)
    desde = hoy if tabla == "dia" else correr(hoy, -date.fromisoformat(hoy).weekday())
    filas = conn.execute("""SELECT j.id, j.apodo, j.visible, sum(i.puntos) puntos, sum(i.aciertos) aciertos, count(*) dias
        FROM intentos i JOIN jugadores j ON j.id = i.jugador
        WHERE i.fecha BETWEEN ? AND ? AND i.terminado IS NOT NULL
        GROUP BY j.id ORDER BY puntos DESC, aciertos DESC, j.apodo_norm""", (desde, hoy)).fetchall()
    lista, previo, puesto = [], None, 0
    for f in filas:
        if not f["visible"] and f["id"] != jugador:
            continue
        if (f["puntos"], f["aciertos"]) != previo:
            puesto, previo = len(lista) + 1, (f["puntos"], f["aciertos"])
        lista.append({"puesto": puesto, "apodo": f["apodo"], "puntos": f["puntos"], "aciertos": f["aciertos"],
                      "dias": f["dias"], "propio": f["id"] == jugador, "oculto": not f["visible"]})
    return {"tabla": tabla, "desde": desde, "hasta": hoy, "total": len(lista), "puestos": lista[:PUESTOS],
            "propio": next((p for p in lista if p["propio"]), None)}


def estado(conn, jugador, ahora):
    """Lo que necesita la portada."""
    hoy = fecha_de(ahora)
    manana = datetime.combine(date.fromisoformat(correr(hoy, 1)), datetime.min.time(), ARGENTINA).timestamp()
    base = {"fecha": hoy, "falta": manana - ahora, "largo": LARGO, "insignias": insignias(conn, jugador and jugador["id"], ahora)}
    if not jugador:
        return {**base, "apodo": None}
    fecha = _intento_abierto(conn, jugador["id"], ahora)
    intento = conn.execute("SELECT * FROM intentos WHERE jugador = ? AND fecha = ?", (jugador["id"], fecha)).fetchone()
    respuestas = conn.execute("SELECT acierto FROM respuestas WHERE jugador = ? AND fecha = ? AND opcion IS NOT NULL ORDER BY i",
                              (jugador["id"], fecha)).fetchall()
    return {**base, "apodo": jugador["apodo"], "visible": bool(jugador["visible"]), "avance": avance(conn, jugador["id"], ahora),
            "hoy": intento and {"fecha": fecha, "terminado": bool(intento["terminado"]), "puntos": intento["puntos"],
                                "aciertos": intento["aciertos"], "marcas": [bool(r[0]) for r in respuestas]}}


def repaso(conn, jugador, preguntas, ahora):
    """Las respuestas del desafío terminado más reciente."""
    intento = conn.execute("SELECT * FROM intentos WHERE jugador = ? AND terminado IS NOT NULL ORDER BY fecha DESC LIMIT 1",
                           (jugador,)).fetchone()
    if not intento:
        raise Rechazo("Todavía no completaste ningún desafío.")
    lista = desafio(conn, jugador, intento["fecha"], preguntas)
    filas = conn.execute("SELECT * FROM respuestas WHERE jugador = ? AND fecha = ? ORDER BY i", (jugador, intento["fecha"]))
    return {"fecha": intento["fecha"], "puntos": intento["puntos"], "aciertos": intento["aciertos"],
            "avance": avance(conn, jugador, ahora),
            "respuestas": [{"i": f["i"], "acierto": bool(f["acierto"]), "opcion": f["opcion"],
                            **{k: lista[f["i"]][k] for k in ("pregunta", "opciones", "correcta", "titulo", "url")}} for f in filas]}
