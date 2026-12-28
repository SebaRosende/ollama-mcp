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
la base (`datos/trivias.db`) no se commitea. En un clon se arma desde el export
con `python -m almacen.importar`.
"""

import csv
import json
import random
import re
import sqlite3
import unicodedata
from datetime import datetime, timedelta, timezone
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
    "proveedor_gen", "modelo_gen", "proveedor_rev", "modelo_rev", "mismo_proveedor",
    "veredicto_codigo", "veredicto_revisor",
    "estado", "estado_original", "motivo_rechazo",
    "dificultad_llm", "dificultad_revisor", "semilla",
    "creado_en", "timestamps", "version_de", "revision_calidad",
)
COLUMNAS_JSON = {"opciones", "veredicto_codigo", "veredicto_revisor", "timestamps", "revision_calidad"}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS temas (
    id        INTEGER PRIMARY KEY,
    tema      TEXT NOT NULL UNIQUE,
    deporte   TEXT NOT NULL,
    tipo      TEXT NOT NULL CHECK (tipo IN ('deportista', 'club', 'torneo', 'seleccion', 'disciplina')),
    ambito    TEXT NOT NULL CHECK (ambito IN ('local', 'exterior')),
    prioridad INTEGER NOT NULL DEFAULT 1,
    estado    TEXT NOT NULL DEFAULT 'activo' CHECK (estado IN ('activo', 'agotado')),
    motivo_agotado TEXT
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
    mismo_proveedor    INTEGER,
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
    version_de         TEXT REFERENCES trivias (id) ON DELETE SET NULL,
    revision_calidad   TEXT
);
CREATE INDEX IF NOT EXISTS ix_trivias_origen ON trivias (origen);
CREATE INDEX IF NOT EXISTS ix_trivias_estado ON trivias (estado);
CREATE INDEX IF NOT EXISTS ix_trivias_tema ON trivias (tema_id);
CREATE INDEX IF NOT EXISTS ix_trivias_lote ON trivias (lote_id);
CREATE INDEX IF NOT EXISTS ix_trivias_estado_origen ON trivias (estado, origen);

-- Temas asignados a cada lote, para decidir al cerrarlo cuáles se agotaron.
CREATE TABLE IF NOT EXISTS lote_temas (
    lote_id TEXT NOT NULL,
    tema_id INTEGER NOT NULL REFERENCES temas (id),
    PRIMARY KEY (lote_id, tema_id)
);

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

-- Muestra fija de la ronda de consistencia: se sortea una sola vez.
CREATE TABLE IF NOT EXISTS muestra_consistencia (
    trivia_id TEXT PRIMARY KEY REFERENCES trivias (id) ON DELETE CASCADE,
    orden     INTEGER NOT NULL,
    creado_en TEXT NOT NULL
);
"""

