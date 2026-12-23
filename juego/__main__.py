"""Sirve el juego con su ranking en esta computadora: python -m juego

La base propia es datos/juego.db (no se versiona). Con --red se puede entrar desde otros aparatos de la misma red.
"""

import argparse
import json
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from juego import preguntas, reglas

PUBLICO = Path(__file__).parent / "publico"
BASE_JUEGO = preguntas.RAIZ / "datos" / "juego.db"
MAX_CUERPO = 4096


class Servidor(SimpleHTTPRequestHandler):
    # Windows puede tener .js registrado como text/plain.
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".woff2": "font/woff2"}

    def __init__(self, *args, base, fuente, en_red=False, ahora=time.time, **kwargs):
        self.base, self.fuente, self.en_red, self.ahora = base, fuente, en_red, ahora
        super().__init__(*args, directory=str(PUBLICO), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def log_message(self, *_):
        pass

    def _json(self, codigo, datos):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _api(self, metodo):
        url = urlsplit(self.path)
        nombre = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        if not self.en_red and nombre not in {"127.0.0.1", "localhost"}:
            return self._json(403, {"error": "Entrada no permitida."})
        cuerpo = {}
        if metodo == "POST":
            # El tipo JSON obliga a otro sitio a pedir permiso (CORS), que acá nunca se da.
            largo = int(self.headers.get("Content-Length") or 0)
            if largo > MAX_CUERPO or not (self.headers.get("Content-Type") or "").startswith("application/json"):
                return self._json(400, {"error": "Pedido inválido."})
            try:
                cuerpo = json.loads(self.rfile.read(largo) or b"{}")
            except ValueError:
                cuerpo = None
            if not isinstance(cuerpo, dict):
                return self._json(400, {"error": "Pedido inválido."})
        conn = reglas.conectar(self.base)
        try:
            ahora = self.ahora()
            jugador = reglas.jugador_de(conn, self.headers.get("X-Jugador"))
            yo = jugador and jugador["id"]
            ruta = (metodo, url.path)
            if ruta == ("GET", "/api/estado"):
                return self._json(200, {**reglas.estado(conn, jugador, ahora), "prueba": not self.en_red})
            if ruta == ("GET", "/api/ranking"):
                tabla = "semana" if parse_qs(url.query).get("tabla") == ["semana"] else "dia"
                return self._json(200, reglas.ranking(conn, tabla, yo, ahora))
            if ruta == ("POST", "/api/jugador"):
                return self._json(200, {"clave": reglas.crear_jugador(conn, cuerpo.get("apodo"), cuerpo.get("visible"), ahora)})
            if not jugador:
                return self._json(401, {"error": "Elegí un apodo para jugar."})
            if ruta == ("POST", "/api/pregunta"):
                return self._json(200, reglas.pregunta_actual(conn, yo, self.fuente, ahora))
            if ruta == ("POST", "/api/responder"):
                return self._json(200, reglas.responder(
                    conn, yo, cuerpo.get("fecha"), cuerpo.get("i"), cuerpo.get("opcion"), self.fuente, ahora))
            if ruta == ("POST", "/api/fuente"):
                reglas.abrir_fuente(conn, yo, str(cuerpo.get("fecha")), str(cuerpo.get("i")))
                return self._json(200, {})
            if ruta == ("POST", "/api/reiniciar") and not self.en_red:  # en red sería hacer trampa
                reglas.reiniciar_dia(conn, yo, ahora)
                return self._json(200, {})
            if ruta == ("GET", "/api/repaso"):
                return self._json(200, reglas.repaso(conn, yo, self.fuente, ahora))
            return self._json(404, {"error": "No existe."})
        except reglas.Rechazo as e:
            return self._json(409, {"error": str(e)})
        finally:
            conn.close()

    def do_GET(self):
        return self._api("GET") if self.path.startswith("/api/") else super().do_GET()

    def do_POST(self):
        return self._api("POST")

    def list_directory(self, _):
        self.send_error(404)


def crear_servidor(puerto, base=BASE_JUEGO, fuente=preguntas.publicadas, en_red=False, ahora=time.time):
    manejador = partial(Servidor, base=str(base), fuente=fuente, en_red=en_red, ahora=ahora)
    return ThreadingHTTPServer(("0.0.0.0" if en_red else "127.0.0.1", puerto), manejador)


def main():
    parser = argparse.ArgumentParser(description="Juego de trivia deportiva con ranking local")
    parser.add_argument("--puerto", type=int, default=8010)
    parser.add_argument("--red", action="store_true", help="permitir la entrada desde otros aparatos de la misma red")
    args = parser.parse_args()
    servidor = crear_servidor(args.puerto, en_red=args.red)
    print(f"{len(preguntas.publicadas())} preguntas. Abrir http://127.0.0.1:{args.puerto} (Ctrl+C para cortar)", flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
