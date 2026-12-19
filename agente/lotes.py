"""Genera trivias en lotes sucesivos hasta llegar a una meta, mostrando el avance.

    python -m agente.lotes --cantidad 50 [--tam 10] [--horas 5]

Cada lote elige `tam` temas activos (balanceados por deporte; los menos usados primero),
corre el agente y aprueba las pausas HITL **solo para guardar** las trivias:
quedan `pendiente`/`a_revision`/`rechazada` y la decisión de publicar sigue
siendo humana en la UI.

Ante errores del proveedor (429/503/504, etc.) espera con retroceso exponencial
y vuelve a intentar; el proceso no termina por un error de LLM.

Al cerrar cada lote completo, los temas que no dieron ninguna trivia válida
quedan `agotados` y salen de la rotación (db.cerrar_lote).

Para cuando:
- llega a `--cantidad` trivias guardadas en esta corrida;
- pasan `--horas` horas (si se indicó);
- pasan 2 horas seguidas sin guardar nada;
- existe el archivo `datos/PARAR` (borrarlo antes de volver a correr);
- se aprieta Ctrl+C.

Todo lo que se muestra en pantalla se guarda también en
`datos/logs/lotes-AAAAMMDD-HHMMSS.log`. Nunca se imprimen claves.
"""

import argparse
import asyncio
import logging
import os
import random
import sys
import time
import warnings
from datetime import datetime, timezone

from agente import config
from almacen import db

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ARCHIVO_PARAR = config.ROOT / "datos" / "PARAR"
ARCHIVO_LOCK = config.ROOT / "datos" / "GENERANDO.lock"
CARPETA_LOGS = config.ROOT / "datos" / "logs"
SIN_PROGRESO_MAX = 2 * 3600
ESPERA_BASE = 60
ESPERA_MAX = 30 * 60
MAX_VUELTAS_REANUDAR = 80


class Registro:
    """Escribe cada línea en pantalla y en el archivo de log."""

    def __init__(self, ruta=None):
        self.archivo = None
        if ruta:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            self.archivo = open(ruta, "a", encoding="utf-8")
        self.inicio = time.monotonic()

    def __call__(self, texto=""):
        transcurrido = int(time.monotonic() - self.inicio)
        linea = f"[{datetime.now():%H:%M:%S} +{transcurrido // 3600}:{transcurrido // 60 % 60:02d}] {texto}"
        print(linea, flush=True)
        if self.archivo:
            self.archivo.write(linea + "\n")
            self.archivo.flush()

    def cerrar(self):
        if self.archivo:
            self.archivo.close()


def nuevo_lote_id():
    return datetime.now(timezone.utc).strftime("lote-%Y%m%d-%H%M%S")


def trivias_de(lote_ids, ruta_db=None):
    conn = db.conectar(ruta_db)
    filas = db.listar_trivias(conn, lote_ids=lote_ids)
    conn.close()
    return filas


def cerrar_lote(lote_id, ruta_db=None):
    """Marca agotados los temas del lote que no dieron trivias válidas."""
    conn = db.conectar(ruta_db)
    try:
        return db.cerrar_lote(conn, lote_id)
    finally:
        conn.close()


def describir(trivia):
    estado = trivia["estado"]
    marca = {"pendiente": "✔", "a_revision": "✔", "aprobada": "✔"}.get(estado, "✘")
    motivo = f" · {trivia['motivo_rechazo']}" if trivia.get("motivo_rechazo") else ""
    modelo = trivia.get("modelo_gen") or trivia.get("proveedor_gen") or "?"
    return f"  {marca} {estado:<10} [{modelo}] {trivia['titulo']}: {trivia['pregunta']}{motivo}"


def resumen(filas):
    cuenta = {}
    for t in filas:
        cuenta[t["estado"]] = cuenta.get(t["estado"], 0) + 1
    return ", ".join(f"{estado} {n}" for estado, n in sorted(cuenta.items())) or "nada"


def es_limite(error):
    texto = f"{type(error).__name__} {error}".lower()
    return any(clave in texto for clave in ("ratelimit", "429", "503", "504", "quota", "resource_exhausted", "overloaded"))


