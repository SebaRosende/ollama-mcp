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


def crear_revisor(proveedor=None):
    """Crea el revisor configurado usando explícitamente su clave."""
    return config.modelo_revisor(proveedor).with_structured_output(
        VeredictoRevisor, method="json_schema"
    )


def revisar_trivia(trivia, articulo):
    """Revisa una trivia y devuelve un dict serializable."""
    veredicto, _, _ = revisar_trivia_con_metadatos(trivia, articulo)
    return veredicto


def revisar_trivia_con_metadatos(trivia, articulo):
    """Revisa con fallback y devuelve veredicto, proveedor y modelo usados."""
    mensaje = PROMPT_REVISOR.format(
        articulo=articulo.get("texto", ""),
        pregunta=trivia.get("pregunta", ""),
        opciones=trivia.get("opciones", []),
        correcta_idx=trivia.get("correcta_idx"),
        evidencia=trivia.get("evidencia", ""),
        explicacion=trivia.get("explicacion", ""),
    )
    proveedores = tuple(dict.fromkeys((config.PROVEEDOR_REV, "groq")))
    ultimo_error = None
    for proveedor in proveedores:
        try:
            resultado = crear_revisor(proveedor).invoke(mensaje)
            modelo = (
                config.MODELO_REV
                if proveedor == "openrouter"
                else config.MODELO_REV_RESPALDO
            )
            return resultado.model_dump(), proveedor, modelo
        except Exception as error:
            ultimo_error = error
    raise RuntimeError("fallaron todos los proveedores del revisor") from ultimo_error
