"""Panel local para etiquetar trivias publicables desde SQLite."""

import json
import asyncio
import re
import subprocess
import sys
import threading
import unicodedata
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from almacen import db

WEB = ROOT / "web"
HOST = "127.0.0.1"
PORT = 8000
LOCK = threading.Lock()
MOTIVOS = list(db.MOTIVOS)
GENERACION_TIMEOUT = 20 * 60
GENERACIONES = {}
GENERACIONES_LOCK = threading.Lock()
GENERACION_ACTIVA = {"job_id": None}


def respuesta_json(handler, datos, status=200):
    contenido = json.dumps(datos, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(contenido)))
    handler.end_headers()
    handler.wfile.write(contenido)


def enriquecer(trivia, etiquetas, por_id=None):
    copia = dict(trivia)
    copia["etiqueta_humana"] = etiquetas.get(trivia["id"])
    padre = (por_id or {}).get(trivia.get("version_de"))
    if padre:
        copia["version_de_titulo"] = padre.get("titulo") or padre["id"]
    return copia


def validar_etiqueta(cuerpo):
    if not isinstance(cuerpo, dict):
        raise ValueError("Etiqueta inválida")
    publicable = cuerpo.get("publicable")
    motivo = cuerpo.get("motivo")
    comentario = cuerpo.get("comentario")
    if not isinstance(publicable, bool):
        raise ValueError("Etiqueta inválida")
    if comentario is not None and not isinstance(comentario, str):
        raise ValueError("Comentario inválido")
    if publicable:
        return publicable, None, comentario
    if motivo not in MOTIVOS:
        raise ValueError("Elige un motivo para no publicar")
    if motivo == "otro" and not (comentario or "").strip():
        raise ValueError('El motivo "Otro" requiere un comentario')
    return publicable, motivo, comentario


def reabrir_revision(conn, trivia_id):
    # Deshacer un rechazo de calidad no borra la etiqueta de la persona.
    if db.quitar_rechazo_calidad(conn, trivia_id):
        return
    with conn:
        conn.execute(
            "DELETE FROM etiquetas WHERE trivia_id = ? AND ronda = 'principal'",
            (trivia_id,),
        )
        conn.execute("UPDATE trivias SET estado = 'a_revision' WHERE id = ?", (trivia_id,))


CAMPOS_CIEGOS = ("id", "titulo", "deporte", "pregunta", "opciones", "evidencia", "explicacion")


def a_ciegas(trivia):
    """Lo único que se envía en la ronda de consistencia.

    Sin etiqueta previa, estado, motivo ni veredicto: el estado también delata la
    decisión en trivias viejas.
    """
    return {**{campo: trivia.get(campo) for campo in CAMPOS_CIEGOS}, "ronda": "consistencia"}


def guardar_decision_humana(conn, trivia_id, publicable, motivo, comentario, ronda="principal"):
    if ronda == "consistencia" and trivia_id not in {
        t["id"] for t in db.pendientes_consistencia(conn)
    }:
        raise ValueError("Esa trivia no está pendiente en la ronda de consistencia")
    db.guardar_etiqueta(
        conn, trivia_id, publicable, motivo, comentario,
        ronda=ronda, revisado_por="usuario",
    )
    db.exportar_jsonl(conn)


def es_rechazada_por_revisor(trivia, etiquetas):
    if trivia.get("revision_calidad"):  # aunque ya tenga etiqueta
        return True
    return bool(
        trivia.get("estado") == "rechazada"
        and trivia.get("proveedor_rev")
        and trivia["id"] not in etiquetas
    )


def es_no_publicable_por_usuario(trivia, etiquetas):
    etiqueta = etiquetas.get(trivia["id"])
    return bool(etiqueta and not etiqueta["publicable"])


def sin_tildes(texto):
    partes = unicodedata.normalize("NFD", str(texto or "").casefold())
    return "".join(c for c in partes if not unicodedata.combining(c))


def buscar_texto(trivias, consulta):
    """Las que tienen todas las palabras en el id, el artículo, la pregunta o las opciones."""
    palabras = sin_tildes(consulta).split()
    if not palabras:
        return trivias
    encontradas = []
    for f in trivias:
        opciones = [o.get("texto") for o in f.get("opciones") or [] if isinstance(o, dict)]
        texto = sin_tildes(" ".join(str(x or "") for x in (f.get("id"), f.get("titulo"), f.get("pregunta"), *opciones)))
        if all(p in texto for p in palabras):
            encontradas.append(f)
    return encontradas


