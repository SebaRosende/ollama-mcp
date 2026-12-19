"""Corre un lote del agente: elige temas balanceados y puede generar varias trivias por artículo.

    python -m agente.generar --n 5 [--semilla 1]

Importa datos/temas.csv a la base, elige `n` temas de deportes distintos
(ponderando por prioridad y evitando temas ya usados) y le pide al agente una
trivia por tema. Al final regenera el export datos/trivias.jsonl.
"""

import argparse
import asyncio
import random
import sys
import time
from datetime import datetime, timezone

from agente import config
from almacen import db

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PESO_PRIORIDAD = {1: 3, 2: 2, 3: 1}


async def ejecutar_con_progreso(agente, pedido, recursion_limit, inicio, thread_id=None):
    """Ejecuta el agente y muestra solo nombres/tipos de eventos, no contenido."""
    estado_final = None
    mensajes_vistos = 0
    async for estado in agente.astream(
        {"messages": [{"role": "user", "content": pedido}]},
        config={
            "recursion_limit": recursion_limit,
            "max_concurrency": config.MAX_CONCURRENCIA,
            "configurable": {"thread_id": thread_id} if thread_id else {},
        },
        stream_mode="values",
    ):
        estado_final = estado
        mensajes = estado.get("messages", [])
        for mensaje in mensajes[mensajes_vistos:]:
            tipo = getattr(mensaje, "type", type(mensaje).__name__)
            nombre = getattr(mensaje, "name", None)
            llamadas = getattr(mensaje, "tool_calls", None) or []
            if llamadas:
                nombres = ", ".join(llamada.get("name", "?") for llamada in llamadas)
                print(f"  [{time.monotonic() - inicio:6.1f}s] llamada: {nombres}", flush=True)
            elif tipo == "tool":
                print(f"  [{time.monotonic() - inicio:6.1f}s] respuesta de tool: {nombre or '?'}", flush=True)
        mensajes_vistos = len(mensajes)
        if config.PAUSA_ENTRE_CONSULTAS > 0:
            await asyncio.sleep(config.PAUSA_ENTRE_CONSULTAS)
    return estado_final or {"messages": []}


def elegir_temas(temas, usados, n, semilla):
    """Elige n temas sin repetir deporte mientras se pueda.

    Ponderado por prioridad (1 pesa más) y salteando temas ya usados.
    Determinista dada la semilla.
    """
    rng = random.Random(semilla)
    disponibles = [t for t in temas if t["id"] not in usados]
    elegidos, deportes = [], set()
    while disponibles and len(elegidos) < n:
        candidatos = [t for t in disponibles if t["deporte"] not in deportes] or disponibles
        pesos = [PESO_PRIORIDAD.get(t["prioridad"], 1) for t in candidatos]
        tema = rng.choices(candidatos, weights=pesos, k=1)[0]
        elegidos.append(tema)
        deportes.add(tema["deporte"])
        disponibles.remove(tema)
    return elegidos


async def correr(n, semilla, ruta_db=None, lote_id=None):
    from agente.agente import crear_agente

    conn = db.conectar(ruta_db)
    db.importar_temas(conn, config.ROOT / "datos" / "temas.csv")
    usados = {t["tema_id"] for t in db.listar_trivias(conn, origen="agente") if t["tema_id"]}
    temas = elegir_temas(db.listar_temas(conn), usados, n, semilla)
    conn.close()
    if not temas:
        raise SystemExit("No quedan temas sin usar en datos/temas.csv")

    lote_id = lote_id or datetime.now(timezone.utc).strftime("lote-%Y%m%d-%H%M%S")
    modelo_mostrado = {
        "gemini": config.MODELO_GEN,
        "groq": config.MODELO_RESPALDO,
        "openrouter": config.MODELO_OPENROUTER,
    }.get(config.PROVEEDOR_GEN, config.MODELO_GEN)
    print(f"{lote_id} · proveedor {config.PROVEEDOR_GEN} · modelo {modelo_mostrado} · {len(temas)} temas:")
    for t in temas:
        print(f"  [{t['id']}] {t['tema']} ({t['deporte']})")

    from agente.checkpoint import abrir_checkpointer

    pedido = "Generá tantas trivias como hechos distintos y verificables tenga cada artículo. Empezá al menos con una trivia por tema:\n" + "\n".join(
        f"- tema_id={t['id']}: {t['tema']} (deporte: {t['deporte']}, tipo: {t.get('tipo', '?')})" for t in temas
    ) + (
        "\nEn los temas de tipo disciplina priorizá preguntas de reglamento y técnica "
        "(medidas, puntuación, faltas y sanciones), sin dejar de lado la historia."
    )
    inicio = time.monotonic()
    async with abrir_checkpointer() as checkpointer:
        proveedores = []
        for proveedor in (config.PROVEEDOR_GEN, config.PROVEEDOR_RESPALDO, "openrouter"):
            if proveedor not in proveedores:
                proveedores.append(proveedor)
        resultado = None
        ultimo_error = None
        for proveedor in proveedores:
            try:
                print(f"Intentando proveedor {proveedor}...", flush=True)
                agente, _cliente = await crear_agente(
                    ruta_db, lote_id, proveedor=proveedor, checkpointer=checkpointer
                )
                resultado = await ejecutar_con_progreso(
                    agente, pedido, 40 + 25 * len(temas), inicio, thread_id=lote_id
                )
                break
            except Exception as error:
                ultimo_error = error
                conn = db.conectar(ruta_db)
                registros_lote = [t for t in db.listar_trivias(conn) if t["lote_id"] == lote_id]
                conn.close()
                if registros_lote:
                    raise
                print(
                    f"Proveedor {proveedor} falló ({type(error).__name__}); "
                    "pasando al siguiente.",
                    flush=True,
                )
        if resultado is None:
            raise RuntimeError("Fallaron todos los proveedores de generación") from ultimo_error
    segundos = time.monotonic() - inicio

    conn = db.conectar(ruta_db)
    lote = [t for t in db.listar_trivias(conn) if t["lote_id"] == lote_id]
    db.exportar_jsonl(conn)
    conn.close()

    print(f"\nRespuesta del agente:\n{resultado['messages'][-1].content}\n")
    print(f"Trivias guardadas en el lote: {len(lote)} ({segundos:.0f} s)")
    for t in lote:
        motivo = f" · {t['motivo_rechazo']}" if t["motivo_rechazo"] else ""
        print(f"  {t['estado']:<10} {t['titulo']}: {t['pregunta']}{motivo}")
    validas = sum(t["estado"] == "pendiente" for t in lote)
    print(f"\nVálidas (pasan el código): {validas}/{len(temas)}")
    return lote


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--n", type=int, default=5)
    parser.add_argument("--semilla", type=int, default=None)
    args = parser.parse_args()
    semilla = args.semilla if args.semilla is not None else random.SystemRandom().randrange(10**6)
    print(f"semilla de temas: {semilla}")
    asyncio.run(correr(args.n, semilla))


if __name__ == "__main__":
    main()
