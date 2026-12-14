"""Panel local para revisar y clasificar las trivias generadas."""

import json
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parent.parent
SALIDA = ROOT / "datos" / "resultados_trivia.json"
WEB = ROOT / "web"
HOST = "127.0.0.1"
PORT = 8000
LOCK = threading.Lock()


def cargar_resultados():
    if not SALIDA.exists():
        return []
    datos = json.loads(SALIDA.read_text(encoding="utf-8"))
    if not isinstance(datos, list):
        raise ValueError("resultados_trivia.json no contiene una lista")
    return datos


def guardar_resultados(resultados):
    temporal = SALIDA.with_suffix(".review.tmp")
    temporal.write_text(
        json.dumps(resultados, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporal.replace(SALIDA)


def respuesta_json(handler, datos, status=200):
    contenido = json.dumps(datos, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(contenido)))
    handler.end_headers()
    handler.wfile.write(contenido)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, formato, *args):
        print(f"[{self.address_string()}] {formato % args}")

    def do_GET(self):
        url = urlparse(self.path)

        if url.path == "/api/trivias":
            parametros = parse_qs(url.query)
            estado = parametros.get("estado", ["validacion"])[0]
            tema = parametros.get("tema", ["todos"])[0]
            with LOCK:
                resultados = cargar_resultados()

            trivias = []
            for indice, trivia in enumerate(resultados):
                if not isinstance(trivia, dict):
                    continue
                estado_actual = trivia.get("estado", "sin_estado")
                es_aprobada = estado_actual in {
                    "aprobada", "aprobada_automaticamente"
                }
                if estado == "validacion":
                    coincide = estado_actual in {"aprobada_automaticamente", "a_revision"}
                else:
                    coincide = (
                        estado == "todos"
                        or estado_actual == estado
                        or (estado == "aprobada" and es_aprobada)
                    )
                coincide_tema = tema == "todos" or trivia.get("tema", "sin_definir") == tema
                if coincide and coincide_tema:
                    trivias.append({"id": indice, **trivia})

            respuesta_json(self, {"trivias": trivias})
            return

        if url.path == "/":
            self.servir_archivo(WEB / "index.html", "text/html; charset=utf-8")
            return

        if url.path.startswith("/static/"):
            nombre = url.path.removeprefix("/static/")
            mime = {
                "app.js": "text/javascript; charset=utf-8",
                "styles.css": "text/css; charset=utf-8",
            }.get(nombre)
            if mime:
                self.servir_archivo(WEB / nombre, mime)
                return

        respuesta_json(self, {"error": "No encontrado"}, 404)

    def do_PATCH(self):
        url = urlparse(self.path)
        prefijo = "/api/trivias/"
        if not url.path.startswith(prefijo):
            respuesta_json(self, {"error": "No encontrado"}, 404)
            return

        try:
            indice = int(url.path.removeprefix(prefijo))
            largo = int(self.headers.get("Content-Length", "0"))
            cuerpo = json.loads(self.rfile.read(largo))
            nuevo_estado = cuerpo.get("estado")
            nueva_dificultad = cuerpo.get("dificultad")
            nuevo_tema = cuerpo.get("tema")
            nuevo_subtema = cuerpo.get("subtema")
        except (ValueError, json.JSONDecodeError, TypeError):
            respuesta_json(self, {"error": "Solicitud inválida"}, 400)
            return

        estados_validos = {"aprobada", "a_revision", "eliminada"}
        dificultades_validas = {"facil", "media", "dificil"}
        temas_validos = {
            "deportes", "olavarria_zona", "argentina",
            "argentinos_mundo", "cultura_geografia",
        }
        if nuevo_estado is not None and nuevo_estado not in estados_validos:
            respuesta_json(self, {"error": "Estado inválido"}, 400)
            return
        if nueva_dificultad is not None and nueva_dificultad not in dificultades_validas:
            respuesta_json(self, {"error": "Dificultad inválida"}, 400)
            return
        if nuevo_tema is not None and nuevo_tema not in temas_validos:
            respuesta_json(self, {"error": "Tema inválido"}, 400)
            return
        if nuevo_subtema is not None and (not isinstance(nuevo_subtema, str) or not nuevo_subtema.strip()):
            respuesta_json(self, {"error": "Subtema inválido"}, 400)
            return
        if all(valor is None for valor in (nuevo_estado, nueva_dificultad, nuevo_tema, nuevo_subtema)):
            respuesta_json(self, {"error": "No hay cambios"}, 400)
            return

        with LOCK:
            resultados = cargar_resultados()
            if indice < 0 or indice >= len(resultados):
                respuesta_json(self, {"error": "Trivia no encontrada"}, 404)
                return
            if not isinstance(resultados[indice], dict):
                respuesta_json(self, {"error": "Registro inválido"}, 400)
                return

            if nuevo_estado is not None:
                resultados[indice]["estado"] = nuevo_estado
            if nueva_dificultad is not None:
                resultados[indice]["dificultad"] = nueva_dificultad
            if nuevo_tema is not None:
                resultados[indice]["tema"] = nuevo_tema
            if nuevo_subtema is not None:
                resultados[indice]["subtema"] = nuevo_subtema.strip()
            resultados[indice]["revisado_en"] = datetime.now(
                timezone.utc
            ).isoformat()
            guardar_resultados(resultados)
            trivia = {"id": indice, **resultados[indice]}

        respuesta_json(self, {"trivia": trivia})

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


if __name__ == "__main__":
    servidor = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Panel de trivias: http://{HOST}:{PORT}")
    print("Presioná Ctrl+C para detenerlo.")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nPanel detenido.")
    finally:
        servidor.server_close()
