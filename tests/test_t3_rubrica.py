"""Tests de T3: spike controlado de RubricMiddleware con modelos falsos."""

from unittest.mock import MagicMock

from deepagents.middleware import RubricMiddleware
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from agente import config, revisor, rubrica
from almacen import db


class ModeloFalso(BaseChatModel):
    """ChatModel mínimo para probar RubricMiddleware sin red."""

    respuestas: list

    @property
    def _llm_type(self):
        return "falso"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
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
