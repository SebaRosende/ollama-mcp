from clasificador.features import extraer_features


def test_extraer_features_es_determinista_y_calcula_solapamiento():
    trivia = {
        "pregunta": "¿Qué club ganó el torneo?",
        "evidencia": "El club Azul ganó el torneo.",
        "explicacion": "La evidencia menciona al club Azul.",
        "opciones": [
            {"texto": "Club Azul", "correcta": True},
            {"texto": "Club Rojo", "correcta": False},
            {"texto": "Club Verde", "correcta": False},
            {"texto": "Club Negro", "correcta": False},
        ],
        "correcta_idx": 0,
        "deporte": "fútbol",
        "veredicto_codigo": {"estructura": True, "evidencia": True, "duplicado": True},
    }

    rasgos = extraer_features(trivia)

    assert rasgos["cantidad_opciones"] == 4
    assert rasgos["codigo_pasa"] == 1
    assert rasgos["deporte"] == "fútbol"
    assert 0 < rasgos["solapamiento_pregunta_evidencia"] <= 1
    assert extraer_features(trivia) == rasgos


def test_extraer_features_tolera_campos_ausentes():
    rasgos = extraer_features({})

    assert rasgos["cantidad_opciones"] == 0
    assert rasgos["revisor_presente"] == 0
    assert rasgos["articulo_chars"] == 0
    assert rasgos["tipo_respuesta"] == "otro"
    assert rasgos["ratio_longitud_correcta_distractores"] == 0.0


def test_extraer_features_tipo_respuesta_longitudes_y_sin_revisor():
    trivia = {
        "pregunta": "¿En qué año debutó?",
        "opciones": [
            {"texto": "1985", "correcta": True},
            {"texto": "Mil novecientos ochenta y cuatro", "correcta": False},
        ],
        "correcta_idx": 0,
        "veredicto_revisor": {"sustenta_respuesta": True, "unica_correcta": True},
        "estado": "a_revision",
        "origen": "agente",
    }
    con_rev = extraer_features(trivia, incluir_revisor=True)
    sin_rev = extraer_features(trivia, incluir_revisor=False)

    assert con_rev["tipo_respuesta"] == "fecha"
    assert con_rev["longitud_correcta_chars"] == 4
    assert con_rev["ratio_longitud_correcta_distractores"] < 0.2
    assert "revisor_sustenta" in con_rev
    assert "revisor_sustenta" not in sin_rev
    assert "estado" not in con_rev and "origen" not in con_rev
    assert extraer_features({"opciones": [{"texto": "17359 puntos"}], "correcta_idx": 0})["tipo_respuesta"] == "numero"
    assert extraer_features({"opciones": [{"texto": "Lionel Messi"}], "correcta_idx": 0})["tipo_respuesta"] == "nombre"
