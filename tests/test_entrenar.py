"""Tests con datos sintéticos pequeños para clasificador/entrenar.py."""

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("sklearn")

from almacen import db
from clasificador import entrenar


def _poblar_base_sintetica(ruta_db):
    conn = db.conectar(ruta_db)
    try:
        # 6 artículos (grupos), 2 trivias por artículo: 12 totales, 4 "No publicar".
        for i in range(6):
            for j in range(2):
                tid = f"t-{i}-{j}"
                es_no_pub = i < 2  # 2 artículos completos negativos (4 negativos)
                db.guardar_trivia(
                    conn,
                    {
                        "id": tid,
                        "origen": "agente",
                        "titulo": f"Articulo {i}",
                        "archivo": f"art_{i}.json",
                        "deporte": "fútbol" if i % 2 == 0 else "básquet",
                        "pregunta": (
                            f"¿Qué pregunta ambigua {i} {j}?" if es_no_pub
                            else f"¿Quién ganó el torneo oficial {i} {j}?"
                        ),
                        "opciones": [
                            {"texto": "1995", "correcta": True},
                            {"texto": "1996", "correcta": False},
                            {"texto": "1997", "correcta": False},
                            {"texto": "1998", "correcta": False},
                        ],
                        "correcta_idx": 0,
                        "evidencia": "En 1995 se jugó el torneo oficial." if not es_no_pub else "Texto breve.",
                        "explicacion": "Según la evidencia citada.",
                        "veredicto_codigo": {"estructura": True, "evidencia": True, "duplicado": True},
                        "veredicto_revisor": {
                            "sustenta_respuesta": not es_no_pub,
                            "unica_correcta": not es_no_pub,
                        } if i != 5 else None,
                        "estado": "a_revision" if not es_no_pub else "rechazada",
                    },
                )
                db.guardar_etiqueta(
                    conn,
                    tid,
                    publicable=not es_no_pub,
                    motivo="ambigua" if es_no_pub else None,
                    ronda="principal",
                )
    finally:
        conn.close()


def test_cargar_dataset_codifica_y_excluye_fugas(tmp_path):
    ruta_db = tmp_path / "trivias.db"
    _poblar_base_sintetica(ruta_db)

    filas, y, grupos = entrenar.cargar_dataset(ruta_db, solo_agente=True, incluir_revisor=True)

    assert len(filas) == 12
    assert int(y.sum()) == 4
    assert len(set(grupos)) == 6
    assert all("estado" not in f and "origen" not in f for f in filas)


def test_evaluar_variante_bootstrap_sobre_trivias_unicas(tmp_path, monkeypatch):
    ruta_db = tmp_path / "trivias.db"
    _poblar_base_sintetica(ruta_db)

    filas, y, grupos = entrenar.cargar_dataset(ruta_db, solo_agente=True, incluir_revisor=True)

    tamanios_bootstrap = []
    original = entrenar._metricas_y_bootstrap

    def _spy(y_true, y_pred, y_score, n_bootstrap=500, seed=42):
        tamanios_bootstrap.append(len(y_true))
        return original(y_true, y_pred, y_score, n_bootstrap=n_bootstrap, seed=seed)

    monkeypatch.setattr(entrenar, "_metricas_y_bootstrap", _spy)

    res = entrenar.evaluar_variante(
        filas, y, grupos, incluir_revisor=True, repeticiones=3, n_bootstrap=20, seed=7
    )

    assert res["n"] == 12
    assert res["n_neg"] == 4
    assert res["exploratorio"] is True
    assert res["revisor_con_veredicto"] == 10
    assert "mayoritaria" in res["modelos"]
    assert "revisor_llm" in res["modelos"]
    assert "regresion_logistica" in res["modelos"]
    assert "arbol_decision" in res["modelos"]
    # Cada modelo debe evaluarse sobre las n trivias únicas (<= 12), no n * repeticiones (36).
    assert tamanios_bootstrap
    assert all(t <= 12 for t in tamanios_bootstrap)


def test_a_markdown_incluye_nota_revisor_y_exploratorio():
    res = {
        "n": 12,
        "n_neg": 4,
        "n_grupos": 6,
        "n_splits": 4,
        "repeticiones": 3,
        "revisor_con_veredicto": 10,
        "exploratorio": True,
        "modelos": {
            "mayoritaria": {
                "f1": 0.0,
                "f1_ic": (0.0, 0.0),
                "pr_auc": 0.333,
                "pr_auc_ic": (0.2, 0.5),
            }
        },
    }
    md = entrenar.a_markdown([("Brazo agente — con revisor", res)])
    assert "exploratorio" in md
    assert "Revisor LLM con veredicto presente: **10/12**" in md
    assert "No publicar = 1" in md
