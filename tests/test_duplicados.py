import json

from duplicados import buscar_duplicado, normalizar_pregunta, preguntas_de, preguntas_guardadas

EXISTENTES = [
    "¿En qué año se fundó el Club Estudiantes de Olavarría?",
    "¿Quién ganó la Liga Nacional de Básquet 2001-02?",
]


def test_normalizar_pregunta():
    assert normalizar_pregunta("¿Qué año?  ¡Olavarría!") == "que ano olavarria"


def test_identica_con_otro_formato_es_duplicada():
    r = buscar_duplicado("¿en que AÑO se fundo el club estudiantes de olavarria", EXISTENTES)
    assert r["duplicada"] is True
    assert r["similitud"] == 1.0
    assert r["contra"] == EXISTENTES[0]


def test_casi_igual_supera_el_umbral():
    r = buscar_duplicado("¿En qué año se fundó el Club Estudiantes de Olavarria?.", EXISTENTES)
    assert r["duplicada"] is True


def test_distinta_no_es_duplicada_e_informa_la_mas_parecida():
    r = buscar_duplicado("¿Qué capacidad tiene el estadio de Racing de Olavarría?", EXISTENTES)
    assert r["duplicada"] is False
    assert 0 < r["similitud"] < 0.9


def test_umbral_configurable():
    pregunta = "¿En qué año se fundó el Club Ferro de Olavarría?"
    assert buscar_duplicado(pregunta, EXISTENTES, umbral=0.99)["duplicada"] is False
    assert buscar_duplicado(pregunta, EXISTENTES, umbral=0.5)["duplicada"] is True


def test_sin_existentes():
    assert buscar_duplicado("¿Algo?", []) == {"duplicada": False, "similitud": 0.0, "contra": None}


def test_preguntas_guardadas_ignora_rechazadas(tmp_path):
    ruta = tmp_path / "trivias.jsonl"
    registros = [
        {"pregunta": "A", "estado": "aprobada"},
        {"pregunta": "B", "estado": "rechazada"},
        {"pregunta": "C", "estado": "a_revision"},
        {"pregunta": "D", "estado": "pendiente"},
        {"pregunta": None, "estado": "aprobada"},
    ]
    ruta.write_text("\n".join(json.dumps(r) for r in registros) + "\n\n", encoding="utf-8")
    assert preguntas_guardadas(ruta) == ["A", "C", "D"]
    assert preguntas_de(registros) == ["A", "C", "D"]