# Búsqueda de texto completo (FTS5) sobre pregunta, respuesta correcta y
# evidencia, para traer candidatas parecidas sin cargar toda la base.
# `trivias_fts_ids` da a cada trivia un entero estable (el rowid de la tabla
# FTS): así los triggers borran y actualizan por clave, sin recorrer la tabla.
# Sin "INSERT OR IGNORE" en los triggers: dentro de un upsert, SQLite aplica
# la política de conflicto de la sentencia externa y el IGNORE no rige.
ESQUEMA_BUSQUEDA = """
CREATE INDEX IF NOT EXISTS ix_trivias_version ON trivias (version_de);
CREATE TABLE IF NOT EXISTS trivias_fts_ids (
    n         INTEGER PRIMARY KEY,
    trivia_id TEXT NOT NULL UNIQUE
);
CREATE VIRTUAL TABLE IF NOT EXISTS trivias_fts USING fts5 (
    pregunta, correcta, evidencia,
    tokenize = 'unicode61 remove_diacritics 2'
);
CREATE TRIGGER IF NOT EXISTS trivias_fts_ai AFTER INSERT ON trivias BEGIN
    INSERT INTO trivias_fts_ids (trivia_id)
        SELECT new.id WHERE NOT EXISTS (SELECT 1 FROM trivias_fts_ids WHERE trivia_id = new.id);
    INSERT INTO trivias_fts (rowid, pregunta, correcta, evidencia) VALUES (
        (SELECT n FROM trivias_fts_ids WHERE trivia_id = new.id),
        coalesce(new.pregunta, ''),
        CASE WHEN new.correcta_idx IS NULL OR NOT json_valid(new.opciones) THEN ''
             ELSE coalesce(json_extract(new.opciones, '$[' || new.correcta_idx || '].texto'), '') END,
        coalesce(new.evidencia, ''));
END;
CREATE TRIGGER IF NOT EXISTS trivias_fts_au AFTER UPDATE ON trivias BEGIN
    DELETE FROM trivias_fts WHERE rowid = (SELECT n FROM trivias_fts_ids WHERE trivia_id = old.id);
    INSERT INTO trivias_fts_ids (trivia_id)
        SELECT new.id WHERE NOT EXISTS (SELECT 1 FROM trivias_fts_ids WHERE trivia_id = new.id);
    INSERT INTO trivias_fts (rowid, pregunta, correcta, evidencia) VALUES (
        (SELECT n FROM trivias_fts_ids WHERE trivia_id = new.id),
        coalesce(new.pregunta, ''),
        CASE WHEN new.correcta_idx IS NULL OR NOT json_valid(new.opciones) THEN ''
             ELSE coalesce(json_extract(new.opciones, '$[' || new.correcta_idx || '].texto'), '') END,
        coalesce(new.evidencia, ''));
END;
CREATE TRIGGER IF NOT EXISTS trivias_fts_ad AFTER DELETE ON trivias BEGIN
    DELETE FROM trivias_fts WHERE rowid = (SELECT n FROM trivias_fts_ids WHERE trivia_id = old.id);
    DELETE FROM trivias_fts_ids WHERE trivia_id = old.id;
END;
"""

ESTADOS_QUE_CUENTAN = ("pendiente", "aprobada", "a_revision")

# Palabras demasiado comunes para buscar parecidas (se comparan sin tildes).
PALABRAS_VACIAS = frozenset("""
a al ante bajo cada como con cual cuales cuando cuantos cuantas de del desde donde
durante el ella ellos en entre era es esta este fue fueron ha han hasta la las le
lo los mas mismo mismos muy no o otra otro para pero por que quien quienes se segun
ser si sin sobre su sus tambien tiene tuvo un una uno unos y ya ano anos
""".split())


def ahora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


FALTA_BASE = (
    "Falta datos/trivias.db y hay un export en datos/trivias.jsonl: "
    "corré primero `python -m almacen.importar`."
)


def conectar(ruta=None, crear=False):
    """Abre la base (la crea si no existe) con el esquema al día.

    Si falta la base del proyecto pero hay export, corta: una base vacía
    terminaría reemplazando el export y los reportes. Con `crear` se crea igual.
    """
    ruta = Path(ruta or RUTA_DB)
    if not crear and ruta == RUTA_DB and not ruta.exists() \
            and RUTA_JSONL.exists() and RUTA_JSONL.stat().st_size:
        raise SystemExit(FALTA_BASE)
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
    if "revision_calidad" not in columnas:
        conn.execute("ALTER TABLE trivias ADD COLUMN revision_calidad TEXT")
    _migrar_estado_temas(conn)
    _migrar_mismo_proveedor(conn)
    conn.executescript(ESQUEMA_BUSQUEDA)
    _sincronizar_busqueda(conn)
    return conn


def _migrar_estado_temas(conn):
    """Bases anteriores a T0b: agrega estado (activo/agotado) a los temas. Idempotente."""
    columnas = {fila["name"] for fila in conn.execute("PRAGMA table_info(temas)")}
    with conn:
        if "estado" not in columnas:
            conn.execute(
                "ALTER TABLE temas ADD COLUMN estado TEXT NOT NULL DEFAULT 'activo' "
                "CHECK (estado IN ('activo', 'agotado'))"
            )
        if "motivo_agotado" not in columnas:
            conn.execute("ALTER TABLE temas ADD COLUMN motivo_agotado TEXT")


def _migrar_mismo_proveedor(conn):
    """Bases anteriores a T2: agrega mismo_proveedor y lo calcula si faltaba. Idempotente."""
    columnas = {fila["name"] for fila in conn.execute("PRAGMA table_info(trivias)")}
    with conn:
        if "mismo_proveedor" not in columnas:
            conn.execute("ALTER TABLE trivias ADD COLUMN mismo_proveedor INTEGER")
        conn.execute(
            """UPDATE trivias
               SET mismo_proveedor = CASE WHEN proveedor_gen = proveedor_rev THEN 1 ELSE 0 END
               WHERE mismo_proveedor IS NULL
                 AND proveedor_gen IS NOT NULL
                 AND proveedor_rev IS NOT NULL"""
        )


