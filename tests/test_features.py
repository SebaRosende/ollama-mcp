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