def filtrar_por_estado(trivias, estado, etiquetas):
    filas = [trivia for trivia in trivias if trivia.get("estado") == estado]
    if estado == "a_revision":
        filas = [trivia for trivia in filas if trivia["id"] not in etiquetas]
    return filas


class Handler(BaseHTTPRequestHandler):
    def log_message(self, formato, *args):
        print(f"[{self.address_string()}] {formato % args}")

    def do_GET(self):
        url = urlparse(self.path)
        if url.path.startswith("/api/generar/"):
            job_id = url.path.removeprefix("/api/generar/")
            with GENERACIONES_LOCK:
                job = GENERACIONES.get(job_id)
            if not job:
                respuesta_json(self, {"error": "Generación no encontrada"}, 404)
                return
            respuesta_json(self, job)
            return
        if url.path == "/api/trivias":
            parametros = parse_qs(url.query)
            vista = parametros.get("vista", ["cola"])[0]
            estado_filtro = parametros.get("estado", [""])[0].strip()
            lote_filtro = parametros.get("lote", [""])[0].strip()
            deporte_filtro = parametros.get("deporte", [""])[0].strip()
            consulta = parametros.get("q", [""])[0].strip()
            limite = min(int(parametros.get("limite", ["10"])[0]), 500)
            try:
                with LOCK:
                    conn = db.conectar()
                    todas = db.listar_trivias(conn)
                    etiquetas = db.etiquetas(conn)
                    titulos = db.titulos_comparacion()
                    if vista == "rechazadas_revisor":
                        filas = [f for f in todas if es_rechazada_por_revisor(f, etiquetas)]
                    elif vista == "no_publicables_humano":
                        filas = [f for f in todas if es_no_publicable_por_usuario(f, etiquetas)]
                    elif vista == "consistencia":
                        filas = db.pendientes_consistencia(conn)
                        # Los filtros por estado, lote o deporte no aplican: darían pistas.
                        estado_filtro = lote_filtro = deporte_filtro = consulta = ""
                    elif vista == "todos":
                        filas = list(todas)
                    else:
                        # Solo trivias ya revisadas por el LLM (no `pendiente`) y sin etiqueta humana.
                        filas = [
                            f for f in todas
                            if f.get("estado") in {"a_revision", "aprobada"} and f["id"] not in etiquetas
                        ]
                        if vista == "comparacion":
                            filas = [f for f in filas if db.es_de_comparacion(f, titulos)]
                    if estado_filtro:
                        filas = filtrar_por_estado(filas, estado_filtro, etiquetas)
                    if lote_filtro:
                        filas = [f for f in filas if f.get("lote_id") == lote_filtro]
                    if deporte_filtro:
                        filas = [f for f in filas if f.get("deporte") == deporte_filtro]
                    filas = buscar_texto(filas, consulta)

                    por_estado = {}
                    lotes = set()
                    deportes = set()
                    cola_pendiente = 0
                    a_revision_pendiente = 0
                    comparacion_pendiente = 0
                    for f in todas:
                        est = f.get("estado") or "desconocido"
                        por_estado[est] = por_estado.get(est, 0) + 1
                        if f.get("lote_id"):
                            lotes.add(f["lote_id"])
                        if f.get("deporte"):
                            deportes.add(f["deporte"])
                        if est in {"a_revision", "aprobada"} and f["id"] not in etiquetas:
                            cola_pendiente += 1
                            comparacion_pendiente += db.es_de_comparacion(f, titulos)
                        if est == "a_revision" and f["id"] not in etiquetas:
                            a_revision_pendiente += 1

                    etiquetas_si = sum(1 for e in etiquetas.values() if e.get("publicable"))
                    etiquetas_no = len(etiquetas) - etiquetas_si
                    resumen = {
                        "total_trivias": len(todas),
                        "cola_pendiente": cola_pendiente,
                        "etiquetas_total": len(etiquetas),
                        "etiquetas_si": etiquetas_si,
                        "etiquetas_no": etiquetas_no,
                        "a_revision_pendiente": a_revision_pendiente,
                        "comparacion_pendiente": comparacion_pendiente,
                        "por_estado": por_estado,
                        "lotes": sorted(lotes, reverse=True),
                        "deportes": sorted(deportes),
                        "consistencia": db.estado_consistencia(conn),
                    }
                    por_id = {f["id"]: f for f in todas}
                    datos = [
                        a_ciegas(f) if vista == "consistencia" else enriquecer(f, etiquetas, por_id)
                        for f in filas[:limite]
                    ]
                    conn.close()
                respuesta_json(self, {
                    "trivias": datos,
                    "total_filtrado": len(filas),
                    "motivos": MOTIVOS,
                    "resumen": resumen,
                })
            except (ValueError, TypeError):
                respuesta_json(self, {"error": "Parámetros inválidos"}, 400)
            return
        if url.path == "/":
            self.servir_archivo(WEB / "index.html", "text/html; charset=utf-8")
            return
        if url.path.startswith("/static/"):
            nombre = url.path.removeprefix("/static/")
            mime = {"app.js": "text/javascript; charset=utf-8", "styles.css": "text/css; charset=utf-8"}.get(nombre)
            if mime:
                self.servir_archivo(WEB / nombre, mime)
                return
        respuesta_json(self, {"error": "No encontrado"}, 404)

    def do_PATCH(self):
        prefijo = "/api/trivias/"
        if not self.path.startswith(prefijo):
            respuesta_json(self, {"error": "No encontrado"}, 404)
            return
        trivia_id = self.path.removeprefix(prefijo).split("?", 1)[0]
        try:
            largo = int(self.headers.get("Content-Length", "0"))
            cuerpo = json.loads(self.rfile.read(largo))
            if cuerpo.get("estado") == "a_revision":
                with LOCK:
                    conn = db.conectar()
                    if not db.obtener_trivia(conn, trivia_id):
                        conn.close()
                        respuesta_json(self, {"error": "Trivia no encontrada"}, 404)
                        return
                    reabrir_revision(conn, trivia_id)
                    db.exportar_jsonl(conn)
                    todas = db.listar_trivias(conn)
                    por_id = {t["id"]: t for t in todas}
                    trivia = enriquecer(
                        db.obtener_trivia(conn, trivia_id),
                        db.etiquetas(conn),
                        por_id,
                    )
                    conn.close()
                respuesta_json(self, {"trivia": trivia})
                return
            publicable, motivo, comentario = validar_etiqueta(cuerpo)
            ronda = cuerpo.get("ronda", "principal")
            if ronda not in db.RONDAS:
                raise ValueError("Ronda inválida")
        except (KeyError, ValueError, TypeError, json.JSONDecodeError) as error:
            respuesta_json(self, {"error": str(error) or "Etiqueta inválida"}, 400)
            return

        with LOCK:
            conn = db.conectar()
            if not db.obtener_trivia(conn, trivia_id):
                conn.close()
                respuesta_json(self, {"error": "Trivia no encontrada"}, 404)
                return
            try:
                guardar_decision_humana(conn, trivia_id, publicable, motivo, comentario, ronda)
            except ValueError as error:
                conn.close()
                respuesta_json(self, {"error": str(error)}, 409)
                return
            if ronda == "consistencia":
                conn.close()
                respuesta_json(self, {"ok": True, "id": trivia_id})
                return
            todas = db.listar_trivias(conn)
            por_id = {t["id"]: t for t in todas}
            trivia = enriquecer(
                db.obtener_trivia(conn, trivia_id),
                db.etiquetas(conn),
                por_id,
            )
            conn.close()
        respuesta_json(self, {"trivia": trivia})

    def do_DELETE(self):
        prefijo = "/api/trivias/"
        if not self.path.startswith(prefijo):
            respuesta_json(self, {"error": "No encontrado"}, 404)
            return
        trivia_id = self.path.removeprefix(prefijo).split("?", 1)[0]
        with LOCK:
            conn = db.conectar()
            if not db.obtener_trivia(conn, trivia_id):
                conn.close()
                respuesta_json(self, {"error": "Trivia no encontrada"}, 404)
                return
            conn.execute("DELETE FROM etiquetas WHERE trivia_id = ?", (trivia_id,))
            conn.execute("DELETE FROM trivias WHERE id = ?", (trivia_id,))
            conn.commit()
            db.exportar_jsonl(conn)
            conn.close()
        respuesta_json(self, {"ok": True, "id": trivia_id, "eliminada": True})

    def do_POST(self):
        if self.path == "/api/generar":
            with GENERACIONES_LOCK:
                if GENERACION_ACTIVA["job_id"]:
                    respuesta_json(
                        self,
                        {"error": "Ya hay una generación en curso. Espera a que termine."},
                        409,
                    )
                    return
                while len(GENERACIONES) >= 20:
                    GENERACIONES.pop(next(iter(GENERACIONES)))
                job_id = uuid.uuid4().hex
                GENERACIONES[job_id] = {"job_id": job_id, "estado": "ejecutando"}
                GENERACION_ACTIVA["job_id"] = job_id
            threading.Thread(
                target=ejecutar_generacion,
                args=(job_id,),
                daemon=True,
            ).start()
            respuesta_json(self, {"job_id": job_id, "estado": "ejecutando"}, 202)
            return
        if self.path == "/api/consistencia":
            with LOCK:
                conn = db.conectar()
                try:
                    db.iniciar_consistencia(conn)
                    estado = db.estado_consistencia(conn)
                except ValueError as error:
                    respuesta_json(self, {"error": str(error)}, 409)
                    return
                finally:
                    conn.close()
            respuesta_json(self, {"consistencia": estado}, 201)
            return
        if self.path == "/api/revisar":
            from agente.revisor import revisar_trivia_con_metadatos
            with LOCK:
                conn = db.conectar()
                pendientes = db.listar_trivias(conn, estados=["pendiente"])
                conn.close()
            if not pendientes:
                respuesta_json(self, {"ok": True, "revisadas": 0, "detalle": {}})
                return
            from agente.tools import leer_articulo
            conteo = {"aprobada": 0, "rechazada": 0, "a_revision": 0}
            for t in pendientes:
                # El revisor necesita el artículo completo (la copia local del MCP):
                # sin él no puede saber si la evidencia sustenta la respuesta.
                try:
                    articulo = leer_articulo(t.get("archivo") or "")
                except ValueError:
                    conteo["sin_articulo"] = conteo.get("sin_articulo", 0) + 1
                    continue
                try:
                    veredicto, proveedor_rev, modelo_rev = revisar_trivia_con_metadatos(t, articulo)
                    pasa = veredicto.get("sustenta_respuesta") and veredicto.get("unica_correcta")
                    nuevo = "a_revision" if pasa else "rechazada"
                    with LOCK:
                        conn = db.conectar()
                        db.guardar_veredicto_revisor(conn, t["id"], veredicto, modelo_rev, proveedor_rev)
                        conn.close()
                    conteo[nuevo] = conteo.get(nuevo, 0) + 1
                except Exception as exc:
                    hechas = sum(v for k, v in conteo.items() if k != "sin_articulo")
                    if hechas:
                        with LOCK:
                            conn = db.conectar()
                            db.exportar_jsonl(conn)
                            conn.close()
                    avance = (
                        f"Revisé {hechas} de {len(pendientes)} (quedaron guardadas); "
                        if hechas else f"No pude revisar ninguna de las {len(pendientes)} pendientes: "
                    )
                    respuesta_json(self, {
                        "error": f"{avance}corté en {t['id']} porque {exc} Las demás siguen pendientes.",
                        "revisadas": hechas,
                        "detalle": conteo,
                    }, 503 if "ningún proveedor" in str(exc) else 500)
                    return
            with LOCK:
                conn = db.conectar()
                db.exportar_jsonl(conn)
                conn.close()
            revisadas = sum(v for k, v in conteo.items() if k != "sin_articulo")
            respuesta_json(self, {"ok": True, "revisadas": revisadas, "detalle": conteo})
            return
        prefijo_trivia = "/api/trivias/"
        if self.path.startswith(prefijo_trivia) and self.path.endswith("/regenerar"):
            trivia_id = self.path[len(prefijo_trivia):-len("/regenerar")].strip("/")
            with LOCK:
                conn = db.conectar()
                original = db.obtener_trivia(conn, trivia_id)
                etiqueta = db.etiquetas(conn).get(trivia_id)
                conn.close()
            if not original:
                respuesta_json(self, {"error": "Trivia no encontrada"}, 404)
                return
            if not etiqueta or etiqueta["publicable"]:
                respuesta_json(
                    self,
                    {"error": "Solo se puede generar otra versión de una trivia marcada No publicar"},
                    409,
                )
                return
            if original.get("origen") != "agente":
                respuesta_json(
                    self,
                    {"error": "Por ahora solo se pueden rehacer trivias generadas por el agente"},
                    409,
                )
                return
            with GENERACIONES_LOCK:
                if GENERACION_ACTIVA["job_id"]:
                    respuesta_json(
                        self,
                        {"error": "Ya hay una generación en curso. Espera a que termine."},
                        409,
                    )
                    return
                while len(GENERACIONES) >= 20:
                    GENERACIONES.pop(next(iter(GENERACIONES)))
                job_id = uuid.uuid4().hex
                lote_id = (
                    "lote-regeneracion-"
                    + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
                    + "-"
                    + job_id[:8]
                )
                GENERACIONES[job_id] = {
                    "job_id": job_id,
                    "tipo": "regeneracion",
                    "estado": "ejecutando",
                    "trivia_id": trivia_id,
                    "lote_id": lote_id,
                }
                GENERACION_ACTIVA["job_id"] = job_id
            threading.Thread(
                target=ejecutar_regeneracion,
                args=(job_id, trivia_id, lote_id),
                daemon=True,
            ).start()
            respuesta_json(
                self,
                {"job_id": job_id, "tipo": "regeneracion", "estado": "ejecutando"},
                202,
            )
            return
        prefijo = "/api/lotes/"
        if not self.path.startswith(prefijo) or not self.path.endswith("/reanudar"):
            respuesta_json(self, {"error": "No encontrado"}, 404)
            return
        lote_id = self.path[len(prefijo):-len("/reanudar")].strip("/")
        try:
            largo = int(self.headers.get("Content-Length", "0"))
            cuerpo = json.loads(self.rfile.read(largo) or b"{}")
            decision = cuerpo.get("decision", "approve")
            mensaje = cuerpo.get("mensaje")
            cantidad = cuerpo.get("cantidad")
            if cantidad is not None:
                cantidad = int(cantidad)
                if cantidad < 1 or cantidad > 10:
                    raise ValueError("cantidad debe estar entre 1 y 10")
            if decision not in {"approve", "reject"}:
                raise ValueError
            from agente.reanudar import reanudar_lote
            resultado = asyncio.run(reanudar_lote(lote_id, decision, mensaje, cantidad=cantidad))
            respuesta_json(self, {"lote_id": lote_id, "reanudado": True, "resultado": str(resultado)})
        except (ValueError, TypeError, json.JSONDecodeError) as error:
            respuesta_json(self, {"error": str(error) or "Solicitud inválida"}, 400)
        except Exception as error:
            respuesta_json(self, {"error": f"No se pudo reanudar: {type(error).__name__}"}, 409)

    def servir_archivo(self, ruta, tipo):
        try:
            contenido = ruta.read_bytes()
        except FileNotFoundError:
            respuesta_json(self, {"error": "Archivo no encontrado"}, 404)
            return
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(contenido)))
        self.end_headers()
        self.wfile.write(contenido)


