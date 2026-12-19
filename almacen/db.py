"""Base SQLite del proyecto: trivias, etiquetas humanas y temas.

Es la fuente de verdad (SPEC 4.4). El esquema usa SQL portable para poder
migrarlo a Postgres (la base de la app):
- tipos TEXT / INTEGER / REAL, booleanos como INTEGER 0/1;
- fechas como texto ISO 8601 en UTC;
- listas y diccionarios como JSON en columnas TEXT (en Postgres: jsonb).

Las etiquetas humanas van en una tabla aparte (`etiquetas`) porque una trivia
puede etiquetarse dos veces: la ronda "principal" y la de "consistencia"
(re-etiqueta a ciegas para medir el κ intra-anotador).

`datos/trivias.jsonl` es un export generado desde acá para versionar en git;
la base (`datos/trivias.db`) no se commitea.
"""

import csv
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUTA_DB = ROOT / "datos" / "trivias.db"
RUTA_JSONL = ROOT / "datos" / "trivias.jsonl"

# Motivos fijos del "no publicar" (SPEC 4.5).
MOTIVOS = (
    "evidencia_no_sustenta",
    "ambigua",
    "obvia",
    "desactualizada",
    "poco_interesante",
    "redaccion",
    "fuera_de_alcance",
    "otro",
)
RONDAS = ("principal", "consistencia")
ESTADOS = ("pendiente", "aprobada", "rechazada", "a_revision")

