"""Revisor LLM de una trivia ya validada por código."""

import re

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


def modelo_desde_metadatos(mensaje):
    """Extrae el nombre real del modelo desde response_metadata o additional_kwargs."""
    if mensaje is None:
        return None
    meta = getattr(mensaje, "response_metadata", None) or {}
    modelo = meta.get("model_name") or meta.get("model")
    if not modelo:
        extras = getattr(mensaje, "additional_kwargs", None) or {}
        modelo = extras.get("model_name") or extras.get("model")
    if isinstance(modelo, str):
        modelo = modelo.strip()
    return modelo or None


def crear_revisor(proveedor=None):
    """Crea el revisor configurado usando explícitamente su clave."""
    return config.modelo_revisor(proveedor).with_structured_output(
        VeredictoRevisor, method="json_schema", include_raw=True
    )


def revisar_trivia(trivia, articulo):
    """Revisa una trivia y devuelve un dict serializable."""
    veredicto, _, _ = revisar_trivia_con_metadatos(trivia, articulo)
    return veredicto


def revisar_trivia_con_metadatos(trivia, articulo, proveedores=None):
    """Revisa con fallback y devuelve veredicto, proveedor y modelo usados.

    `proveedores` limita a cuáles probar, en orden (por defecto el configurado y Groq).
    """
    mensaje = PROMPT_REVISOR.format(
        articulo=articulo.get("texto", ""),
        pregunta=trivia.get("pregunta", ""),
        opciones=trivia.get("opciones", []),
        correcta_idx=trivia.get("correcta_idx"),
        evidencia=trivia.get("evidencia", ""),
        explicacion=trivia.get("explicacion", ""),
    )
    proveedores = tuple(proveedores or dict.fromkeys((config.PROVEEDOR_REV, "groq")))
    ultimo_error = None
    fallas = []
    for proveedor in proveedores:
        try:
            resultado = crear_revisor(proveedor).invoke(mensaje)
            if isinstance(resultado, dict) and "parsed" in resultado:
                if resultado.get("parsing_error") or resultado.get("parsed") is None:
                    raise resultado.get("parsing_error") or ValueError("respuesta sin estructura")
                veredicto = resultado["parsed"].model_dump()
                modelo = modelo_desde_metadatos(resultado.get("raw")) or "desconocido"
            else:
                veredicto = resultado.model_dump()
                modelo = modelo_desde_metadatos(resultado) or "desconocido"
            return veredicto, proveedor, modelo
        except Exception as error:
            ultimo_error = error
            fallas.append(f"{NOMBRES.get(proveedor, proveedor)}: {describir_error(proveedor, error)}")
    raise ProveedoresAgotados(fallas) from ultimo_error


NOMBRES = {"openrouter": "OpenRouter", "groq": "Groq"}


class ProveedoresAgotados(RuntimeError):
    """Ningún proveedor del revisor respondió; el mensaje explica cada falla."""

    def __init__(self, fallas):
        self.fallas = list(fallas)
        super().__init__("ningún proveedor del revisor respondió. " + "; ".join(self.fallas) + ".")


def describir_error(proveedor, error):
    """Explica en castellano por qué falló un proveedor, sin copiar el mensaje crudo."""
    texto = str(error)
    bajo = texto.lower()
    if "429" in texto or "rate limit" in bajo or "rate_limit" in bajo:
        if "free-models-per-day" in bajo:
            return "se agotó el cupo diario de modelos gratis (se renueva a las 00:00 UTC, 21:00 en Argentina)"
        espera = re.search(r"try again in ((?:\d+(?:\.\d+)?[hms])+)", texto)
        if "per day" in bajo or "rpd" in bajo:
            detalle = f"; reintentar en {espera.group(1)}" if espera else ""
            return f"se alcanzó el límite diario de consultas{detalle}"
        if espera:
            return f"límite de uso alcanzado; reintentar en {espera.group(1)}"
        return "límite de uso alcanzado (429); probá más tarde"
    if "401" in texto or "403" in texto or "api key" in bajo or "unauthorized" in bajo:
        return "la clave fue rechazada (revisar .env)"
    if "timeout" in bajo or "timed out" in bajo:
        return "no respondió a tiempo"
    if "connect" in bajo:
        return "no se pudo conectar"
    return f"error inesperado ({type(error).__name__})"
