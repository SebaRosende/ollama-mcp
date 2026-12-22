"""Regenera las tablas de evaluación a partir de la base (datos/trivias.db).

Agrupa por brazo (campo "origen": baseline, agente, ...) y escribe
reportes/tabla_filtros.md.

    python evaluacion/evaluar.py
"""

import math
from collections import Counter, defaultdict

from comun import REPORTES, ROOT, TRIVIAS_DB  # primero: arma el sys.path
from almacen import db  # noqa: E402

FILTROS = [
    ("estructura", "Estructura (4 opciones, 1 correcta, campos)"),
    ("evidencia_exacta", "Evidencia literal (regla del baseline)"),
    ("evidencia", "Evidencia normalizada (espacios/comillas/guiones)"),
    ("duplicado", "No duplicada (similitud < 0,90)"),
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


def cargar():
    conn = db.conectar(TRIVIAS_DB)
    try:
        return db.listar_trivias(conn)
    finally:
        conn.close()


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
        all(pasa(r, f) for f in ("estructura", "evidencia", "duplicado")) for r in con_trivia
    )
    filas.append(("Pasa todos los filtros de código", pct(todos, n)))

    posiciones = Counter(r["correcta_idx"] for r in con_trivia if r.get("correcta_idx") is not None)
    conteos = [posiciones.get(i, 0) for i in range(4)]
    x, p = chi2_uniforme(conteos)
    mismo_vals = [r["mismo_proveedor"] for r in con_trivia if r.get("mismo_proveedor") is not None]

    return {
        "n_registros": len(registros),
        "n_con_trivia": n,
        "errores_generacion": len(registros) - n,
        "filas": filas,
        "posiciones": conteos,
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
            "**Posición de la respuesta correcta**",
            "",
            "| 1.ª | 2.ª | 3.ª | 4.ª | χ² (gl=3) | p |",
            "|---|---|---|---|---|---|",
            "| " + " | ".join(str(c) for c in r["posiciones"])
            + f" | {r['chi2']:.1f} | {r['p']:.2g} |",
            "",
            "**Estados:** " + ", ".join(f"{k}: {v}" for k, v in sorted(r["estados"].items())),
            f"**Mismo proveedor (gen == rev):** {r['mismo_proveedor']}",
            "",
        ]
    return "\n".join(lineas)


def main():
    por_brazo = defaultdict(list)
    for registro in cargar():
        por_brazo[registro.get("origen", "desconocido")].append(registro)
    resultados = {brazo: tabla_brazo(regs) for brazo, regs in sorted(por_brazo.items())}

    REPORTES.mkdir(exist_ok=True)
    salida = REPORTES / "tabla_filtros.md"
    texto = a_markdown(resultados)
    salida.write_text(texto, encoding="utf-8", newline="\n")
    print(texto)
    print(f"\nEscrito en {salida.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