# Columnas de `trivias` en orden. Las marcadas como JSON se serializan.
COLUMNAS = (
    "id", "origen", "lote_id", "archivo", "titulo", "url", "revision_id",
    "tema_id", "categoria", "tema", "subtema", "deporte",
    "pregunta", "opciones", "correcta_idx", "evidencia", "explicacion",
    "proveedor_gen", "modelo_gen", "proveedor_rev", "modelo_rev",
    "veredicto_codigo", "veredicto_revisor",
    "estado", "estado_original", "motivo_rechazo",
    "dificultad_llm", "dificultad_revisor", "semilla",
    "creado_en", "timestamps", "version_de",
)
COLUMNAS_JSON = {"opciones", "veredicto_codigo", "veredicto_revisor", "timestamps"}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS temas (
    id        INTEGER PRIMARY KEY,
    tema      TEXT NOT NULL UNIQUE,
    deporte   TEXT NOT NULL,
    tipo      TEXT NOT NULL CHECK (tipo IN ('deportista', 'club', 'torneo', 'seleccion', 'disciplina')),
    ambito    TEXT NOT NULL CHECK (ambito IN ('local', 'exterior')),
    prioridad INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS trivias (
    id                 TEXT PRIMARY KEY,
    origen             TEXT NOT NULL,
    lote_id            TEXT,
    archivo            TEXT,
    titulo             TEXT,
    url                TEXT,
    revision_id        INTEGER,
    tema_id            INTEGER REFERENCES temas (id),
    categoria          TEXT,
    tema               TEXT,
    subtema            TEXT,
    deporte            TEXT,
    pregunta           TEXT,
    opciones           TEXT,
    correcta_idx       INTEGER,
    evidencia          TEXT,
    explicacion        TEXT,
    proveedor_gen      TEXT,
    modelo_gen         TEXT,
    proveedor_rev      TEXT,
    modelo_rev         TEXT,
    veredicto_codigo   TEXT,
    veredicto_revisor  TEXT,
    estado             TEXT NOT NULL CHECK (estado IN ('pendiente', 'aprobada', 'rechazada', 'a_revision')),
    estado_original    TEXT,
    motivo_rechazo     TEXT,
    dificultad_llm     TEXT,
    dificultad_revisor TEXT,
    semilla            INTEGER,
    creado_en          TEXT NOT NULL,
    timestamps         TEXT,
    version_de         TEXT REFERENCES trivias (id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS ix_trivias_origen ON trivias (origen);
CREATE INDEX IF NOT EXISTS ix_trivias_estado ON trivias (estado);

CREATE TABLE IF NOT EXISTS etiquetas (
    id           INTEGER PRIMARY KEY,
    trivia_id    TEXT NOT NULL REFERENCES trivias (id) ON DELETE CASCADE,
    ronda        TEXT NOT NULL CHECK (ronda IN ('principal', 'consistencia')),
    publicable   INTEGER NOT NULL CHECK (publicable IN (0, 1)),
    motivo       TEXT CHECK (motivo IS NULL OR motivo IN (
                     'evidencia_no_sustenta', 'ambigua', 'obvia', 'desactualizada',
                     'poco_interesante', 'redaccion', 'fuera_de_alcance', 'otro')),
    comentario   TEXT,
    revisado_por TEXT,
    revisado_en  TEXT NOT NULL,
    UNIQUE (trivia_id, ronda),
    CHECK (publicable = 1 OR motivo IS NOT NULL),
    CHECK (motivo IS NULL OR publicable = 0),
    CHECK (motivo IS NULL OR motivo <> 'otro' OR comentario IS NOT NULL)
);
"""


def ahora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def conectar(ruta=None):
    """Abre la base (la crea si no existe) con el esquema al día."""
    ruta = Path(ruta or RUTA_DB)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    # timeout: el agente y la UI escriben a la vez; se espera al lock.
    conn = sqlite3.connect(ruta, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.executescript(ESQUEMA)
    _migrar_tipo_disciplina(conn)
    columnas = {fila["name"] for fila in conn.execute("PRAGMA table_info(trivias)")}
    if "version_de" not in columnas:
        conn.execute(
            "ALTER TABLE trivias ADD COLUMN version_de TEXT "
            "REFERENCES trivias (id) ON DELETE SET NULL"
        )
    return conn


def _migrar_tipo_disciplina(conn):
    """Bases creadas antes de 2026-12-19: rehace `temas` para aceptar tipo 'disciplina'.

    SQLite no permite cambiar un CHECK; se copia la tabla conservando los ids
    (trivias.tema_id los referencia). Idempotente.
    """
    sql = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='temas'").fetchone()
    if sql is None or "'disciplina'" in sql[0]:
        return
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        with conn:
            conn.execute("""CREATE TABLE temas_nueva (
                id        INTEGER PRIMARY KEY,
                tema      TEXT NOT NULL UNIQUE,
                deporte   TEXT NOT NULL,
                tipo      TEXT NOT NULL CHECK (tipo IN ('deportista', 'club', 'torneo', 'seleccion', 'disciplina')),
                ambito    TEXT NOT NULL CHECK (ambito IN ('local', 'exterior')),
                prioridad INTEGER NOT NULL DEFAULT 1
            )""")
            conn.execute("INSERT INTO temas_nueva SELECT id, tema, deporte, tipo, ambito, prioridad FROM temas")
            conn.execute("DROP TABLE temas")
            conn.execute("ALTER TABLE temas_nueva RENAME TO temas")
    finally:
        conn.execute("PRAGMA foreign_keys = ON")


# ---------------------------------------------------------------- trivias

def _a_fila(registro):
    fila = {}
    for col in COLUMNAS:
        valor = registro.get(col)
        if col in COLUMNAS_JSON and valor is not None:
            valor = json.dumps(valor, ensure_ascii=False)
        fila[col] = valor
    fila["creado_en"] = fila["creado_en"] or ahora()
    return fila


def _a_dict(fila):
    registro = dict(fila)
    for col in COLUMNAS_JSON:
        if registro.get(col) is not None:
            registro[col] = json.loads(registro[col])
    return registro


def guardar_trivia(conn, registro):
    """Inserta o reemplaza una trivia (clave: id). Devuelve el id."""
    if registro.get("estado") not in ESTADOS:
        raise ValueError(f"estado inválido: {registro.get('estado')!r}")
    fila = _a_fila(registro)
    columnas = ", ".join(COLUMNAS)
    marcas = ", ".join(f":{c}" for c in COLUMNAS)
    actualizar = ", ".join(f"{c} = excluded.{c}" for c in COLUMNAS if c != "id")
    with conn:
        conn.execute(
            f"INSERT INTO trivias ({columnas}) VALUES ({marcas}) "
            f"ON CONFLICT (id) DO UPDATE SET {actualizar}",
            fila,
        )
    return fila["id"]


def borrar_origen(conn, origen):
    """Borra todas las trivias de un origen (y sus etiquetas, por cascada)."""
    with conn:
        conn.execute("DELETE FROM trivias WHERE origen = ?", (origen,))


def listar_trivias(conn, origen=None, estados=None):
    """Trivias como dicts (JSON ya decodificado), en orden de creación."""
    sql = "SELECT * FROM trivias"
    condiciones, params = [], []
    if origen is not None:
        condiciones.append("origen = ?")
        params.append(origen)
    if estados is not None:
        estados = list(estados)
        condiciones.append(f"estado IN ({', '.join('?' * len(estados))})")
        params.extend(estados)
    if condiciones:
        sql += " WHERE " + " AND ".join(condiciones)
    sql += " ORDER BY creado_en DESC, rowid DESC"
    return [_a_dict(f) for f in conn.execute(sql, params)]


def obtener_trivia(conn, trivia_id):
    fila = conn.execute("SELECT * FROM trivias WHERE id = ?", (trivia_id,)).fetchone()
    return _a_dict(fila) if fila else None


def guardar_veredicto_revisor(conn, trivia_id, veredicto, modelo, proveedor="openrouter"):
    """Persiste el veredicto LLM y actualiza el estado de la trivia."""
    pasa = veredicto["sustenta_respuesta"] and veredicto["unica_correcta"]
    estado = "a_revision" if pasa else "rechazada"
    motivo = None if pasa else veredicto.get("motivo")
    with conn:
        conn.execute(
            """UPDATE trivias
               SET proveedor_rev = ?, modelo_rev = ?, veredicto_revisor = ?,
                   estado = ?, motivo_rechazo = ?, dificultad_revisor = ?
               WHERE id = ?""",
            (proveedor, modelo, json.dumps(veredicto, ensure_ascii=False),
             estado, motivo, veredicto.get("dificultad_sugerida"), trivia_id),
        )


# -------------------------------------------------------------- etiquetas

def guardar_etiqueta(conn, trivia_id, publicable, motivo=None, comentario=None,
                     ronda="principal", revisado_por=None):
    """Guarda (o corrige) la decisión humana de una trivia en una ronda."""
    if ronda not in RONDAS:
        raise ValueError(f"ronda inválida: {ronda!r}")
    if publicable:
        motivo = None
    elif motivo not in MOTIVOS:
        raise ValueError(f"motivo inválido: {motivo!r}")
    if motivo == "otro" and not (comentario or "").strip():
        raise ValueError('el motivo "otro" requiere comentario')
    with conn:
        conn.execute(
            """INSERT INTO etiquetas
                   (trivia_id, ronda, publicable, motivo, comentario, revisado_por, revisado_en)
               VALUES (?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT (trivia_id, ronda) DO UPDATE SET
                   publicable = excluded.publicable, motivo = excluded.motivo,
                   comentario = excluded.comentario, revisado_por = excluded.revisado_por,
                   revisado_en = excluded.revisado_en""",
            (trivia_id, ronda, int(bool(publicable)), motivo,
             (comentario or "").strip() or None, revisado_por, ahora()),
        )


def etiquetas(conn, ronda="principal"):
    """{trivia_id: etiqueta} de una ronda."""
    filas = conn.execute("SELECT * FROM etiquetas WHERE ronda = ?", (ronda,))
    return {
        f["trivia_id"]: {
            "publicable": bool(f["publicable"]), "motivo": f["motivo"],
            "comentario": f["comentario"], "revisado_por": f["revisado_por"],
            "revisado_en": f["revisado_en"],
        }
        for f in filas
    }


# ------------------------------------------------------------------ temas

def importar_temas(conn, ruta_csv):
    """Carga o actualiza temas desde el CSV editable (clave: tema).

    Columnas: tema, deporte, tipo, ambito, prioridad. Devuelve cuántos leyó.
    """
    with open(ruta_csv, encoding="utf-8-sig", newline="") as f:
        filas = [
            {k: (v or "").strip() for k, v in fila.items()}
            for fila in csv.DictReader(f)
        ]
    filas = [f for f in filas if f.get("tema")]
    with conn:
        for fila in filas:
            conn.execute(
                """INSERT INTO temas (tema, deporte, tipo, ambito, prioridad)
                   VALUES (:tema, :deporte, :tipo, :ambito, :prioridad)
                   ON CONFLICT (tema) DO UPDATE SET
                       deporte = excluded.deporte, tipo = excluded.tipo,
                       ambito = excluded.ambito, prioridad = excluded.prioridad""",
                {**fila, "prioridad": int(fila.get("prioridad") or 1)},
            )
    return len(filas)


def listar_temas(conn):
    return [dict(f) for f in conn.execute("SELECT * FROM temas ORDER BY id")]


def obtener_tema(conn, tema_id):
    fila = conn.execute("SELECT * FROM temas WHERE id = ?", (tema_id,)).fetchone()
    return dict(fila) if fila else None


# ----------------------------------------------------------------- export

def exportar_jsonl(conn, ruta=None):
    """Escribe todas las trivias, con sus etiquetas, a un .jsonl ordenado.

    Es la copia versionable de la base: se regenera entera cada vez.
    """
    ruta = Path(ruta or RUTA_JSONL)
    principal = etiquetas(conn, "principal")
    consistencia = etiquetas(conn, "consistencia")
    # El export versionable conserva el orden temporal ascendente. La UI usa
    # listar_trivias(), que sí devuelve las más nuevas primero.
    registros = sorted(
        listar_trivias(conn),
        key=lambda registro: (registro.get("creado_en") or "", registro["id"]),
    )
    with open(ruta, "w", encoding="utf-8", newline="\n") as f:
        for r in registros:
            r["etiqueta_humana"] = principal.get(r["id"])
            r["etiqueta_consistencia"] = consistencia.get(r["id"])
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return len(registros)
