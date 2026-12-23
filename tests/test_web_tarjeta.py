"""Prueba la tarjeta de web/app.js con Node (sin navegador)."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parent.parent / "web" / "app.js"

# DOM mínimo: alcanza para cargar app.js y llamar a sus funciones.
ARNES = """
const vm = require("vm"), fs = require("fs");
const nodo = () => ({ addEventListener() {}, classList: { toggle() {}, add() {}, remove() {} }, dataset: {} });
const contexto = {
  document: { querySelector: nodo, querySelectorAll: () => [] },
  fetch: () => new Promise(() => {}), URLSearchParams, window: {}, console,
};
vm.createContext(contexto);
vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), contexto);
contexto.trivia = JSON.parse(process.argv[3]);
process.stdout.write(vm.runInContext(process.argv[4], contexto));
"""


def ejecutar(tmp_path, trivia, expresion="card(trivia)"):
    if not shutil.which("node"):
        pytest.skip("Node no está instalado")
    arnes = tmp_path / "arnes.js"
    arnes.write_text(ARNES, encoding="utf-8")
    res = subprocess.run(
        ["node", str(arnes), str(APP), json.dumps(trivia), expresion],
        capture_output=True, text=True, encoding="utf-8", timeout=30,
    )
    assert res.returncode == 0, res.stderr
    return res.stdout


TRIVIA = {
    "id": "t1", "origen": "agente", "estado": "a_revision", "pregunta": "¿Año?",
    # Mismo formato que guarda la base: la marca se llama `correcta`.
    "opciones": [{"texto": "1910", "correcta": False}, {"texto": "1920", "correcta": True},
                 {"texto": "1930", "correcta": False}, {"texto": "1940", "correcta": False}],
}


def test_la_tarjeta_marca_solo_la_opcion_correcta(tmp_path):
    html = ejecutar(tmp_path, TRIVIA)
    assert html.count("<b>Correcta</b>") == 1
    assert '<li class="option correct">1920<b>Correcta</b></li>' in html
