"""Corre un lote del agente: elige temas balanceados y puede generar varias trivias por artículo.

    python -m agente.generar --n 5 [--semilla 1]

Importa datos/temas.csv a la base, elige `n` temas activos de deportes
distintos (ponderando por prioridad; los temas con menos trivias pesan más) y
le pide al agente trivias de cada uno. Si un tema ya tiene trivias, el pedido
lista lo ya preguntado para que busque hechos distintos, y suma ejemplos de
rechazos recientes con su motivo. Un tema sale de la rotación cuando se agota
(ver db.cerrar_lote y la tool informar_tema_agotado). Al final regenera el
export datos/trivias.jsonl.
"""

import argparse
import asyncio
import random
import sys
import time
from datetime import datetime, timezone

from agente import config
from agente.rubrica import RUBRICA_TRIVIAS
from almacen import db

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PESO_PRIORIDAD = {1: 3, 2: 2, 3: 1}
MAX_HECHOS_POR_TEMA = 15     # cuántas preguntas ya hechas se listan por tema
MAX_RECHAZADAS = 8           # ejemplos de rechazos recientes en el pedido
MAX_CARACTERES_LINEA = 160   # recorte de cada pregunta o motivo listado


async def ejecutar_con_progreso(agente, pedido, recursion_limit, inicio, thread_id=None):
    """Ejecuta el agente y muestra solo nombres/tipos de eventos, no contenido."""
    estado_final = None
    mensajes_vistos = 0
    entrada = {"messages": [{"role": "user", "content": pedido}]}
    if config.REVISION_MODO == "rubrica":
        entrada["rubric"] = RUBRICA_TRIVIAS
    async for estado in agente.astream(
        entrada,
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

    Ponderado por prioridad (1 pesa más) y por uso: un tema con k trivias pesa
    1/(1+k), así los nuevos salen primero. Saltea los ids de `usados` y los
    temas agotados. Determinista dada la semilla.
    """
    rng = random.Random(semilla)
    disponibles = [
        t for t in temas
        if t["id"] not in usados and t.get("estado", "activo") == "activo"
    ]
    elegidos, deportes = [], set()
    while disponibles and len(elegidos) < n:
        candidatos = [t for t in disponibles if t["deporte"] not in deportes] or disponibles
        pesos = [
            PESO_PRIORIDAD.get(t["prioridad"], 1) / (1 + t.get("n_trivias", 0))
            for t in candidatos
        ]
        tema = rng.choices(candidatos, weights=pesos, k=1)[0]
        elegidos.append(tema)
        deportes.add(tema["deporte"])
        disponibles.remove(tema)
    return elegidos


def _recortar(texto):
    texto = " ".join(str(texto or "").split())
    return texto if len(texto) <= MAX_CARACTERES_LINEA else texto[: MAX_CARACTERES_LINEA - 1] + "…"


def armar_pedido(conn, temas, una_por_tema=False):
    """Pedido al agente: temas asignados, lo ya preguntado de cada uno y rechazos recientes."""
    lineas = [
        "Generá exactamente UNA trivia por tema. El tema es el título exacto del artículo: "
        "obtenelo con obtener_articulo y no uses otro artículo. La pregunta tiene que ser "
        "deportiva. Si una trivia queda rechazada, probá una sola vez más con otro hecho. "
        "No llames a revisar_trivia: la revisión se hace después, por fuera:"
        if una_por_tema else
        "Generá tantas trivias como hechos distintos y verificables tenga cada artículo. "
        "Empezá al menos con una trivia por tema:"
    ]
    for t in temas:
        lineas.append(f"- tema_id={t['id']}: {t['tema']} (deporte: {t['deporte']}, tipo: {t.get('tipo', '?')})")
        hechos = db.hechos_de_tema(conn, t["id"], MAX_HECHOS_POR_TEMA)
        if hechos:
            lineas.append(
                "  Ya preguntado de este tema (no repitas estos hechos aunque cambies la redacción; "
                "buscá otros datos del artículo):"
            )
            lineas += [
                f"    · {_recortar(h['pregunta'])} → {_recortar(h['correcta'])}" for h in hechos
            ]
    lineas.append(
        "En los temas de tipo disciplina priorizá preguntas de reglamento y técnica "
        "(medidas, puntuación, faltas y sanciones), sin dejar de lado la historia."
    )
    if not una_por_tema:
        lineas.append(
            "Si un tema ya tiene preguntas listadas y su artículo no tiene otro hecho distinto y "
            "verificable, llamá a informar_tema_agotado con su tema_id y pasá al siguiente."
        )
    rechazadas = db.rechazadas_recientes(conn, MAX_RECHAZADAS)
    if rechazadas:
        lineas.append("Errores recientes que no hay que repetir (trivias rechazadas y su motivo):")
        lineas += [
            f"    · {_recortar(r['pregunta'])} — {_recortar(r['motivo'])}" for r in rechazadas
        ]
    return "\n".join(lineas)


def cadena_proveedores(con_respaldo=True):
    respaldos = (config.PROVEEDOR_RESPALDO, "openrouter") if con_respaldo else ()
    return list(dict.fromkeys((config.PROVEEDOR_GEN, *respaldos)))


async def correr(n, semilla, ruta_db=None, lote_id=None, temas=None, una_por_tema=False, con_respaldo=True):
    """Corre un lote. Con `temas` usa esos en vez de elegirlos de la rotación."""
    from agente.agente import crear_agente

    conn = db.conectar(ruta_db)
    db.importar_temas(conn, config.ROOT / "datos" / "temas.csv")
    if temas is None:
        temas = elegir_temas(db.temas_disponibles(conn), set(), n, semilla)
    if not temas:
        conn.close()
        raise SystemExit("No quedan temas activos en datos/temas.csv (todos agotados)")

    lote_id = lote_id or datetime.now(timezone.utc).strftime("lote-%Y%m%d-%H%M%S")
    db.registrar_temas_lote(conn, lote_id, [t["id"] for t in temas])
    # La rúbrica solo puede atribuir su veredicto si la corrida es de una trivia.
    una_por_tema = una_por_tema or (config.REVISION_MODO == "rubrica" and len(temas) == 1)
    pedido = armar_pedido(conn, temas, una_por_tema)
    conn.close()
    modelo_mostrado = {
        "gemini": config.MODELO_GEN,
        "groq": config.MODELO_RESPALDO,
        "openrouter": config.MODELO_OPENROUTER,
    }.get(config.PROVEEDOR_GEN, config.MODELO_GEN)
    print(f"{lote_id} · proveedor {config.PROVEEDOR_GEN} · modelo {modelo_mostrado} · {len(temas)} temas:")
    for t in temas:
        ya = f" · ya tiene {t['n_trivias']}" if t.get("n_trivias") else ""
        print(f"  [{t['id']}] {t['tema']} ({t['deporte']}){ya}")

    from agente.checkpoint import abrir_checkpointer

    inicio = time.monotonic()
    async with abrir_checkpointer() as checkpointer:
        proveedores = cadena_proveedores(con_respaldo)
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
                registros_lote = db.listar_trivias(conn, lote_ids=[lote_id])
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
    lote = db.listar_trivias(conn, lote_ids=[lote_id])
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
