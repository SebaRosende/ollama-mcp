from scripts import revisar_trivias

TRIVIAS = [
    {"id": "a", "titulo": "Julián Alvarez", "pregunta": "¿En qué club comenzó?",
     "opciones": [{"texto": "Atalaya y Calchín"}]},
    {"id": "b", "titulo": "Tenis", "pregunta": "¿Cuántos sets?", "opciones": [{"texto": "Tres"}]},
]


def ids(consulta):
    return [t["id"] for t in revisar_trivias.buscar_texto(TRIVIAS, consulta)]


def test_busca_sin_tildes_ni_mayusculas_y_con_todas_las_palabras():
    assert ids("julian ALVAREZ") == ["a"]
    assert ids("calchin club") == ["a"]
    assert ids("julian sets") == []
    assert ids("  ") == ["a", "b"]