async def contar_pausas(lote_id, ruta_db=None):
    """Cantidad de guardados esperando aprobación en el thread del lote."""
    from agente.agente import crear_agente
    from agente.checkpoint import abrir_checkpointer

    async with abrir_checkpointer() as checkpointer:
        agente, _cliente = await crear_agente(ruta_db, lote_id, checkpointer=checkpointer)
        estado = await agente.aget_state({"configurable": {"thread_id": lote_id}})
    return sum(
        len(getattr(interrupcion, "value", {}).get("action_requests", ()))
        for tarea in estado.tasks
        for interrupcion in (getattr(tarea, "interrupts", ()) or ())
    )


async def generar_lote(tam, semilla, ruta_db, lote_id):
    from agente import generar

    await generar.correr(tam, semilla, ruta_db=ruta_db, lote_id=lote_id)


async def aprobar_guardado(lote_id, ruta_db):
    from agente.reanudar import reanudar_lote

    await reanudar_lote(lote_id, "approve", ruta_db=ruta_db)


async def orquestar(
    cantidad,
    tam=10,
    horas=None,
    ruta_db=None,
    log=print,
    generar_fn=generar_lote,
    pausas_fn=contar_pausas,
    aprobar_fn=aprobar_guardado,
    dormir=asyncio.sleep,
    reloj=time.monotonic,
    archivo_parar=ARCHIVO_PARAR,
    lote_id_fn=nuevo_lote_id,
    cerrar_fn=cerrar_lote,
):
    """Corre lotes hasta la meta. Devuelve la lista de trivias guardadas."""
    inicio = reloj()
    ultimo_progreso = inicio
    lotes = []
    fallos_seguidos = 0
    vistos = set()

    def guardadas():
        return trivias_de(set(lotes), ruta_db)

    def mostrar_nuevas():
        for t in guardadas():
            if t["id"] not in vistos:
                vistos.add(t["id"])
                log(describir(t))

    async def esperar(segundos, motivo):
        log(f"⚠ {motivo} → espero {segundos} s")
        restante = segundos
        while restante > 0 and not archivo_parar.exists():
            paso = min(30, restante)
            await dormir(paso)
            restante -= paso

    while True:
        filas = guardadas()
        if len(filas) >= cantidad:
            log(f"Meta alcanzada: {len(filas)}/{cantidad}.")
            break
        if archivo_parar.exists():
            log(f"Encontré {archivo_parar.name}: paro.")
            break
        if horas is not None and reloj() - inicio >= horas * 3600:
            log(f"Pasaron {horas} h: paro.")
            break
        if reloj() - ultimo_progreso >= SIN_PROGRESO_MAX:
            log("2 horas sin guardar trivias nuevas: paro.")
            break

        lote_id = lote_id_fn()
        while lote_id in lotes:
            await dormir(1)
            lote_id = lote_id_fn()
        lotes.append(lote_id)
        semilla = random.SystemRandom().randrange(10**6)
        log(f"=== {lote_id} · {tam} temas · semilla {semilla} · llevo {len(filas)}/{cantidad} ===")

        antes = len(filas)
        completo = True
        try:
            await generar_fn(tam, semilla, ruta_db, lote_id)
        except SystemExit as error:
            # generar.correr corta así cuando ya no quedan temas sin usar.
            lotes.remove(lote_id)
            log(f"{error}: paro.")
            break
        except Exception as error:
            completo = False
            log(f"⚠ generación falló: {type(error).__name__}")

        vueltas = 0
        fallos_reanudar = 0
        while vueltas < MAX_VUELTAS_REANUDAR and not archivo_parar.exists():
            mostrar_nuevas()
            try:
                pausas = await pausas_fn(lote_id, ruta_db)
            except Exception as error:
                completo = False
                log(f"⚠ no pude leer el estado del lote: {type(error).__name__}")
                break
            if not pausas:
                break
            vueltas += 1
            try:
                await aprobar_fn(lote_id, ruta_db)
                fallos_reanudar = 0
            except Exception as error:
                fallos_reanudar += 1
                if fallos_reanudar >= 5:
                    completo = False
                    log(f"⚠ reanudar falló 5 veces seguidas ({type(error).__name__}); dejo el lote.")
                    break
                espera = min(ESPERA_BASE * 2 ** (fallos_reanudar - 1), ESPERA_MAX)
                await esperar(espera, f"reanudar falló ({type(error).__name__})")
        mostrar_nuevas()

        if vueltas >= MAX_VUELTAS_REANUDAR or archivo_parar.exists():
            completo = False
        if completo:
            try:
                agotados = cerrar_fn(lote_id, ruta_db)
            except Exception as error:
                agotados = []
                log(f"⚠ no pude cerrar el lote: {type(error).__name__}")
            if agotados:
                log(f"Temas agotados en este lote: {', '.join(agotados)}")

        filas = guardadas()
        nuevas = [t for t in filas if t["lote_id"] == lote_id]
        log(f"Fin de {lote_id}: {len(nuevas)} guardadas ({resumen(nuevas)}). Total {len(filas)}/{cantidad}: {resumen(filas)}.")

        if len(filas) > antes:
            ultimo_progreso = reloj()
            fallos_seguidos = 0
        else:
            fallos_seguidos += 1
            espera = min(ESPERA_BASE * 2 ** (fallos_seguidos - 1), ESPERA_MAX)
            await esperar(espera, f"lote sin trivias ({fallos_seguidos} seguido/s)")

    return guardadas()


