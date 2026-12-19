"""Tests del orquestador de lotes con funciones falsas (sin LLM ni MCP)."""

import asyncio
import itertools

from agente import lotes
from almacen import db


class Falso:
    """Simula generar/pausar/aprobar guardando trivias en una base temporal."""

    def __init__(self, ruta_db, por_lote=3, fallar_generacion=0, fallar_aprobar=0):
        self.ruta_db = ruta_db
        self.por_lote = por_lote
        self.fallar_generacion = fallar_generacion
        self.fallar_aprobar = fallar_aprobar
        self.pausas = {}
        self.contador = itertools.count()
        self.esperas = []

    async def generar(self, tam, semilla, ruta_db, lote_id):
        if self.fallar_generacion:
            self.fallar_generacion -= 1
            raise RuntimeError("429 RESOURCE_EXHAUSTED")
        self.pausas[lote_id] = self.por_lote

    async def contar_pausas(self, lote_id, ruta_db):
        return self.pausas.get(lote_id, 0)

    async def aprobar(self, lote_id, ruta_db):
        if self.fallar_aprobar:
            self.fallar_aprobar -= 1
            raise RuntimeError("429 rate limit")
        conn = db.conectar(ruta_db)
        n = next(self.contador)
        db.guardar_trivia(conn, {
            "id": f"t-{n}", "origen": "agente", "lote_id": lote_id, "estado": "pendiente",
            "titulo": "Tema", "pregunta": f"¿Pregunta {n}?",
        })
        conn.close()
        self.pausas[lote_id] -= 1

    async def dormir(self, segundos):
        self.esperas.append(segundos)


def correr(falso, cantidad, tmp_path, **kwargs):
    ids = (f"lote-{i:04d}" for i in itertools.count())
    return asyncio.run(lotes.orquestar(
        cantidad, tam=2, ruta_db=falso.ruta_db, log=lambda *_: None,
        generar_fn=falso.generar, pausas_fn=falso.contar_pausas, aprobar_fn=falso.aprobar,
        dormir=falso.dormir, archivo_parar=tmp_path / "PARAR",
        lote_id_fn=lambda: next(ids), **kwargs,
    ))


def test_para_al_llegar_a_la_meta(tmp_path):
    falso = Falso(tmp_path / "t.db", por_lote=3)
    filas = correr(falso, 7, tmp_path)
    assert len(filas) == 9  # 3 lotes de 3: la meta se chequea entre lotes
    assert all(t["estado"] == "pendiente" for t in filas)


def test_sigue_tras_429_en_la_generacion(tmp_path):
    falso = Falso(tmp_path / "t.db", por_lote=2, fallar_generacion=2)
    filas = correr(falso, 2, tmp_path)
    assert len(filas) == 2
    assert sum(falso.esperas) >= lotes.ESPERA_BASE * 3  # 60 + 120 de retroceso


def test_sigue_tras_429_al_reanudar(tmp_path):
    falso = Falso(tmp_path / "t.db", por_lote=2, fallar_aprobar=1)
    filas = correr(falso, 2, tmp_path)
    assert len(filas) == 2


def test_para_si_existe_archivo_parar(tmp_path):
    (tmp_path / "PARAR").write_text("")
    falso = Falso(tmp_path / "t.db")
    assert correr(falso, 5, tmp_path) == []


def test_para_tras_dos_horas_sin_progreso(tmp_path):
    falso = Falso(tmp_path / "t.db", por_lote=0)
    tiempo = itertools.count(step=1800)
    filas = correr(falso, 5, tmp_path, reloj=lambda: next(tiempo))
    assert filas == []


def test_solo_cuenta_lotes_de_esta_corrida(tmp_path):
    conn = db.conectar(tmp_path / "t.db")
    db.guardar_trivia(conn, {"id": "vieja", "origen": "agente", "lote_id": "lote-viejo", "estado": "pendiente"})
    conn.close()
    falso = Falso(tmp_path / "t.db", por_lote=1)
    filas = correr(falso, 1, tmp_path)
    assert [t["id"] for t in filas] == ["t-0"]


def test_detecta_errores_de_limite():
    assert lotes.es_limite(RuntimeError("429 Too Many Requests"))
    assert not lotes.es_limite(ValueError("otra cosa"))


def test_para_limpio_si_no_quedan_temas(tmp_path):
    falso = Falso(tmp_path / "t.db", por_lote=2)
    original = falso.generar
    llamadas = []

    async def generar(tam, semilla, ruta_db, lote_id):
        llamadas.append(lote_id)
        if len(llamadas) > 1:
            raise SystemExit("No quedan temas sin usar en datos/temas.csv")
        await original(tam, semilla, ruta_db, lote_id)

    falso.generar = generar
    filas = correr(falso, 10, tmp_path)
    assert len(filas) == 2
    assert len(llamadas) == 2
    assert falso.esperas == []  # no reintenta: corta enseguida


def test_cierra_solo_lotes_completos(tmp_path):
    falso = Falso(tmp_path / "t.db", por_lote=1, fallar_generacion=1)
    cerrados = []

    def cerrar(lote_id, ruta_db):
        cerrados.append(lote_id)
        return ["Tema agotado"]

    correr(falso, 1, tmp_path, cerrar_fn=cerrar)
    # El primer lote falló al generar: no se cierra (no agota temas por un 429).
    assert cerrados == ["lote-0001"]
