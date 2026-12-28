"""Regenera las tablas de evaluación a partir de la base (datos/trivias.db).

Agrupa por brazo (campo "origen": baseline, agente, ...) y escribe
reportes/tabla_filtros.md.

    python -m evaluacion.evaluar
"""

import math
import random
from collections import Counter, defaultdict

try:
    from evaluacion.comun import REPORTES, ROOT, TRIVIAS_DB  # primero: arma el sys.path
except ImportError:
    from comun import REPORTES, ROOT, TRIVIAS_DB
from almacen import db  # noqa: E402

FILTROS = [
    ("estructura", "Estructura (4 opciones, 1 correcta, campos)"),
    ("evidencia_exacta", "Evidencia literal (regla del baseline)"),
    ("evidencia", "Evidencia normalizada (espacios/comillas/guiones)"),
    ("duplicado", "No duplicada (similitud < 0,90)"),
    ("hecho_nuevo", "Hecho nuevo (no repite otra trivia)"),
    ("revisor", "Revisor LLM"),
]


def wilson(exitos, n, z=1.96):
    """Intervalo de confianza de Wilson al 95 % para una proporción."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = exitos / n
    centro = (p + z * z / (2 * n)) / (1 + z * z / n)
    margen = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centro - margen), min(1.0, centro + margen))


def chi2_uniforme(conteos):
    """χ² de bondad de ajuste contra uniforme con 4 categorías (gl = 3).

    p-valor exacto para gl = 3: erfc(√(x/2)) + √(2x/π)·e^(−x/2).
    """
    n = sum(conteos)
    if n == 0:
        return float("nan"), float("nan")
    esperado = n / len(conteos)
    x = sum((o - esperado) ** 2 / esperado for o in conteos)
    p = math.erfc(math.sqrt(x / 2)) + math.sqrt(2 * x / math.pi) * math.exp(-x / 2)
    return x, p


def pct(exitos, n):
    if n == 0:
        return "n/a"
    bajo, alto = wilson(exitos, n)
    return f"{exitos}/{n} = {exitos / n:.0%} [{bajo:.0%}–{alto:.0%}]"


def pasa(registro, filtro):
    if filtro == "revisor":
        revisor = registro.get("veredicto_revisor")
        if not revisor:
            return None
        return bool(revisor.get("sustenta_respuesta") and revisor.get("unica_correcta"))
    return registro["veredicto_codigo"].get(filtro)


def cohen_kappa(tp, fn, fp, tn):
    """Calcula κ de Cohen para una matriz 2x2 [[tp, fn], [fp, tn]]."""
    n = tp + fn + fp + tn
    if n == 0:
        return float("nan")
    po = (tp + tn) / n
    pe = ((tp + fn) * (tp + fp) + (fp + tn) * (fn + tn)) / (n * n)
    if abs(1.0 - pe) < 1e-12:
        return float("nan")
    return (po - pe) / (1.0 - pe)


def clasificar_motivo_rechazo(registro):
    """Motivo del rechazo automático (código o revisor IA), o None si pasó.

    Se decide por los veredictos guardados y no por `estado`: una decisión
    humana pudo cambiarlo (pasó con el baseline y al reabrir revisiones).
    """
    if registro.get("estado_original") == "error" or not registro.get("pregunta"):
        return "error_generacion"
    rev = registro.get("veredicto_revisor")
    if rev and not (rev.get("sustenta_respuesta") and rev.get("unica_correcta")):
        return "revisor_ia"
    cod = registro.get("veredicto_codigo") or {}
    if cod.get("estructura") is False:
        return "codigo:estructura"
    if cod.get("evidencia") is False:
        return "codigo:evidencia_no_textual"
    if cod.get("enunciado") is False:
        return "codigo:enunciado"
    if cod.get("duplicado") is False:
        return "codigo:duplicada"
    if cod.get("hecho_nuevo") is False:
        return "codigo:mismo_hecho"
    return None


def cargar():
    conn = db.conectar(TRIVIAS_DB)
    try:
        return db.listar_trivias(conn)
    finally:
        conn.close()


def cargar_con_etiquetas(ruta_db=None):
    conn = db.conectar(ruta_db or TRIVIAS_DB)
    try:
        return db.listar_trivias(conn), db.etiquetas(conn, "principal"), db.etiquetas(conn, "consistencia")
    finally:
        conn.close()


def contar_posiciones(registros):
    """Cuántas veces la correcta quedó en cada una de las 4 posiciones."""
    posiciones = Counter(r["correcta_idx"] for r in registros if r.get("correcta_idx") is not None)
    return [posiciones.get(i, 0) for i in range(4)]


def tabla_brazo(registros):
    # Se evalúan las trivias que llegaron a tener pregunta: los errores del
    # generador (sin pregunta) se informan aparte.
    con_trivia = [r for r in registros if r.get("pregunta")]
    n = len(con_trivia)
    filas = []
    for filtro, nombre in FILTROS:
        valores = [pasa(r, filtro) for r in con_trivia]
        evaluados = [v for v in valores if v is not None]
        filas.append((nombre, pct(sum(evaluados), len(evaluados)) if evaluados else "n/a (sin datos)"))
    todos = sum(
        all(pasa(r, f) for f in ("estructura", "evidencia", "duplicado"))
        and pasa(r, "hecho_nuevo") is not False  # None: anterior a esa regla
        and pasa(r, "enunciado") is not False
        for r in con_trivia
    )
    filas.append(("Pasa todos los filtros de código", pct(todos, n)))

    # H1 se mide sobre las opciones que decidió mezclar.py (tienen semilla). Las
    # rechazadas no se mezclan: conservan el orden del modelo y van aparte.
    # El baseline nunca mezcló, así que se mide tal como se generó.
    mezcladas = [r for r in con_trivia if r.get("semilla") is not None]
    sin_mezclar = [r for r in con_trivia if r.get("semilla") is None] if mezcladas else []
    conteos = contar_posiciones(mezcladas or con_trivia)
    x, p = chi2_uniforme(conteos)
    mismo_vals = [r["mismo_proveedor"] for r in con_trivia if r.get("mismo_proveedor") is not None]

    return {
        "n_registros": len(registros),
        "n_con_trivia": n,
        "errores_generacion": len(registros) - n,
        "filas": filas,
        "posiciones": conteos,
        "posiciones_mezcladas": bool(mezcladas),
        "posiciones_sin_mezclar": contar_posiciones(sin_mezclar),
        "chi2": x,
        "p": p,
        "estados": Counter(r.get("estado") for r in registros),
        "mismo_proveedor": pct(sum(1 for v in mismo_vals if v), len(mismo_vals)) if mismo_vals else "n/a",
    }


def a_markdown(resultados):
    lineas = [
        "# Tabla de filtros",
        "",
        "Generado por `evaluacion/evaluar.py` a partir de `datos/trivias.db`. "
        "Porcentajes con IC de Wilson al 95 %. No editar a mano.",
        "",
    ]
    for brazo, r in resultados.items():
        lineas += [
            f"## Brazo: {brazo}",
            "",
            f"Registros: {r['n_registros']} ({r['n_con_trivia']} con trivia, "
            f"{r['errores_generacion']} errores de generación sin trivia).",
            "",
            "| Filtro | Pasa |",
            "|---|---|",
            *[f"| {nombre} | {valor} |" for nombre, valor in r["filas"]],
            "",
            "**Posición de la respuesta correcta** "
            + (f"(solo las {sum(r['posiciones'])} mezcladas por código)" if r["posiciones_mezcladas"]
               else "(orden original del modelo: este brazo no mezcla)"),
            "",
            "| 1.ª | 2.ª | 3.ª | 4.ª | χ² (gl=3) | p |",
            "|---|---|---|---|---|---|",
            "| " + " | ".join(str(c) for c in r["posiciones"])
            + f" | {r['chi2']:.1f} | {r['p']:.2g} |",
            "",
            *(
                ["Sin mezclar (rechazadas por código, orden del modelo): "
                 + " · ".join(str(c) for c in r["posiciones_sin_mezclar"]) + ".", ""]
                if sum(r["posiciones_sin_mezclar"]) else []
            ),
            "**Estados:** " + ", ".join(f"{k}: {v}" for k, v in sorted(r["estados"].items())),
            f"**Mismo proveedor (gen == rev):** {r['mismo_proveedor']}",
            "",
        ]
    return "\n".join(lineas)


def resumen_humano_y_acuerdo(registros, etiquetas):
    """Calcula rechazos, publicables humanos y acuerdo revisor–humano (matriz + κ)."""
    etiquetadas = [(r, etiquetas[r["id"]]) for r in registros if r["id"] in etiquetas]
    n_etiq = len(etiquetadas)
    publicables = sum(1 for _, e in etiquetadas if e["publicable"])
    motivos_no = Counter(
        (e.get("motivo") or "sin_motivo") for _, e in etiquetadas if not e["publicable"]
    )
    rechazos = Counter(
        m for r in registros if (m := clasificar_motivo_rechazo(r)) is not None
    )

    tp = fn = fp = tn = 0
    por_revisor = defaultdict(lambda: {"tp": 0, "fn": 0, "fp": 0, "tn": 0})
    for r, e in etiquetadas:
        rev_ok = pasa(r, "revisor")
        if rev_ok is None:
            continue
        hum_ok = bool(e["publicable"])
        celda = ("tp" if hum_ok else "fn") if rev_ok else ("fp" if hum_ok else "tn")
        por_revisor[r.get("proveedor_rev") or "desconocido"][celda] += 1
        if rev_ok and hum_ok:
            tp += 1
        elif rev_ok and not hum_ok:
            fn += 1
        elif not rev_ok and hum_ok:
            fp += 1
        else:
            tn += 1

    return {
        "n_etiquetadas": n_etiq,
        "publicables": publicables,
        "tasa_publicable": pct(publicables, n_etiq),
        "motivos_no_publicar": motivos_no,
        "rechazos": rechazos,
        "matriz": {"tp": tp, "fn": fn, "fp": fp, "tn": tn},
        "por_revisor": {rev: dict(m) for rev, m in sorted(por_revisor.items())},
        "n_acuerdo": tp + fn + fp + tn,
        "kappa": cohen_kappa(tp, fn, fp, tn),
    }


def consistencia_etiquetador(principal, consistencia):
    """Acuerdo del usuario consigo mismo entre las dos rondas (κ intra-anotador).

    Descarta los pares cuya etiqueta principal se cambió después de la segunda
    ronda: ya no son dos decisiones independientes en el orden correcto.
    """
    pares = [
        (principal[i]["publicable"], e["publicable"])
        for i, e in consistencia.items()
        if i in principal and principal[i]["revisado_en"] < e["revisado_en"]
    ]
    tp = sum(a and b for a, b in pares)
    fn = sum(a and not b for a, b in pares)
    fp = sum(b and not a for a, b in pares)
    tn = sum(not a and not b for a, b in pares)
    return {"n": len(pares), "iguales": tp + tn, "kappa": cohen_kappa(tp, fn, fp, tn),
            "matriz": {"tp": tp, "fn": fn, "fp": fp, "tn": tn}}


def a_markdown_consistencia(c):
    lineas = ["", "## Consistencia del etiquetador (dos rondas)", ""]
    if not c["n"]:
        return lineas + ["- Sin datos: la ronda de consistencia todavía no se hizo."]
    k = "n/a" if math.isnan(c["kappa"]) else f"{c['kappa']:.3f}"
    m = c["matriz"]
    return lineas + [
        f"Misma decisión: **{pct(c['iguales'], c['n'])}** · **κ intra-anotador = {k}**",
        "",
        "| 1.ª ronda \\ 2.ª ronda | Publicar | No publicar |",
        "|---|---|---|",
        f"| Publicar | {m['tp']} | {m['fn']} |",
        f"| No publicar | {m['fp']} | {m['tn']} |",
        "",
        "Con pocos «No publicar» en la muestra, κ es inestable: leerlo junto con la matriz.",
    ]


def comparar_h2(registros, etiquetas, titulos, repeticiones=10_000, semilla=1):
    """H2: aprobación humana de agente y baseline en los artículos con etiqueta en ambos.

    Un artículo puede tener más de una trivia, así que el remuestreo es por artículo.
    """
    votos = {"agente": defaultdict(list), "baseline": defaultdict(list)}
    motivos = {"agente": Counter(), "baseline": Counter()}
    for r in registros:
        brazo, e = r.get("origen"), etiquetas.get(r["id"])
        if e and r.get("titulo") in titulos and (brazo == "baseline" or db.es_de_comparacion(r, titulos)):
            votos[brazo][r["titulo"]].append((int(bool(e["publicable"])), e.get("motivo") or "sin_motivo"))
    comunes = sorted(votos["agente"].keys() & votos["baseline"].keys())
    if not comunes:
        return None
    grupos = [tuple([si for si, _ in votos[b][t]] for b in ("agente", "baseline")) for t in comunes]
    for brazo in motivos:
        motivos[brazo].update(m for t in comunes for si, m in votos[brazo][t] if not si)

    def diferencia(muestra):
        tasas = []
        for b in (0, 1):
            planos = [v for g in muestra for v in g[b]]
            tasas.append(sum(planos) / len(planos))
        return tasas[0] - tasas[1]

    azar = random.Random(semilla)
    difs = sorted(diferencia(azar.choices(grupos, k=len(grupos))) for _ in range(repeticiones))
    return {
        "articulos": len(comunes), "total_articulos": len(titulos),
        "agente": (sum(sum(g[0]) for g in grupos), sum(len(g[0]) for g in grupos)),
        "baseline": (sum(sum(g[1]) for g in grupos), sum(len(g[1]) for g in grupos)),
        "diferencia": diferencia(grupos),
        "ic": (difs[int(0.025 * repeticiones)], difs[int(0.975 * repeticiones) - 1]),
        "motivos": motivos,
    }


def a_markdown_h2(h):
    if h is None:
        return "# H2\n\nSin artículos etiquetados en los dos brazos.\n"
    puntos = lambda x: f"{100 * x:+.1f}"
    bajo, alto = h["ic"]
    lectura = (
        "el agente aprueba menos que el baseline; H2 no se sostiene" if alto < 0
        else "el agente aprueba más que el baseline; H2 se sostiene" if bajo > 0
        else "no concluyente: el intervalo incluye el cero. No se puede afirmar H2, y el signo de la diferencia "
             f"{'va en contra' if h['diferencia'] < 0 else 'va a favor'}")
    lineas = [
        "# H2: aprobación humana sobre los mismos artículos", "",
        "Generado por `evaluacion/evaluar.py` a partir de `datos/trivias.db`. No editar a mano.", "",
        f"Artículos con etiqueta en los dos brazos: **{h['articulos']} de {h['total_articulos']}**.", "",
        "| Brazo | Publicables |", "|---|---|",
        f"| agente | {pct(*h['agente'])} |", f"| baseline | {pct(*h['baseline'])} |", "",
        f"**Diferencia (agente - baseline): {puntos(h['diferencia'])} puntos** "
        f"[IC 95 %: {puntos(bajo)} a {puntos(alto)}; bootstrap por artículo]. Lectura: {lectura}.", "",
        "| Motivo de «No publicar» | agente | baseline |", "|---|---|---|",
        *[f"| {m} | {h['motivos']['agente'][m]} | {h['motivos']['baseline'][m]} |"
          for m in sorted(h["motivos"]["agente"].keys() | h["motivos"]["baseline"].keys())], "",
        "- Solo cuenta lo que escribió Gemini en el agente; quedan afuera las trivias de los modelos de respaldo.",
        "- El método se fijó después de tener las etiquetas: el SPEC define la hipótesis, no la prueba ni un margen.",
        "- Una sola persona etiquetó, pudiendo ver el brazo y en fechas distintas (baseline, 15 y 16/12; agente, sobre todo 23/12).",
        "- Los dos brazos llegan filtrados: el agente por los validadores y el revisor, el baseline por su propio control de evidencia.", "",
    ]
    return "\n".join(lineas)


def a_markdown_resumen(resultados, extras, consistencia=None):
    """Genera reportes/resumen_agente.md con comparación, rechazos y acuerdo humano."""
    lineas = [
        "# Resumen de evaluación del agente",
        "",
        "Generado por `evaluacion/evaluar.py` a partir de `datos/trivias.db`. No editar a mano.",
        "",
        "## Comparación por brazo",
        "",
        "| Brazo | Registros | Rechazo automático | Publicables (humano) | Mismo proveedor | χ² posición (p) |",
        "|---|---|---|---|---|---|",
    ]
    for brazo, r in resultados.items():
        ex = extras.get(brazo, {})
        n_reg = r["n_registros"]
        n_rech = sum(ex.get("rechazos", {}).values())
        tasa_rech = pct(n_rech, n_reg)
        lineas.append(
            f"| {brazo} | {n_reg} | {tasa_rech} | {ex.get('tasa_publicable', 'n/a')} "
            f"| {r['mismo_proveedor']} | {r['chi2']:.1f} (p={r['p']:.2g}) |"
        )

    lineas += [
        "",
        "- **Rechazo automático:** falló un validador de código o el revisor IA, según el veredicto guardado. "
        "No incluye decisiones humanas.",
        "- **Mismo proveedor:** poco confiable en trivias anteriores al 2026-12-22 (se guardaba el proveedor "
        "que reanudó el lote, no el que generó).",
    ]

    for brazo, ex in extras.items():
        lineas += ["", f"## Detalle: {brazo}", ""]
        lineas.append("### Motivos de rechazo automático (código y revisor IA)")
        if ex["rechazos"]:
            lineas += ["", "| Motivo | Cantidad |", "|---|---|"]
            for m, c in ex["rechazos"].most_common():
                lineas.append(f"| {m} | {c} |")
        else:
            lineas.append("- Sin rechazos automáticos.")

        lineas += ["", "### Motivos humanos de 'No publicar'"]
        if ex["motivos_no_publicar"]:
            lineas += ["", "| Motivo | Cantidad |", "|---|---|"]
            for m, c in ex["motivos_no_publicar"].most_common():
                lineas.append(f"| {m} | {c} |")
        else:
            lineas.append("- Sin etiquetas 'No publicar'.")

        lineas += ["", "### Acuerdo revisor LLM vs. humano"]
        m = ex["matriz"]
        if ex["n_acuerdo"] > 0:
            k_str = "n/a" if math.isnan(ex["kappa"]) else f"{ex['kappa']:.3f}"
            lineas += [
                "",
                f"Evaluadas por ambos: **{ex['n_acuerdo']}** · **κ de Cohen = {k_str}**",
                "",
                "| Revisor \\ Humano | Publicar | No publicar |",
                "|---|---|---|",
                f"| Aprueba (`a_revision`) | {m['tp']} | {m['fn']} |",
                f"| Rechaza | {m['fp']} | {m['tn']} |",
                "",
                "Por revisor (`anthropic` es Claude Code, a pedido del usuario):",
                "",
                "| Revisor | n | Aprueba y publica | Aprueba y no publica | Rechaza y publica | Rechaza y no publica |",
                "|---|---|---|---|---|---|",
                *[
                    f"| {rev} | {sum(c.values())} | {c['tp']} | {c['fn']} | {c['fp']} | {c['tn']} |"
                    for rev, c in ex["por_revisor"].items()
                ],
            ]
        else:
            lineas.append("- Sin pares evaluados por ambos.")

    if consistencia is not None:
        lineas += a_markdown_consistencia(consistencia)
    lineas.append("")
    return "\n".join(lineas)


def main():
    registros, etiquetas, segunda_ronda = cargar_con_etiquetas()
    por_brazo = defaultdict(list)
    for registro in registros:
        por_brazo[registro.get("origen", "desconocido")].append(registro)
    resultados = {brazo: tabla_brazo(regs) for brazo, regs in sorted(por_brazo.items())}
    extras = {brazo: resumen_humano_y_acuerdo(regs, etiquetas) for brazo, regs in sorted(por_brazo.items())}

    REPORTES.mkdir(exist_ok=True)
    salida = REPORTES / "tabla_filtros.md"
    texto = a_markdown(resultados)
    salida.write_text(texto, encoding="utf-8", newline="\n")

    salida_resumen = REPORTES / "resumen_agente.md"
    texto_resumen = a_markdown_resumen(
        resultados, extras, consistencia_etiquetador(etiquetas, segunda_ronda))
    salida_resumen.write_text(texto_resumen, encoding="utf-8", newline="\n")

    h2 = a_markdown_h2(comparar_h2(registros, etiquetas, db.titulos_comparacion()))
    (REPORTES / "comparacion_h2.md").write_text(h2, encoding="utf-8", newline="\n")

    print(texto)
    print(h2)
    print(f"\nEscrito en {salida.relative_to(ROOT)} y {salida_resumen.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
