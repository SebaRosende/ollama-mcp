"""Rasgos deterministas para predecir si una trivia es publicable."""

import re


def _tokens(texto):
    return set(re.findall(r"[\wáéíóúüñ]+", str(texto or "").lower()))


def _longitud(texto):
    return len(str(texto or ""))


def _palabras(texto):
    return len(re.findall(r"[\wáéíóúüñ]+", str(texto or "").lower()))


def _jaccard(a, b):
    izquierda, derecha = _tokens(a), _tokens(b)
    union = izquierda | derecha
    return len(izquierda & derecha) / len(union) if union else 0.0


def _similitud_distractores(opciones):
    textos = [o.get("texto", "") for o in opciones if isinstance(o, dict)]
    valores = [_jaccard(a, b) for i, a in enumerate(textos) for b in textos[i + 1:]]
    return max(valores, default=0.0)


def extraer_features(trivia):
    """Devuelve solo rasgos reproducibles, sin llamar a un LLM."""
    pregunta = trivia.get("pregunta", "")
    evidencia = trivia.get("evidencia", "")
    explicacion = trivia.get("explicacion", "")
    opciones = trivia.get("opciones") or []
    codigo = trivia.get("veredicto_codigo") or {}
    revisor = trivia.get("veredicto_revisor") or {}
    articulo = trivia.get("articulo_texto", "")
    return {
        "pregunta_chars": _longitud(pregunta),
        "pregunta_words": _palabras(pregunta),
        "evidencia_chars": _longitud(evidencia),
        "evidencia_words": _palabras(evidencia),
        "explicacion_chars": _longitud(explicacion),
        "articulo_chars": _longitud(articulo),
        "solapamiento_pregunta_evidencia": _jaccard(pregunta, evidencia),
        "similitud_distractores": _similitud_distractores(opciones),
        "cantidad_opciones": len(opciones),
        "correcta_idx": trivia.get("correcta_idx", -1),
        "codigo_pasa": int(bool(codigo.get("estructura") and codigo.get("evidencia"))),
        "codigo_sin_duplicado": int(bool(codigo.get("duplicado"))),
        "revisor_presente": int(bool(revisor)),
        "revisor_sustenta": int(bool(revisor.get("sustenta_respuesta"))),
        "revisor_unica_correcta": int(bool(revisor.get("unica_correcta"))),
        "deporte": trivia.get("deporte") or "desconocido",
    }
