"""Tests de T3: spike controlado de RubricMiddleware con modelos falsos."""

import json
from unittest.mock import MagicMock

import pytest
from deepagents.middleware import RubricMiddleware
from langchain.agents import create_agent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from agente import config, revisor, rubrica
from agente.tools import crear_tools
from almacen import db


class ModeloFalso(BaseChatModel):
    """ChatModel mínimo para probar RubricMiddleware sin red."""

    respuestas: list
    recibido: list = []

    @property
    def _llm_type(self):
        return "falso"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.recibido.append("\n".join(str(m.content) for m in messages))
        item = self.respuestas.pop(0)
        return ChatResult(generations=[ChatGeneration(message=item)])

    def bind_tools(self, tools, **kwargs):
        return self


def test_proveedor_evaluador_distinto():
    assert config.proveedor_evaluador_distinto("gemini") == config.PROVEEDOR_REV
    assert config.proveedor_evaluador_distinto("openrouter") == "groq"
    assert config.proveedor_evaluador_distinto("groq") == "openrouter"


def test_crear_middleware_rubrica_usa_proveedor_distinto():
    modelo_falso = ModeloFalso(respuestas=[])
    mw, prov, _ = rubrica.crear_middleware_rubrica(
        proveedor_gen="openrouter", max_iterations=2, model=modelo_falso
    )
    assert isinstance(mw, RubricMiddleware)
    assert prov == "groq"
    assert mw.max_iterations == 2


def test_rubric_middleware_satisfied_y_needs_revision():
    juez_satisfied = ModeloFalso(respuestas=[
        AIMessage(content='{"result": "satisfied", "explanation": "Evidencia y única correcta OK.", '
                          '"criteria": [{"criterion": "evidencia", "passed": true, "reasoning": "ok"}, '
                          '{"criterion": "unica", "passed": true, "reasoning": "ok"}]}')
    ])
    mw_ok = RubricMiddleware(model=juez_satisfied, max_iterations=2)
    evaluacion_ok = {
        "result": "satisfied",
        "explanation": "Evidencia y única correcta OK.",
        "criteria": [{"passed": True}, {"passed": True}],
        "unverified": False,
    }
    veredicto_ok = rubrica.veredicto_desde_evaluacion(evaluacion_ok)
    assert veredicto_ok["sustenta_respuesta"] is True
    assert veredicto_ok["unica_correcta"] is True
    assert mw_ok.max_iterations == 2

    evaluacion_rev = {
        "result": "needs_revision",
        "explanation": "Hay dos opciones verdaderas.",
        "criteria": [{"passed": True}, {"passed": False}],
        "unverified": False,
    }
    veredicto_rev = rubrica.veredicto_desde_evaluacion(evaluacion_rev)
    assert veredicto_rev["sustenta_respuesta"] is True
    assert veredicto_rev["unica_correcta"] is False
    assert "dos opciones" in veredicto_rev["motivo"]

    evaluacion_tope = {
        "result": "max_iterations_reached",
        "explanation": "Se alcanzó el tope de iteraciones.",
        "criteria": [{"passed": False}, {"passed": True}],
        "unverified": True,
    }
    veredicto_tope = rubrica.veredicto_desde_evaluacion(evaluacion_tope)
    assert veredicto_tope["sustenta_respuesta"] is False
    assert veredicto_tope["rubrica_resultado"] == "max_iterations_reached"


def test_persistir_evaluacion_y_respaldo_en_sqlite(tmp_path, monkeypatch):
    conn = db.conectar(tmp_path / "trivias.db")
    db.guardar_trivia(conn, {
        "id": "t-ok", "origen": "agente", "estado": "pendiente",
        "archivo": "Art__rev1.json", "proveedor_gen": "gemini", "modelo_gen": "g",
    })
    db.guardar_trivia(conn, {
        "id": "t-err", "origen": "agente", "estado": "pendiente",
        "archivo": "Art__rev1.json", "proveedor_gen": "gemini", "modelo_gen": "g",
    })

    evaluacion = {
        "result": "satisfied",
        "explanation": "Cumple ambos criterios.",
        "criteria": [{"passed": True}, {"passed": True}],
        "unverified": False,
    }
    rubrica.persistir_evaluacion(conn, "t-ok", evaluacion, "openrouter", "m-rev")
    fila_ok = db.obtener_trivia(conn, "t-ok")
    assert fila_ok["estado"] == "a_revision"
    assert fila_ok["proveedor_rev"] == "openrouter"
    assert fila_ok["mismo_proveedor"] is False

    # Si el juez devuelve grader_error, cae al fallback de revisor.py
    monkeypatch.setattr(
        revisor, "revisar_trivia_con_metadatos",
        lambda t, a: (
            {
                "sustenta_respuesta": False,
                "unica_correcta": True,
                "ambiguedad": None,
                "dificultad_sugerida": "media",
                "motivo": "Fallback: no sustenta.",
            },
            "groq",
            "llama-3.3-70b-versatile",
        ),
    )
    rubrica.persistir_evaluacion(
        conn, "t-err", {"result": "grader_error", "explanation": "timeout"},
        "openrouter", "m-rev", leer_fn=MagicMock(return_value={"texto": "algo"}),
    )
    fila_err = db.obtener_trivia(conn, "t-err")
    assert fila_err["estado"] == "rechazada"
    assert fila_err["proveedor_rev"] == "groq"
    assert fila_err["motivo_rechazo"] == "Fallback: no sustenta."


