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


# ------------------------------------------------------ regla "mismo hecho"
from duplicados import buscar_mismo_hecho, mismo_hecho, respuesta_correcta


def t(pregunta, correcta, evidencia, idx=None):
    opciones = [{"texto": correcta, "correcta": True}, {"texto": "Otra", "correcta": False}]
    return {"pregunta": pregunta, "opciones": opciones, "evidencia": evidencia, "correcta_idx": idx}


def test_respuesta_correcta_por_indice_o_por_marca():
    assert respuesta_correcta(t("¿?", "1893", "", idx=0)) == "1893"
    assert respuesta_correcta(t("¿?", "1893", "")) == "1893"
    assert respuesta_correcta({"opciones": []}) is None


def test_parafrasis_con_misma_evidencia_es_mismo_hecho():
    vieja = t("¿En qué año se fundó la AFA?", "1893", "La AFA fue fundada en 1893", idx=0)
    nueva = t("¿Cuándo fue creada la Asociación del Fútbol Argentino?", "1893", "fue fundada en 1893")
    assert mismo_hecho(nueva, vieja) == "misma respuesta y misma evidencia"


def test_pregunta_equivalente_con_otra_evidencia_es_mismo_hecho():
    vieja = t("¿En qué ciudad nació Lionel Messi?", "Rosario", "nació en Rosario, Santa Fe", idx=0)
    nueva = t("¿Cuál es la ciudad natal de Lionel Messi?", "Rosario", "Messi es oriundo de Rosario")
    assert mismo_hecho(nueva, vieja) == "misma respuesta y pregunta equivalente"


def test_misma_respuesta_pero_otro_hecho_no_es_mismo_hecho():
    vieja = t("¿Quién fue el goleador del Mundial 1978?", "Mario Kempes", "Kempes fue el goleador con seis goles", idx=0)
    nueva = t("¿Qué jugador de Rosario Central pasó al Valencia en 1976?", "Mario Kempes", "En 1976 fue transferido al Valencia")
    assert mismo_hecho(nueva, vieja) is None


def test_distinta_respuesta_nunca_es_mismo_hecho():
    vieja = t("¿En qué año se fundó la AFA?", "1893", "fundada en 1893", idx=0)
    nueva = t("¿En qué año se fundó la AFA?", "1891", "fundada en 1893")
    assert mismo_hecho(nueva, vieja) is None
    assert buscar_mismo_hecho(nueva, [vieja]) is None


def test_mismo_dato_de_otra_entidad_no_es_mismo_hecho():
    # Caso real de la base: dos clubes fundados el mismo año.
    vieja = t("¿En qué año se fundó el Club Atlético Boca Juniors?", "1905", "fue fundado el 3 de abril de 1905", idx=0)
    nueva = t("¿En qué año se fundó oficialmente el Club Atlético Independiente?", "1905", "fundado oficialmente el 1 de enero de 1905")
    assert mismo_hecho(nueva, vieja) is None


def test_misma_respuesta_del_mismo_articulo_es_mismo_hecho():
    base = {"opciones": [{"texto": "21 de marzo de 1975", "correcta": True}], "titulo": "Fabricio Oberto"}
    nueva = {**base, "pregunta": "¿Cuándo vino al mundo el pivote?", "evidencia": "una"}
    vieja = {**base, "pregunta": "¿En qué fecha nació Oberto?", "evidencia": "otra distinta del todo"}
    assert mismo_hecho(nueva, vieja) == "misma respuesta y mismo artículo"
