"""Exporta las preguntas y sirve el juego en esta computadora: python -m juego"""

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from juego.exportar import exportar


class Servidor(SimpleHTTPRequestHandler):
    # Windows puede tener .js registrado como text/plain.
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                      ".js": "text/javascript", ".woff2": "font/woff2"}

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *_):
        pass


def main():
    parser = argparse.ArgumentParser(description="Juego de trivia deportiva")
    parser.add_argument("--puerto", type=int, default=8010)
    puerto = parser.parse_args().puerto
    _, preguntas, _ = exportar()
    servidor = ThreadingHTTPServer(("127.0.0.1", puerto), partial(Servidor, directory=str(Path(__file__).parent)))
    print(f"{len(preguntas)} preguntas. Abrir http://127.0.0.1:{puerto} (Ctrl+C para cortar)", flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
