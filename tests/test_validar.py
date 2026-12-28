import copy

import pytest

from validar import (
    normalizar_evidencia, validar_enunciado, validar_estructura, validar_evidencia, validar_trivia,
)

ARTICULO = (
    "El club fue fundado el 12 de marzo de 1920 en Olavarría.\n"
    "Su estadio, llamado «El Fortín», tiene capacidad para 5000 personas — "
    "según datos de 2010."
)

TRIVIA = {
    "categoria": "deporte",
    "tema": "deportes",
    "subtema": "fútbol",
    "dificultad": "media",
    "pregunta": "¿En qué año se fundó el club?",
    "opciones": [
        {"texto": "1920", "correcta": True},
        {"texto": "1918", "correcta": False},
        {"texto": "1925", "correcta": False},
        {"texto": "1930", "correcta": False},
    ],
    "explicacion": "El club se fundó en 1920.",
    "evidencia": "fue fundado el 12 de marzo de 1920",
}


def trivia(**cambios):
    t = copy.deepcopy(TRIVIA)
    t.update(cambios)
    return t


def test_trivia_valida_pasa_todo():
    v = validar_trivia(trivia(), ARTICULO)
    assert v == {
        "estructura": True,
        "errores_estructura": [],
        "evidencia_exacta": True,
        "evidencia": True,
        "enunciado": True,
        "errores_enunciado": [],
    }


@pytest.mark.parametrize("opciones, error", [
    (TRIVIA["opciones"][:3], "no hay exactamente 4 opciones"),
    ([{"texto": "1920", "correcta": True}] * 4, "las opciones no son únicas"),
    (
        [{"texto": t, "correcta": True} for t in ("a", "b", "c", "d")],
        "hay 4 opciones correctas (debe haber 1)",
    ),
    (
        [{"texto": t, "correcta": False} for t in ("a", "b", "c", "d")],
        "hay 0 opciones correctas (debe haber 1)",
    ),
    (
        [{"texto": "a", "correcta": "true"}] + TRIVIA["opciones"][1:],
        "hay opciones sin texto o sin 'correcta' booleano",
    ),
    (
        [{"texto": "  ", "correcta": True}] + TRIVIA["opciones"][1:],
        "hay opciones sin texto o sin 'correcta' booleano",
    ),
])
def test_errores_de_opciones(opciones, error):
    assert error in validar_estructura(trivia(opciones=opciones))


def test_opciones_que_difieren_solo_en_mayusculas_o_espacios_son_iguales():
    opciones = [
        {"texto": "Boca Juniors", "correcta": True},
        {"texto": "boca  juniors", "correcta": False},
        {"texto": "River", "correcta": False},
        {"texto": "Racing", "correcta": False},
    ]
    assert "las opciones no son únicas" in validar_estructura(trivia(opciones=opciones))


@pytest.mark.parametrize("campo, valor, error", [
    ("pregunta", "", "falta pregunta"),
    ("evidencia", None, "falta evidencia"),
    ("dificultad", "muy dificil", "dificultad fuera de facil|media|dificil"),
    ("tema", "cultura_geografia", "tema fuera de la clasificación permitida"),
    ("subtema", " ", "falta subtema"),
])
def test_errores_de_campos(campo, valor, error):
    assert error in validar_estructura(trivia(**{campo: valor}))


def test_respuesta_de_error_del_generador():
    errores = validar_estructura({"error": "No se encontró un dato confiable"})
    assert any("el generador devolvió error" in e for e in errores)


def test_no_objeto():
    assert validar_estructura(["no", "es", "dict"]) == ["la trivia no es un objeto"]


def test_evidencia_con_comillas_y_guiones_distintos_pasa_normalizada():
    evidencia = 'llamado "El Fortín", tiene capacidad para 5000 personas - según'
    v = validar_evidencia(evidencia, ARTICULO)
    assert v == {"exacta": False, "normalizada": True}


def test_evidencia_con_saltos_de_linea_y_espacios_pasa_normalizada():
    evidencia = "en   Olavarría. Su estadio"
    assert validar_evidencia(evidencia, ARTICULO)["normalizada"] is True


def test_parafrasis_no_pasa():
    v = validar_evidencia("el club se fundó en 1920", ARTICULO)
    assert v == {"exacta": False, "normalizada": False}


def test_cambio_de_mayusculas_no_se_tolera():
    assert validar_evidencia("FUE FUNDADO el 12 de marzo", ARTICULO)["normalizada"] is False


def test_evidencia_vacia():
    assert validar_evidencia("   ", ARTICULO) == {"exacta": False, "normalizada": False}


def test_normalizar_evidencia():
    assert normalizar_evidencia(" “Hola”\n–  mundo ") == '"Hola" - mundo'


def con_pregunta(pregunta, correcta, *resto):
    opciones = [{"texto": correcta, "correcta": True}] + [{"texto": t, "correcta": False} for t in resto]
    return {"pregunta": pregunta, "opciones": opciones}


@pytest.mark.parametrize("pregunta,correcta", [
    ("¿Qué ciudad superó a Roma para ser sede de los Juegos de Atenas 2004?", "Atenas"),
    ("¿Qué modalidad de snowboard se practica en un medio tubo?", "Mediotubo"),
    ("¿Qué nombre recibe el bloqueo mental ante una agresión?", "Bloqueo mental"),
    ("Según el artículo, ¿qué superficie predomina?", "Polvo de ladrillo"),
])
def test_enunciado_que_regala_la_respuesta_o_remite_al_articulo(pregunta, correcta):
    assert validar_enunciado(con_pregunta(pregunta, correcta, "Uno", "Dos", "Tres"))


@pytest.mark.parametrize("pregunta,correcta,resto", [
    ("¿Cuántos puntos vale un try en el rugby?", "Cinco puntos", ["Dos puntos", "Tres puntos", "Siete puntos"]),
    ("¿Qué tabla de kitesurf es bidireccional?", "Tabla TwinTip", ["Tabla de race", "Tabla de surf", "Tabla foil"]),
    ("¿Cuál es más larga, la espada o el sable?", "Espada", ["Sable", "Espada", "Sable"]),
])
def test_enunciado_sin_problemas(pregunta, correcta, resto):
    assert validar_enunciado(con_pregunta(pregunta, correcta, *resto)) == []