def _sincronizar_busqueda(conn):
    """Si el índice FTS no cubre todas las trivias (base vieja), lo rearma entero."""
    trivias = conn.execute("SELECT count(*) FROM trivias").fetchone()[0]
    indexadas = conn.execute("SELECT count(*) FROM trivias_fts_ids").fetchone()[0]
    if trivias == indexadas:
        return
    with conn:
        conn.execute("DELETE FROM trivias_fts")
        conn.execute("DELETE FROM trivias_fts_ids")
        conn.execute("INSERT INTO trivias_fts_ids (trivia_id) SELECT id FROM trivias ORDER BY rowid")
        conn.execute("""
            INSERT INTO trivias_fts (rowid, pregunta, correcta, evidencia)
            SELECT m.n, coalesce(t.pregunta, ''),
                   CASE WHEN t.correcta_idx IS NULL OR NOT json_valid(t.opciones) THEN ''
                        ELSE coalesce(json_extract(t.opciones, '$[' || t.correcta_idx || '].texto'), '') END,
                   coalesce(t.evidencia, '')
            FROM trivias t JOIN trivias_fts_ids m ON m.trivia_id = t.id""")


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
    if fila.get("mismo_proveedor") is None:
        pg, pr = fila.get("proveedor_gen"), fila.get("proveedor_rev")
        if pg is not None and pr is not None:
            fila["mismo_proveedor"] = int(pg == pr)
    else:
        fila["mismo_proveedor"] = int(bool(fila["mismo_proveedor"]))
    fila["creado_en"] = fila["creado_en"] or ahora()
    return fila


def _a_dict(fila):
    registro = dict(fila)
    for col in COLUMNAS_JSON:
        if registro.get(col) is not None:
            registro[col] = json.loads(registro[col])
    if registro.get("mismo_proveedor") is not None:
        registro["mismo_proveedor"] = bool(registro["mismo_proveedor"])
    return registro


def guardar_trivia(conn, registro):
    """Inserta o reemplaza una trivia (clave: id). Devuelve el id."""
    with conn:
        return _insertar_trivia(conn, registro)


def _insertar_trivia(conn, registro):
    """Como guardar_trivia, pero sin cerrar la transacción."""
    if registro.get("estado") not in ESTADOS:
        raise ValueError(f"estado inválido: {registro.get('estado')!r}")
    fila = _a_fila(registro)
    columnas = ", ".join(COLUMNAS)
    marcas = ", ".join(f":{c}" for c in COLUMNAS)
    actualizar = ", ".join(f"{c} = excluded.{c}" for c in COLUMNAS if c != "id")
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


def listar_trivias(conn, origen=None, estados=None, lote_ids=None, tema_id=None):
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
    if lote_ids is not None:
        lote_ids = list(lote_ids)
        if not lote_ids:
            return []
        condiciones.append(f"lote_id IN ({', '.join('?' * len(lote_ids))})")
        params.extend(lote_ids)
    if tema_id is not None:
        condiciones.append("tema_id = ?")
        params.append(tema_id)
    if condiciones:
        sql += " WHERE " + " AND ".join(condiciones)
    sql += " ORDER BY creado_en DESC, rowid DESC"
    return [_a_dict(f) for f in conn.execute(sql, params)]


def _consulta_fts(texto, max_palabras=30):
    """Arma una consulta FTS5 'a OR b OR ...' con las palabras útiles del texto."""
    normal = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    palabras = []
    for palabra in re.findall(r"[a-z0-9]+", normal):
        if len(palabra) < 3 or palabra in PALABRAS_VACIAS or palabra in palabras:
            continue
        palabras.append(palabra)
    return " OR ".join(f'"{p}"' for p in palabras[:max_palabras])


