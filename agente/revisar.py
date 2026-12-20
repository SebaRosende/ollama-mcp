"""Revisa con el LLM las trivias `pendiente` sin tener que apretar el botón de la UI.

    python -m agente.revisar [--limite 200] [--horas 12] [--seguir] [--sin-groq]
    python -m agente.revisar --ids lista.json [--sin-groq]   # volver a revisar esas trivias

Toma las trivias `pendiente` del agente (las más viejas primero), lee su copia
local del artículo (`archivo`) y les pasa el revisor (OpenRouter con fallback,
luego Groq). Cada veredicto queda en la base: `a_revision` si pasa, `rechazada`
con motivo si no. La decisión de publicar sigue siendo humana en la UI.

Cuando se acaba la cuota de todos los proveedores **no termina**: espera y
vuelve a probar (1 h si el límite es diario, si no retroceso de 1 a 30 min).

Con `--ids` (un JSON con una lista de ids) vuelve a revisar esas trivias aunque
ya tengan veredicto; la etiqueta humana no se toca (va en otra tabla).
`--sin-groq` usa solo OpenRouter.

No toca trivias creadas hace menos de `--margen` minutos (por defecto 15), para
no revisar dos veces lo que `agente.lotes` está revisando en ese momento.

Para cuando:
- no quedan pendientes (salvo con `--seguir`, que cada 10 min busca nuevas);
- llega a `--limite` revisadas;
- pasan `--horas` horas (si se indicó);
- existe el archivo `datos/PARAR_REVISION` (borrarlo antes de volver a correr);
- se aprieta Ctrl+C.

El log queda en `datos/logs/revisar-AAAAMMDD-HHMMSS.log`. Nunca se imprimen claves.
"""

import argparse
import json
import sys
import time
from pathlib import Path
from datetime import datetime, timedelta, timezone

from agente import config
from agente.lotes import CARPETA_LOGS, Registro
from almacen import db

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ARCHIVO_PARAR = config.ROOT / "datos" / "PARAR_REVISION"
ESPERA_BASE = 60
ESPERA_MAX = 30 * 60
ESPERA_DIARIA = 60 * 60
ESPERA_SIN_PENDIENTES = 10 * 60
EXPORTAR_CADA = 10
INTENTOS_POR_TRIVIA = 2


def es_cuota(error):
    """True si todas las fallas del revisor son por límite de uso (no por la trivia)."""
    fallas = getattr(error, "fallas", None) or [str(error)]
    return all(("límite" in f or "cupo" in f) for f in fallas)


def es_diaria(error):
    return any(("diario" in f) for f in getattr(error, "fallas", []))


def pendientes(conn, margen_min, excluir=()):
    """Pendientes del agente creadas hace más de `margen_min` minutos, las más viejas primero."""
    corte = (datetime.now(timezone.utc) - timedelta(minutes=margen_min)).isoformat(timespec="seconds")
    filas = conn.execute(
        "SELECT id FROM trivias WHERE estado = 'pendiente' AND origen = 'agente'"
        " AND archivo IS NOT NULL AND creado_en <= ? ORDER BY creado_en, rowid",
        (corte,)).fetchall()
    return [f["id"] for f in filas if f["id"] not in excluir]


def revisar_una(conn, trivia_id, revisar_fn, leer_fn, forzar=False):
    """Revisa y guarda una trivia. Devuelve el estado nuevo, o None si no correspondía.

    Sin `forzar` solo revisa las `pendiente`; con `forzar`, cualquiera con artículo.
    """
    trivia = db.obtener_trivia(conn, trivia_id)
    if not trivia or not trivia.get("archivo") or (trivia["estado"] != "pendiente" and not forzar):
        return None
    veredicto, proveedor, modelo = revisar_fn(trivia, leer_fn(trivia["archivo"]))
    db.guardar_veredicto_revisor(conn, trivia_id, veredicto, modelo, proveedor)
    return db.obtener_trivia(conn, trivia_id)["estado"]


