"""Recolecta fuentes y genera trivias hasta alcanzar el objetivo configurado."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
RESULTADOS = ROOT / "datos" / "resultados_trivia.json"
OBJETIVO = int(os.getenv("TRIVIA_OBJETIVO", "200"))
TANDA = int(os.getenv("TRIVIA_TANDA", "20"))
PAUSA_REINTENTO = int(os.getenv("TRIVIA_PAUSA_REINTENTO", "300"))


def contar_resultados():
    if not RESULTADOS.exists():
        return 0
    try:
        datos = json.loads(RESULTADOS.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return 0
    return sum(
        isinstance(registro, dict)
        and registro.get("pregunta")
        and registro.get("estado") != "eliminada"
        for registro in datos
    )


def ejecutar(comando, entorno=None):
    print(f"\n>>> {' '.join(comando)}", flush=True)
    resultado = subprocess.run(comando, cwd=ROOT, env=entorno)
    print(f"<<< terminó con código {resultado.returncode}", flush=True)
    return resultado.returncode


def main():
    python = sys.executable
    print(f"Objetivo: {OBJETIVO} preguntas", flush=True)

    ejecutar([python, str(ROOT / "scripts" / "recolector.py")])

    sin_progreso = 0
    while contar_resultados() < OBJETIVO:
        antes = contar_resultados()
        entorno = os.environ.copy()
        faltantes = OBJETIVO - antes
        entorno["TRIVIA_MAX_ARTICULOS"] = str(min(TANDA, max(1, faltantes)))
        entorno["TRIVIA_ESPERA"] = "60"
        ejecutar([python, str(ROOT / "scripts" / "generar_lote.py")], entorno)
        despues = contar_resultados()
        print(f"Progreso: {despues}/{OBJETIVO}", flush=True)

        if despues <= antes:
            sin_progreso += 1
            print(
                f"Sin progreso ({sin_progreso}). Reintento en {PAUSA_REINTENTO}s.",
                flush=True,
            )
            time.sleep(PAUSA_REINTENTO)
        else:
            sin_progreso = 0

    print("Objetivo alcanzado.", flush=True)


if __name__ == "__main__":
    main()