def _veredicto_del_juez(pasa):
    criterios = [{"name": "evidencia", "passed": True}, {"name": "unica", "passed": pasa}]
    if not pasa:
        criterios[1]["gap"] = "Hay dos correctas."
    return AIMessage(
        content="",
        tool_calls=[{"name": "GraderResponse", "id": "g1", "args": {
            "result": "satisfied" if pasa else "needs_revision",
            "explanation": "Cumple." if pasa else "Hay dos correctas.",
            "criteria": criterios,
        }}],
        response_metadata={"model_name": "juez-que-respondio"},
    )


def _correr_con_rubrica(tmp_path, monkeypatch, pasa, temas, juez):
    monkeypatch.setattr(config, "ARTICULOS", tmp_path)
    (tmp_path / "Art__rev1.json").write_text(
        json.dumps({"texto": "Antes. Dato de la evidencia. Después."}), encoding="utf-8")
    ruta = tmp_path / "trivias.db"
    conn = db.conectar(ruta)
    db.importar_temas(conn, config.ROOT / "datos" / "temas.csv")
    db.registrar_temas_lote(conn, "lote-r", list(range(1, temas + 1)))
    db.guardar_trivia(conn, {
        "id": "t-1", "origen": "agente", "lote_id": "lote-r", "estado": "pendiente",
        "archivo": "Art__rev1.json", "proveedor_gen": "gemini", "modelo_gen": "g",
        "pregunta": "¿Pregunta a juzgar?", "evidencia": "Dato de la evidencia.",
    })
    juez.respuestas.append(_veredicto_del_juez(pasa))
    mw, _, _ = rubrica.crear_middleware_rubrica(
        proveedor_gen="gemini", proveedor_rev="openrouter", max_iterations=1,
        model=juez,
        ruta_db=ruta, lote_id="lote-r",
    )
    agente = create_agent(ModeloFalso(respuestas=[AIMessage(content="Listo.")]), middleware=[mw])
    agente.invoke({"messages": [("user", "Generá una trivia")], "rubric": rubrica.RUBRICA_TRIVIAS})
    fila = db.obtener_trivia(conn, "t-1")
    conn.close()
    return fila


@pytest.mark.parametrize("pasa, estado", [(True, "a_revision"), (False, "rechazada")])
def test_el_middleware_guarda_veredicto_proveedor_y_modelo(tmp_path, monkeypatch, pasa, estado):
    juez = ModeloFalso(respuestas=[])
    fila = _correr_con_rubrica(tmp_path, monkeypatch, pasa, temas=1, juez=juez)
    # El juez ve la trivia y el artículo, no la conversación del agente.
    assert "¿Pregunta a juzgar?" in juez.recibido[-1] and "Después." in juez.recibido[-1]
    assert "Generá una trivia" not in juez.recibido[-1]
    assert fila["estado"] == estado
    assert fila["proveedor_rev"] == "openrouter"
    assert fila["modelo_rev"] == "juez-que-respondio"
    assert fila["veredicto_revisor"]["unica_correcta"] is pasa


def test_con_varios_temas_no_se_atribuye_el_veredicto(tmp_path, monkeypatch):
    fila = _correr_con_rubrica(
        tmp_path, monkeypatch, pasa=True, temas=2, juez=ModeloFalso(respuestas=[]))
    assert fila["estado"] == "pendiente"
    assert fila["veredicto_revisor"] is None


def test_en_modo_rubrica_el_agente_no_tiene_la_tool_revisora(monkeypatch):
    monkeypatch.setattr(config, "REVISION_MODO", "rubrica")
    assert "revisar_trivia" not in [t.name for t in crear_tools()]
