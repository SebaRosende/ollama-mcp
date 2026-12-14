"""Revisor LLM de una trivia ya validada por código."""

from pydantic import BaseModel, Field

from agente import config


class VeredictoRevisor(BaseModel):
    """Salida estructurada que debe producir el revisor."""

    sustenta_respuesta: bool
    unica_correcta: bool
    ambiguedad: str | None = None
    dificultad_sugerida: str = Field(pattern="^(facil|media|dificil)$")
    motivo: str


PROMPT_REVISOR = """Revisá una trivia deportiva en español.
Decidí si la evidencia textual sustenta la opción marcada como correcta y si
hay exactamente una opción correcta. No inventes información fuera del texto.
La dificultad debe ser facil, media o dificil.
Devolvé solo el objeto con el esquema indicado.

Artículo:
{articulo}

Pregunta: {pregunta}
Opciones: {opciones}
Opción correcta (índice): {correcta_idx}
Evidencia: {evidencia}
Explicación: {explicacion}
"""


def crear_revisor():
    """Crea el revisor OpenAI usando explícitamente la clave de configuración."""
    from langchain_openai import ChatOpenAI

    modelo = ChatOpenAI(
        model=config.MODELO_REV,
        api_key=config.clave("OPENAI_API_KEY"),
        max_retries=config.REINTENTOS_REV,
        timeout=config.TIMEOUT_REV,
        use_responses_api=True,
    )
    return modelo.with_structured_output(VeredictoRevisor, method="json_schema")


def revisar_trivia(trivia, articulo):
    """Revisa una trivia y devuelve un dict serializable."""
    mensaje = PROMPT_REVISOR.format(
        articulo=articulo.get("texto", ""),
        pregunta=trivia.get("pregunta", ""),
        opciones=trivia.get("opciones", []),
        correcta_idx=trivia.get("correcta_idx"),
        evidencia=trivia.get("evidencia", ""),
        explicacion=trivia.get("explicacion", ""),
    )
    resultado = crear_revisor().invoke(mensaje)
    return resultado.model_dump()
