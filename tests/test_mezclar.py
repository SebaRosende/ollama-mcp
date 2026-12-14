from collections import Counter

import pytest

from mezclar import mezclar_opciones, mezclar_trivia

OPCIONES = [
    {"texto": "a", "correcta": False},
    {"texto": "b", "correcta": True},
    {"texto": "c", "correcta": False},
    {"texto": "d", "correcta": False},
]


def test_misma_semilla_mismo_orden():
    assert mezclar_opciones(OPCIONES, 42) == mezclar_opciones(OPCIONES, 42)


def test_conserva_opciones_y_correcta_idx_apunta_a_la_correcta():
    mezcladas, idx, semilla = mezclar_opciones(OPCIONES, 7)
    assert semilla == 7
    assert sorted(o["texto"] for o in mezcladas) == ["a", "b", "c", "d"]
    assert mezcladas[idx] == {"texto": "b", "correcta": True}


def test_no_modifica_la_entrada():
    original = [dict(o) for o in OPCIONES]
    mezcladas, _, _ = mezclar_opciones(OPCIONES, 1)
    mezcladas[0]["texto"] = "cambiado"
    assert OPCIONES == original


def test_sin_semilla_genera_y_devuelve_una():
    _, _, semilla = mezclar_opciones(OPCIONES)
    assert isinstance(semilla, int)
    assert mezclar_opciones(OPCIONES, semilla)[1] == mezclar_opciones(OPCIONES, semilla)[1]


def test_posicion_aproximadamente_uniforme():
    # Con 4000 semillas cada posición debería rondar 1000 (25 %).
    conteo = Counter(mezclar_opciones(OPCIONES, s)[1] for s in range(4000))
    assert set(conteo) == {0, 1, 2, 3}
    assert all(850 < c < 1150 for c in conteo.values())


def test_rechaza_sin_una_unica_correcta():
    with pytest.raises(ValueError):
        mezclar_opciones([dict(o, correcta=False) for o in OPCIONES], 1)


def test_mezclar_trivia_agrega_campos():
    trivia = {"pregunta": "¿?", "opciones": OPCIONES}
    resultado = mezclar_trivia(trivia, 3)
    assert resultado["semilla"] == 3
    assert resultado["opciones"][resultado["correcta_idx"]]["correcta"] is True
    assert trivia["opciones"] is OPCIONES and "semilla" not in trivia