def ejecutar_generacion(job_id):
    """Ejecuta una generación fuera del hilo que atiende la petición HTTP."""
    try:
        res = subprocess.run(
            [sys.executable, "-u", "-m", "agente.generar", "--n", "1"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=GENERACION_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        job = {
            "job_id": job_id,
            "estado": "error",
            "error": (
                "La generación superó el límite de 20 minutos. "
                "Actualizá la cola antes de volver a intentar."
            ),
        }
    except OSError:
        job = {
            "job_id": job_id,
            "estado": "error",
            "error": "No se pudo iniciar el proceso de generación.",
        }
    else:
        salida = (res.stdout or "") + "\n" + (res.stderr or "")
        if res.returncode != 0:
            job = {
                "job_id": job_id,
                "estado": "error",
                "error": salida.strip()[-400:] or "Error al generar",
            }
        else:
            lote = re.search(r"lote-\d{8}-\d{6}", salida)
            job = {
                "job_id": job_id,
                "estado": "terminado",
                "lote_id": lote.group(0) if lote else None,
            }

    with GENERACIONES_LOCK:
        GENERACIONES[job_id] = job
        if GENERACION_ACTIVA["job_id"] == job_id:
            GENERACION_ACTIVA["job_id"] = None


def ejecutar_regeneracion(job_id, trivia_id, lote_id):
    """Genera y guarda una alternativa sin sobrescribir la decisión original."""
    try:
        from agente.regenerar import regenerar_trivia

        resultado = asyncio.run(regenerar_trivia(trivia_id, lote_id))
        job = {
            "job_id": job_id,
            "tipo": "regeneracion",
            "estado": "terminado",
            "trivia_id": resultado["id"],
            "estado_trivia": resultado["estado"],
            "lote_id": resultado["lote_id"],
            "version_de": resultado["version_de"],
        }
        if resultado.get("advertencia"):
            job["advertencia"] = resultado["advertencia"]
    except (ValueError, RuntimeError) as error:
        job = {
            "job_id": job_id,
            "tipo": "regeneracion",
            "estado": "error",
            "error": str(error),
        }
    except Exception as error:
        job = {
            "job_id": job_id,
            "tipo": "regeneracion",
            "estado": "error",
            "error": f"No se pudo generar otra versión ({type(error).__name__})",
        }

    with GENERACIONES_LOCK:
        GENERACIONES[job_id] = job
        if GENERACION_ACTIVA["job_id"] == job_id:
            GENERACION_ACTIVA["job_id"] = None


if __name__ == "__main__":
    db.conectar().close()  # corta acá si falta la base (ver almacen.importar)
    servidor = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Panel de trivias: http://{HOST}:{PORT}")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nPanel detenido.")
    finally:
        servidor.server_close()