def correr(limite=None, horas=None, seguir=False, margen=15, ruta_db=None,
           revisar_fn=None, leer_fn=None, dormir=time.sleep, log=print, reloj=time.monotonic,
           ids=None, proveedores=None):
    """Bucle principal. Devuelve el conteo por estado de esta corrida.

    Con `ids` revisa esa lista (aunque ya tengan veredicto) en vez de las pendientes.
    """
    if revisar_fn is None:
        from agente.revisor import revisar_trivia_con_metadatos

        def revisar_fn(trivia, articulo):
            return revisar_trivia_con_metadatos(trivia, articulo, proveedores)
    if leer_fn is None:
        from agente.tools import leer_articulo as leer_fn
    inicio = reloj()
    conteo = {"a_revision": 0, "rechazada": 0}
    intentos, saltear, hechas_ids = {}, set(), set()
    fallos_cuota = 0
    sin_exportar = 0
    conn = db.conectar(ruta_db)

    def esperar(segundos):
        if horas:
            segundos = max(0, min(segundos, horas * 3600 - (reloj() - inicio)))
        dormir(segundos)

    def hechas():
        return sum(conteo.values())

    def exportar():
        nonlocal sin_exportar
        if sin_exportar:
            db.exportar_jsonl(conn)
            sin_exportar = 0

    def motivo_para_parar():
        if ARCHIVO_PARAR.exists():
            return f"existe {ARCHIVO_PARAR.name}"
        if limite and hechas() >= limite:
            return f"llegué a {limite} revisadas"
        if horas and reloj() - inicio >= horas * 3600:
            return f"pasaron {horas} h"
        return None

    try:
        while not (motivo := motivo_para_parar()):
            if ids is not None:
                cola = [i for i in ids if i not in saltear and i not in hechas_ids]
            else:
                cola = pendientes(conn, margen, excluir=saltear)
            if not cola:
                exportar()
                if not seguir:
                    motivo = "no quedan pendientes" if ids is None else "terminé la lista"
                    break
                log(f"Sin pendientes; vuelvo a mirar en {ESPERA_SIN_PENDIENTES // 60} min.")
                esperar(ESPERA_SIN_PENDIENTES)
                continue
            log(f"Pendientes por revisar: {len(cola)}")
            for trivia_id in cola:
                if (motivo := motivo_para_parar()):
                    break
                try:
                    estado = revisar_una(conn, trivia_id, revisar_fn, leer_fn, forzar=ids is not None)
                except Exception as error:
                    if es_cuota(error):
                        exportar()
                        fallos_cuota += 1
                        espera = ESPERA_DIARIA if es_diaria(error) else min(
                            ESPERA_BASE * 2 ** (fallos_cuota - 1), ESPERA_MAX)
                        log(f"⚠ sin cuota del revisor: {error}")
                        log(f"  espero {espera // 60} min y reintento ({hechas()} revisadas hasta ahora).")
                        esperar(espera)
                        break  # vuelve a armar la cola
                    intentos[trivia_id] = intentos.get(trivia_id, 0) + 1
                    log(f"⚠ {trivia_id}: {error}")
                    if intentos[trivia_id] >= INTENTOS_POR_TRIVIA:
                        saltear.add(trivia_id)
                        log(f"  la salteo en esta corrida (queda pendiente).")
                    continue
                fallos_cuota = 0
                hechas_ids.add(trivia_id)
                if estado is None:
                    continue
                conteo[estado] = conteo.get(estado, 0) + 1
                sin_exportar += 1
                log(f"  {'✔' if estado == 'a_revision' else '✘'} {estado:<10} {trivia_id}")
                if sin_exportar >= EXPORTAR_CADA:
                    exportar()
                dormir(config.PAUSA_ENTRE_CONSULTAS)
            else:
                continue
            if motivo:
                break
    except KeyboardInterrupt:
        motivo = "Ctrl+C"
    finally:
        exportar()
        quedan = conn.execute(
            "SELECT count(*) FROM trivias WHERE estado = 'pendiente' AND origen = 'agente'").fetchone()[0]
        conn.close()
    resumen = ", ".join(f"{k} {v}" for k, v in conteo.items())
    log(f"Fin ({motivo}): {hechas()} revisadas ({resumen}). Quedan {quedan} pendientes.")
    return conteo


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limite", type=int, help="máximo de trivias a revisar")
    parser.add_argument("--horas", type=float, help="tiempo máximo de la corrida")
    parser.add_argument("--seguir", action="store_true", help="no terminar si no hay pendientes")
    parser.add_argument("--margen", type=int, default=15,
                        help="minutos de antigüedad mínima (evita chocar con agente.lotes)")
    parser.add_argument("--ids", help="JSON con la lista de ids a volver a revisar")
    parser.add_argument("--sin-groq", action="store_true", help="usar solo OpenRouter")
    args = parser.parse_args(argv)
    ids = json.loads(Path(args.ids).read_text(encoding="utf-8")) if args.ids else None
    proveedores = ("openrouter",) if args.sin_groq else None
    log = Registro(CARPETA_LOGS / datetime.now().strftime("revisar-%Y%m%d-%H%M%S.log"))
    try:
        log(f"Proveedores: {', '.join(proveedores) if proveedores else 'por defecto (OpenRouter → Groq)'}"
            + (f"; lista de {len(ids)} ids" if ids is not None else ""))
        correr(args.limite, args.horas, args.seguir, args.margen, log=log, ids=ids, proveedores=proveedores)
    finally:
        log.cerrar()


if __name__ == "__main__":
    main()