def proceso_vivo(pid):
    """Consulta si el proceso existe, sin enviarle señales (en Windows os.kill lo mataría)."""
    if os.name == "nt":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        codigo = ctypes.c_ulong()
        kernel32.GetExitCodeProcess(handle, ctypes.byref(codigo))
        kernel32.CloseHandle(handle)
        return codigo.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def tomar_lock():
    """Evita dos corridas de lotes a la vez. Devuelve False si ya hay una viva."""
    if ARCHIVO_LOCK.exists():
        try:
            if proceso_vivo(int(ARCHIVO_LOCK.read_text().strip())):
                return False
        except ValueError:
            pass
    ARCHIVO_LOCK.write_text(str(os.getpid()))
    return True


def silenciar_ruido():
    warnings.filterwarnings("ignore")
    for nombre in ("langchain_google_genai", "google_genai", "httpx", "mcp", "langchain_core"):
        logging.getLogger(nombre).setLevel(logging.ERROR)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cantidad", type=int, required=True, help="trivias a guardar en esta corrida")
    parser.add_argument("--tam", type=int, default=10, help="temas por lote (default 10)")
    parser.add_argument("--horas", type=float, default=None, help="tope de horas (opcional)")
    args = parser.parse_args()

    if ARCHIVO_PARAR.exists():
        raise SystemExit(f"Existe {ARCHIVO_PARAR}: borralo para poder correr.")
    if not tomar_lock():
        raise SystemExit("Ya hay otra corrida de lotes activa (datos/GENERANDO.lock).")

    silenciar_ruido()
    ruta_log = CARPETA_LOGS / f"lotes-{datetime.now():%Y%m%d-%H%M%S}.log"
    log = Registro(ruta_log)
    log(f"Meta {args.cantidad} trivias · lotes de {args.tam} · proveedor {config.PROVEEDOR_GEN} "
        f"({config.MODELO_GEN}) → {config.PROVEEDOR_RESPALDO} → openrouter · log {ruta_log}")
    log("Para cortar: Ctrl+C o crear el archivo datos/PARAR.")
    try:
        filas = asyncio.run(orquestar(args.cantidad, args.tam, args.horas, log=log))
        log(f"Terminado: {len(filas)} guardadas ({resumen(filas)}).")
    except KeyboardInterrupt:
        log("Cortado con Ctrl+C. Lo guardado queda en la base.")
    finally:
        conn = db.conectar()
        db.exportar_jsonl(conn)
        conn.close()
        log.cerrar()
        ARCHIVO_LOCK.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