def buscar_parecidas(conn, texto, limite=10, excluir=(), estados=ESTADOS_QUE_CUENTAN, columna=None):
    """Trivias más parecidas a `texto` según BM25 (FTS5), sin cargar toda la base.

    `columna` limita la búsqueda a pregunta, correcta o evidencia. Solo trae
    trivias en `estados` (las rechazadas no bloquean) y saltea los ids de `excluir`.
    """
    consulta = _consulta_fts(texto)
    if not consulta:
        return []
    if columna:
        consulta = f"{columna} : ({consulta})"
    estados = list(estados)
    excluir = list(excluir)
    sql = f"""
        SELECT t.*, bm25(trivias_fts) AS puntaje
        FROM trivias_fts
        JOIN trivias_fts_ids m ON m.n = trivias_fts.rowid
        JOIN trivias t ON t.id = m.trivia_id
        WHERE trivias_fts MATCH ?
          AND t.estado IN ({', '.join('?' * len(estados))})
          {f"AND t.id NOT IN ({', '.join('?' * len(excluir))})" if excluir else ''}
        ORDER BY puntaje
        LIMIT ?"""
    filas = conn.execute(sql, [consulta, *estados, *excluir, limite])
    return [_a_dict(f) for f in filas]


def familia_versiones(conn, trivia_id):
    """Ids de la misma cadena de versiones (ancestros y descendientes), por SQL."""
    familia = {trivia_id}
    frontera = {trivia_id}
    while frontera:
        marcas = ", ".join("?" * len(frontera))
        filas = conn.execute(
            f"SELECT id, version_de FROM trivias WHERE id IN ({marcas}) OR version_de IN ({marcas})",
            [*frontera, *frontera],
        ).fetchall()
        nuevos = {f["id"] for f in filas} | {f["version_de"] for f in filas if f["version_de"]}
        frontera = nuevos - familia
        familia |= nuevos
    return familia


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
                   estado = ?, motivo_rechazo = ?, dificultad_revisor = ?,
                   mismo_proveedor = CASE
                       WHEN proveedor_gen IS NULL THEN NULL
                       WHEN proveedor_gen = ? THEN 1
                       ELSE 0
                   END
               WHERE id = ?""",
            (proveedor, modelo, json.dumps(veredicto, ensure_ascii=False),
             estado, motivo, veredicto.get("dificultad_sugerida"), proveedor, trivia_id),
        )


def rechazar_por_calidad(conn, trivia_id, categoria, motivo, proveedor, modelo):
    """Saca una trivia mal hecha sin pisar el veredicto del revisor ni las etiquetas.

    Devuelve False si ya estaba rechazada por calidad.
    """
    trivia = obtener_trivia(conn, trivia_id)
    if trivia is None:
        raise ValueError(f"no existe la trivia {trivia_id}")
    if trivia.get("revision_calidad"):
        return False
    datos = {"categoria": categoria, "motivo": motivo, "proveedor": proveedor, "modelo": modelo,
             "estado_anterior": trivia["estado"], "revisado_en": ahora()}
    with conn:
        conn.execute("UPDATE trivias SET estado = 'rechazada', revision_calidad = ? WHERE id = ?",
                     (json.dumps(datos, ensure_ascii=False), trivia_id))
    return True


def quitar_rechazo_calidad(conn, trivia_id):
    """Devuelve la trivia al estado que tenía antes del control de calidad."""
    trivia = obtener_trivia(conn, trivia_id)
    datos = (trivia or {}).get("revision_calidad")
    if not datos:
        return False
    with conn:
        conn.execute("UPDATE trivias SET estado = ?, revision_calidad = NULL WHERE id = ?",
                     (datos["estado_anterior"], trivia_id))
    return True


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


# ----------------------------------------------------------- consistencia

MUESTRA_CONSISTENCIA = 40
DIAS_CONSISTENCIA = 2


def elegibles_consistencia(conn, dias=DIAS_CONSISTENCIA):
    """Ids etiquetados en la ronda principal hace al menos `dias` días."""
    corte = (datetime.now(timezone.utc) - timedelta(days=dias)).isoformat(timespec="seconds")
    filas = conn.execute(
        "SELECT trivia_id FROM etiquetas WHERE ronda = 'principal' AND revisado_en <= ? ORDER BY trivia_id",
        (corte,))
    return [f["trivia_id"] for f in filas]


def iniciar_consistencia(conn, n=MUESTRA_CONSISTENCIA, dias=DIAS_CONSISTENCIA, semilla=None):
    """Sortea y guarda la muestra a re-etiquetar. Se hace una sola vez."""
    if conn.execute("SELECT 1 FROM muestra_consistencia LIMIT 1").fetchone():
        raise ValueError("La ronda de consistencia ya está iniciada")
    ids = elegibles_consistencia(conn, dias)
    if len(ids) < n:
        raise ValueError(f"Hay {len(ids)} trivias etiquetadas hace {dias} días o más; hacen falta {n}")
    rng = random.Random(semilla) if semilla is not None else random.SystemRandom()
    fecha = ahora()
    with conn:
        conn.executemany(
            "INSERT INTO muestra_consistencia (trivia_id, orden, creado_en) VALUES (?, ?, ?)",
            [(trivia_id, i, fecha) for i, trivia_id in enumerate(rng.sample(ids, n))])


def pendientes_consistencia(conn):
    """Trivias de la muestra que todavía no se re-etiquetaron, en el orden sorteado."""
    filas = conn.execute("""
        SELECT t.* FROM muestra_consistencia m
        JOIN trivias t ON t.id = m.trivia_id
        LEFT JOIN etiquetas e ON e.trivia_id = m.trivia_id AND e.ronda = 'consistencia'
        WHERE e.id IS NULL
        ORDER BY m.orden""")
    return [_a_dict(f) for f in filas]


def estado_consistencia(conn):
    """Avance de la ronda, para mostrar en la UI."""
    total = conn.execute("SELECT count(*) FROM muestra_consistencia").fetchone()[0]
    return {
        "total": total,
        "hechas": total - len(pendientes_consistencia(conn)),
        "elegibles": len(elegibles_consistencia(conn)),
        "etiquetadas": conn.execute(
            "SELECT count(*) FROM etiquetas WHERE ronda = 'principal'").fetchone()[0],
        "necesarias": MUESTRA_CONSISTENCIA,
        "dias": DIAS_CONSISTENCIA,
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


def temas_disponibles(conn):
    """Temas activos con cuántas trivias válidas (no rechazadas) del agente tienen ya."""
    filas = conn.execute("""
        SELECT temas.*, count(t.id) AS n_trivias
        FROM temas
        LEFT JOIN trivias t ON t.tema_id = temas.id AND t.origen = 'agente' AND t.estado <> 'rechazada'
        WHERE temas.estado = 'activo'
        GROUP BY temas.id
        ORDER BY temas.id""")
    return [dict(f) for f in filas]


def marcar_tema_agotado(conn, tema_id, motivo):
    """Saca un tema de la rotación. Devuelve True si estaba activo."""
    with conn:
        cursor = conn.execute(
            "UPDATE temas SET estado = 'agotado', motivo_agotado = ? WHERE id = ? AND estado = 'activo'",
            (motivo, tema_id),
        )
    return cursor.rowcount > 0


MOTIVO_RESERVADO = "reservado: comparación con el baseline (H2)"


def reservar_temas_comparacion(conn, ruta_csv):
    """Importa los temas de la comparación H2 fuera de la rotación normal.

    Quedan `agotado` con un motivo propio: agente.lotes no los elige. No toca los
    temas que ya existían.
    """
    previos = {t["tema"] for t in listar_temas(conn)}
    with open(ruta_csv, encoding="utf-8-sig", newline="") as f:
        nuevos = [fila for fila in csv.DictReader(f) if fila["tema"] not in previos]
    with conn:
        conn.executemany(
            """INSERT INTO temas (tema, deporte, tipo, ambito, prioridad, estado, motivo_agotado)
               VALUES (?, ?, ?, ?, ?, 'agotado', ?)""",
            [(f["tema"], f["deporte"], f["tipo"], f["ambito"], int(f["prioridad"]), MOTIVO_RESERVADO)
             for f in nuevos])
    return len(nuevos)


TEMAS_COMPARACION = Path(__file__).resolve().parent.parent / "datos" / "temas_comparacion.csv"


def titulos_comparacion(ruta=TEMAS_COMPARACION):
    """Artículos del baseline sobre los que se mide H2."""
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        return {fila["tema"] for fila in csv.DictReader(f)}


def es_de_comparacion(trivia, titulos):
    """H2 compara un solo generador: no cuentan las que escribieron los modelos de respaldo."""
    return (trivia.get("origen") == "agente" and trivia.get("proveedor_gen") == "gemini"
            and trivia.get("titulo") in titulos)


def temas_sin_comparar(conn):
    """Temas reservados cuyo artículo todavía no tiene una trivia válida del agente."""
    filas = conn.execute("""
        SELECT * FROM temas
        WHERE motivo_agotado = ? AND NOT EXISTS (
            SELECT 1 FROM trivias t
            WHERE t.origen = 'agente' AND t.estado <> 'rechazada'
              AND (t.tema_id = temas.id OR t.titulo = temas.tema))
        ORDER BY id""", (MOTIVO_RESERVADO,))
    return [dict(f) for f in filas]


def registrar_temas_lote(conn, lote_id, tema_ids):
    with conn:
        conn.executemany(
            "INSERT OR IGNORE INTO lote_temas (lote_id, tema_id) VALUES (?, ?)",
            [(lote_id, tema_id) for tema_id in tema_ids],
        )


MOTIVO_EVIDENCIA = "la evidencia no aparece textual"
MOTIVO_AGOTADO_LOTE = "lotes seguidos sin trivias nuevas"
LOTES_PARA_AGOTAR = 2


def _resultado_tema_en_lote(conn, lote_id, tema_id):
    """'ok', 'fallo' o 'neutro' (no cuenta) para un tema en un lote.

    Neutro si el lote no guardó nada (falla del proveedor) o si el tema tuvo
    algún rechazo solo por evidencia no textual (error del modelo, no falta de
    hechos). Fallo si no dio ninguna trivia válida en un lote que sí guardó.
    """
    if not conn.execute("SELECT 1 FROM trivias WHERE lote_id = ? LIMIT 1", (lote_id,)).fetchone():
        return "neutro"
    filas = conn.execute(
        "SELECT estado, motivo_rechazo FROM trivias WHERE lote_id = ? AND tema_id = ?",
        (lote_id, tema_id)).fetchall()
    if any(f["estado"] != "rechazada" for f in filas):
        return "ok"
    for f in filas:
        motivo = f["motivo_rechazo"] or ""
        if MOTIVO_EVIDENCIA in motivo and "duplicada" not in motivo and "mismo hecho" not in motivo:
            return "neutro"
    return "fallo"


def _debe_agotarse(conn, tema_id, hasta_lote=None):
    """True si las últimas LOTES_PARA_AGOTAR participaciones que cuentan fueron fallos.

    Los lotes neutros se saltean; un lote 'ok' corta la racha.
    """
    consulta = "SELECT lote_id FROM lote_temas WHERE tema_id = ?"
    params = [tema_id]
    if hasta_lote is not None:
        consulta += " AND lote_id <= ?"
        params.append(hasta_lote)
    lotes = [f["lote_id"] for f in conn.execute(consulta + " ORDER BY lote_id DESC", params)]
    racha = 0
    for lote in lotes:
        resultado = _resultado_tema_en_lote(conn, lote, tema_id)
        if resultado == "ok":
            return False
        if resultado == "fallo":
            racha += 1
            if racha >= LOTES_PARA_AGOTAR:
                return True
    return False


def cerrar_lote(conn, lote_id):
    """Marca agotados los temas del lote que llevan LOTES_PARA_AGOTAR fallos seguidos.

    Un lote vacío no cuenta (suele ser falla del proveedor), ni un tema cuyo
    rechazo fue solo por evidencia no textual. Devuelve los temas marcados.
    """
    filas = conn.execute("""
        SELECT temas.id, temas.tema
        FROM lote_temas lt JOIN temas ON temas.id = lt.tema_id
        WHERE lt.lote_id = ? AND temas.estado = 'activo'
        ORDER BY temas.id""", (lote_id,)).fetchall()
    marcados = []
    for fila in filas:
        if _resultado_tema_en_lote(conn, lote_id, fila["id"]) != "fallo":
            continue
        if not _debe_agotarse(conn, fila["id"], hasta_lote=lote_id):
            continue
        motivo = f"{LOTES_PARA_AGOTAR} {MOTIVO_AGOTADO_LOTE} (último: {lote_id})"
        if marcar_tema_agotado(conn, fila["id"], motivo):
            marcados.append(fila["tema"])
    return marcados


def reevaluar_agotados(conn):
    """Vuelve a mirar los temas agotados por lotes con la regla actual.

    Reactiva los que ya no cumplen la regla; no toca los que marcó el agente
    (informar_tema_agotado). Devuelve (reactivados, siguen_agotados).
    """
    filas = conn.execute("""
        SELECT id, tema FROM temas
        WHERE estado = 'agotado' AND coalesce(motivo_agotado, '') NOT LIKE 'agente:%'
          AND coalesce(motivo_agotado, '') NOT LIKE 'reservado:%'
        ORDER BY id""").fetchall()
    reactivados, siguen = [], []
    for fila in filas:
        if _debe_agotarse(conn, fila["id"]):
            siguen.append(fila["tema"])
            continue
        with conn:
            conn.execute(
                "UPDATE temas SET estado = 'activo', motivo_agotado = NULL WHERE id = ?", (fila["id"],))
        reactivados.append(fila["tema"])
    return reactivados, siguen


def hechos_de_tema(conn, tema_id, limite=20):
    """Lo ya preguntado de un tema (pregunta y respuesta correcta), lo más nuevo primero."""
    filas = conn.execute("""
        SELECT pregunta,
               CASE WHEN correcta_idx IS NULL OR NOT json_valid(opciones) THEN NULL
                    ELSE json_extract(opciones, '$[' || correcta_idx || '].texto') END AS correcta
        FROM trivias
        WHERE tema_id = ? AND estado IN ('pendiente', 'aprobada', 'a_revision') AND pregunta IS NOT NULL
        ORDER BY creado_en DESC, rowid DESC
        LIMIT ?""", (tema_id, limite))
    return [dict(f) for f in filas]


def rechazadas_recientes(conn, limite=8):
    """Trivias del agente rechazadas hace poco, con su motivo (para calibrar al agente)."""
    filas = conn.execute("""
        SELECT pregunta, motivo
        FROM (
            SELECT pregunta, creado_en, rowid AS orden,
                   coalesce(motivo_rechazo,
                            CASE WHEN json_valid(veredicto_revisor)
                                 THEN json_extract(veredicto_revisor, '$.motivo') END) AS motivo
            FROM trivias
            WHERE origen = 'agente' AND estado = 'rechazada' AND pregunta IS NOT NULL)
        WHERE motivo IS NOT NULL
        ORDER BY creado_en DESC, orden DESC
        LIMIT ?""", (limite,))
    return [dict(f) for f in filas]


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
            # Mismo orden de claves en bases nuevas y migradas (la columna cambia de lugar).
            r["mismo_proveedor"] = r.pop("mismo_proveedor", None)
            calidad = r.pop("revision_calidad", None)
            if calidad:  # solo en las sacadas: el resto de las líneas no cambia
                r["revision_calidad"] = calidad
            r["etiqueta_humana"] = principal.get(r["id"])
            r["etiqueta_consistencia"] = consistencia.get(r["id"])
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return len(registros)


def importar_jsonl(conn, ruta=None):
    """Carga en una base sin trivias las trivias y etiquetas de un export.

    Todo o nada. Los temas tienen que estar importados antes. Devuelve
    (trivias, etiquetas).
    """
    if conn.execute("SELECT 1 FROM trivias LIMIT 1").fetchone():
        raise ValueError("La base ya tiene trivias: no se importa encima")
    with open(Path(ruta or RUTA_JSONL), encoding="utf-8") as f:
        registros = [json.loads(linea) for linea in f if linea.strip()]
    filas_etiquetas = [
        {**r[campo], "trivia_id": r["id"], "ronda": ronda,
         "publicable": int(r[campo]["publicable"])}
        for r in registros
        for campo, ronda in (("etiqueta_humana", "principal"),
                             ("etiqueta_consistencia", "consistencia"))
        if r.get(campo)
    ]
    with conn:
        for r in registros:
            _insertar_trivia(conn, {**r, "version_de": None})
        # Aparte: la versión original puede venir después en el archivo.
        conn.executemany(
            "UPDATE trivias SET version_de = ? WHERE id = ?",
            [(r["version_de"], r["id"]) for r in registros if r.get("version_de")])
        conn.executemany(
            """INSERT INTO etiquetas
                   (trivia_id, ronda, publicable, motivo, comentario, revisado_por, revisado_en)
               VALUES (:trivia_id, :ronda, :publicable, :motivo, :comentario,
                       :revisado_por, :revisado_en)""",
            filas_etiquetas)
    return len(registros), len(filas_etiquetas)
