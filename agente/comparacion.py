"""Genera una trivia por artículo del baseline, para responder H2 (SPEC 5).

    python -m agente.comparacion --n 3 [--semilla 1]

Toma al azar `n` artículos de datos/temas_comparacion.csv (los del baseline dentro del
alcance) que todavía no tienen una trivia válida del agente, y corre UN lote con el
flujo normal: agente, MCP, validadores y guardado como `pendiente`. No revisa ni publica.
"""

import argparse
import asyncio
import random
from datetime import datetime

from agente import config, lotes
from almacen import db

TEMAS = config.ROOT / "datos" / "temas_comparacion.csv"


def elegir(conn, n, semilla, ruta_csv=TEMAS):
    db.reservar_temas_comparacion(conn, ruta_csv)
    disponibles = db.temas_sin_comparar(conn)
    return random.Random(semilla).sample(disponibles, min(n, len(disponibles)))


async def correr(n, semilla, log=print, ruta_db=None):
    from agente import generar

    conn = db.conectar(ruta_db)
    temas = elegir(conn, n, semilla)
    conn.close()
    if not temas:
        raise SystemExit("No quedan artículos del baseline sin comparar.")

    async def generar_fn(_tam, _semilla, ruta, lote_id):
        await generar.correr(len(temas), semilla, ruta_db=ruta, lote_id=lote_id,
                             temas=temas, una_por_tema=True,
                             con_respaldo=False)  # H2 compara un solo generador

    # cantidad=1: para tras el primer lote que guarde algo. cerrar_fn vacía: estos temas
    # no participan de la regla de agotado.
    return await lotes.orquestar(1, len(temas), horas=0.25, log=log, ruta_db=ruta_db,
                                 generar_fn=generar_fn, cerrar_fn=lambda *_: [])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--n", type=int, default=3)
    parser.add_argument("--semilla", type=int, default=1)
    args = parser.parse_args()
    if not lotes.tomar_lock():
        raise SystemExit("Ya hay otra corrida activa (datos/GENERANDO.lock).")
    config.REVISION_MODO = "externa"  # las revisa Claude Code (AGENTS.md), no OpenRouter
    lotes.silenciar_ruido()
    log = lotes.Registro(lotes.CARPETA_LOGS / f"comparacion-{datetime.now():%Y%m%d-%H%M%S}.log")
    try:
        filas = asyncio.run(correr(args.n, args.semilla, log))
        log(f"Terminado: {len(filas)} guardadas ({lotes.resumen(filas)}).")
    finally:
        conn = db.conectar()
        db.exportar_jsonl(conn)
        conn.close()
        log.cerrar()
        lotes.ARCHIVO_LOCK.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
