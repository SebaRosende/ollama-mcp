"""Mezcla las opciones de una trivia con una semilla reproducible.

El modelo tiende a poner la correcta en la 2.ª posición (copia el ejemplo del
prompt), así que la posición final se decide siempre acá, después de validar.

    python mezclar.py trivia.json [semilla]
"""

import copy
import json
import random
import sys


def mezclar_opciones(opciones, semilla=None):
    """Devuelve (opciones_mezcladas, correcta_idx, semilla).

    No modifica la lista recibida. Con la misma semilla el orden es el mismo.
    """
    if semilla is None:
        semilla = random.SystemRandom().randrange(2**32)
    mezcladas = copy.deepcopy(list(opciones))
    random.Random(semilla).shuffle(mezcladas)
    indices = [i for i, o in enumerate(mezcladas) if o.get("correcta") is True]
    if len(indices) != 1:
        raise ValueError("Se esperaba exactamente una opción correcta")
    return mezcladas, indices[0], semilla


def mezclar_trivia(trivia, semilla=None):
    """Copia de la trivia con opciones mezcladas, correcta_idx y semilla."""
    opciones, correcta_idx, semilla = mezclar_opciones(trivia["opciones"], semilla)
    resultado = dict(trivia)
    resultado.update(opciones=opciones, correcta_idx=correcta_idx, semilla=semilla)
    return resultado


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit("Uso: python mezclar.py trivia.json [semilla]")
    with open(sys.argv[1], encoding="utf-8") as f:
        trivia = json.load(f)
    semilla = int(sys.argv[2]) if len(sys.argv) == 3 else None
    print(json.dumps(mezclar_trivia(trivia, semilla), ensure_ascii=False, indent=2))
