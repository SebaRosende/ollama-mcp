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


def _separar_opciones(opciones, correcta_idx):
    """Devuelve (texto_correcta, lista_textos_distractores)."""
    if not isinstance(opciones, list) or not opciones:
        return "", []
    idx = correcta_idx if isinstance(correcta_idx, int) and 0 <= correcta_idx < len(opciones) else None
    if idx is None:
        for i, op in enumerate(opciones):
            if isinstance(op, dict) and op.get("correcta") is True:
                idx = i
                break
    correcta = ""
    distractores = []
    for i, op in enumerate(opciones):
        texto = op.get("texto", "") if isinstance(op, dict) else str(op or "")
        if i == idx:
            correcta = str(texto or "")
        else:
            distractores.append(str(texto or ""))
    return correcta, distractores


def clasificar_tipo_respuesta(texto):
    """Clasifica la respuesta correcta en fecha, numero, nombre u otro."""
    t = str(texto or "").strip()
    if not t:
        return "otro"
    if re.fullmatch(r"(1[89]\d{2}|20\d{2})", t) or re.search(
        r"\b\d{1,2}\s+de\s+[a-záéíóúñ]+\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b", t.lower()
    ):
        return "fecha"
    if re.fullmatch(r"[\d.,]+(\s*[%°a-zA-Záéíóúñ]+)?", t):
        return "numero"
    palabras = [p for p in re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+", t) if len(p) > 2]
    if palabras and sum(1 for p in palabras if p[0].isupper()) >= max(1, len(palabras) // 2 + len(palabras) % 2):
        return "nombre"
    return "otro"


def extraer_features(trivia, incluir_revisor=True):
    """Devuelve solo rasgos reproducibles, sin llamar a un LLM.

    Excluye explícitamente `estado` y `origen`.
    """
    pregunta = trivia.get("pregunta", "")
    evidencia = trivia.get("evidencia", "")
    explicacion = trivia.get("explicacion", "")
    opciones = trivia.get("opciones") or []
    correcta_idx = trivia.get("correcta_idx", -1)
    codigo = trivia.get("veredicto_codigo") or {}
    revisor = trivia.get("veredicto_revisor") or {}
    articulo = trivia.get("articulo_texto", "")

    correcta_txt, distractores_txt = _separar_opciones(opciones, correcta_idx)
    long_corr = _longitud(correcta_txt)
    long_dist = (
        sum(_longitud(d) for d in distractores_txt) / len(distractores_txt)
        if distractores_txt else 0.0
    )

    rasgos = {
        "pregunta_chars": _longitud(pregunta),
        "pregunta_words": _palabras(pregunta),
        "evidencia_chars": _longitud(evidencia),
        "evidencia_words": _palabras(evidencia),
        "explicacion_chars": _longitud(explicacion),
        "articulo_chars": _longitud(articulo),
        "solapamiento_pregunta_evidencia": _jaccard(pregunta, evidencia),
        "similitud_distractores": _similitud_distractores(opciones),
        "cantidad_opciones": len(opciones),
        "correcta_idx": correcta_idx,
        "longitud_correcta_chars": long_corr,
        "longitud_distractores_media": long_dist,
        "ratio_longitud_correcta_distractores": long_corr / long_dist if long_dist > 0 else 0.0,
        "tipo_respuesta": clasificar_tipo_respuesta(correcta_txt),
        "codigo_pasa": int(bool(codigo.get("estructura") and codigo.get("evidencia"))),
        "codigo_sin_duplicado": int(bool(codigo.get("duplicado"))),
        "deporte": trivia.get("deporte") or "desconocido",
    }
    if incluir_revisor:
        rasgos.update({
            "revisor_presente": int(bool(revisor)),
            "revisor_sustenta": int(bool(revisor.get("sustenta_respuesta"))),
            "revisor_unica_correcta": int(bool(revisor.get("unica_correcta"))),
        })
    return rasgos
