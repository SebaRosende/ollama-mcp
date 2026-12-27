"""Controles repetibles de la auditoría, en solo lectura y sin llamar a ningún LLM.

    python .claude/skills/auditar-trivias/scripts/auditar.py [--salida controles.md]

Lee datos/trivias.db (abierta con mode=ro) y, si no está (un clon limpio), el
export datos/trivias.jsonl. No escribe nada salvo el archivo de --salida.
De .env solo mira si está versionado: nunca lo abre.

Cada control da OK, AVISO (para mirar o declarar), FALLA o N/V (no verificable
en esta copia).
"""

import argparse
import json
import math
import random
import re
import sqlite3
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
DB = ROOT / "datos" / "trivias.db"
JSONL = ROOT / "datos" / "trivias.jsonl"
ARTICULOS = ROOT / "datos" / "articulos"
for carpeta in (ROOT / "skills" / "trivia-quality" / "scripts", ROOT):
    sys.path.insert(0, str(carpeta))

from duplicados import buscar_duplicado, mismo_hecho, respuesta_correcta  # noqa: E402
from validar import validar_evidencia  # noqa: E402

VIVAS = ("pendiente", "a_revision", "aprobada")
PATRONES_CLAVE = {
    "Google": r"AIza[0-9A-Za-z_-]{35}",
    "Groq": r"gsk_[0-9A-Za-z]{40,}",
    "OpenRouter": r"sk-or-v1-[0-9a-f]{40,}",
    "OpenAI": r"sk-proj-[0-9A-Za-z_-]{40,}",
}

resultados = []


def control(bloque, nombre, estado, detalle):
    resultados.append((bloque, nombre, estado, detalle))


def git(*args):
    r = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout.strip() if r.returncode == 0 else None


# ------------------------------------------------------------------ carga

def leer_jsonl(texto):
    return [json.loads(linea) for linea in texto.splitlines() if linea.strip()]


def desde_db():
    conn = sqlite3.connect(f"{DB.resolve().as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    trivias = []
    for fila in conn.execute("SELECT * FROM trivias"):
        t = dict(fila)
        for col in ("opciones", "veredicto_codigo", "veredicto_revisor", "timestamps"):
            t[col] = json.loads(t[col]) if t.get(col) else None
        trivias.append(t)
    rondas = {"principal": {}, "consistencia": {}}
    for e in conn.execute("SELECT * FROM etiquetas"):
        rondas[e["ronda"]][e["trivia_id"]] = dict(e)
    return conn, trivias, rondas


def desde_export():
    trivias = leer_jsonl(JSONL.read_text(encoding="utf-8"))
    rondas = {
        "principal": {t["id"]: t["etiqueta_humana"] for t in trivias if t.get("etiqueta_humana")},
        "consistencia": {t["id"]: t["etiqueta_consistencia"] for t in trivias if t.get("etiqueta_consistencia")},
    }
    return None, trivias, rondas


# ------------------------------------------------------------------ cálculos

def wilson(k, n, z=1.96):
    if not n:
        return "n/a"
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return f"{k}/{n} = {p:.0%} [{max(0, c - m):.0%}–{min(1, c + m):.0%}]"


def chi2(conteos):
    n = sum(conteos)
    if not n:
        return float("nan"), float("nan")
    x = sum((o - n / 4) ** 2 / (n / 4) for o in conteos)
    return x, math.erfc(math.sqrt(x / 2)) + math.sqrt(2 * x / math.pi) * math.exp(-x / 2)


def texto_articulo(nombre, cache={}):
    if nombre not in cache:
        ruta = ARTICULOS / Path(nombre or "").name
        cache[nombre] = json.loads(ruta.read_text(encoding="utf-8"))["texto"] if ruta.is_file() else None
    return cache[nombre]


# ------------------------------------------------------------------ bloque 1: datos

def bloque_datos(conn, trivias, rondas):
    b = "1 · Datos"
    principal = rondas["principal"]
    agente = [t for t in trivias if t["origen"] == "agente"]
    vivas = [t for t in trivias if t["estado"] in VIVAS]

    if conn:
        chequeo = conn.execute("PRAGMA quick_check").fetchone()[0]
        fk = len(conn.execute("PRAGMA foreign_key_check").fetchall())
        control(b, "Integridad de la base", "OK" if chequeo == "ok" and not fk else "FALLA",
                f"quick_check={chequeo}, claves foráneas rotas={fk}")
        export = leer_jsonl(JSONL.read_text(encoding="utf-8"))
        ids_db, ids_export = {t["id"] for t in trivias}, {t["id"] for t in export}
        difieren = sum(
            bool((t.get("etiqueta_humana") or {}).get("publicable")) != bool((principal.get(t["id"]) or {}).get("publicable"))
            for t in export)
        ok = ids_db == ids_export and not difieren
        control(b, "Base y export coinciden", "OK" if ok else "FALLA",
                f"base {len(ids_db)}, export {len(ids_export)}, etiquetas distintas {difieren}")
    else:
        control(b, "Integridad de la base", "N/V", "no hay datos/trivias.db; se lee el export")

    # Ids que alguna vez estuvieron en el export versionado y ya no están.
    revisiones = (git("log", "--format=%h", "--", "datos/trivias.jsonl") or "").split()
    historicos = {}
    for rev in revisiones:
        for linea in (git("show", f"{rev}:datos/trivias.jsonl") or "").splitlines():
            m = re.match(r'\{"id": "([^"]+)", "origen": "([^"]+)"', linea)
            if m:
                historicos[m.group(1)] = m.group(2)
    perdidas = sorted(set(historicos) - {t["id"] for t in trivias})
    control(b, "Trivias que desaparecieron del historial", "AVISO" if perdidas else "OK",
            f"{len(perdidas)} ({', '.join(f'{i} ({historicos[i]})' for i in perdidas[:5])})" if perdidas
            else f"0 en {len(revisiones)} versiones del export")

    sin_evidencia = [t for t in agente if t["estado"] in VIVAS
                     and (texto_articulo(t.get("archivo")) is None
                          or not validar_evidencia(t.get("evidencia"), texto_articulo(t.get("archivo")))["normalizada"])]
    n_vivas_agente = sum(t["estado"] in VIVAS for t in agente)
    control(b, "Evidencia textual en las no rechazadas del agente", "FALLA" if sin_evidencia else "OK",
            f"{n_vivas_agente - len(sin_evidencia)}/{n_vivas_agente}"
            + (f"; sin evidencia: {', '.join(t['id'] for t in sin_evidencia[:5])}" if sin_evidencia else ""))

    reabiertas = [t for t in vivas if t["origen"] == "agente" and (t.get("veredicto_codigo") or {})
                  and not all((t["veredicto_codigo"]).get(k, True) is not False
                              for k in ("estructura", "evidencia", "duplicado", "hecho_nuevo"))]
    publicadas = [t for t in reabiertas if (principal.get(t["id"]) or {}).get("publicable")]
    control(b, "Rechazadas por código que hoy están activas", "FALLA" if publicadas else "AVISO" if reabiertas else "OK",
            f"{len(reabiertas)}, de ellas publicables: {len(publicadas)}"
            + (f" ({', '.join(t['id'] for t in publicadas)})" if publicadas else ""))

    preguntas = [t for t in vivas if t.get("pregunta")]
    pares = []
    por_respuesta = defaultdict(list)
    for t in preguntas:
        por_respuesta[str(respuesta_correcta(t) or "").casefold()].append(t)
    for grupo in por_respuesta.values():
        for i, a in enumerate(grupo):
            pares += [(a["id"], o["id"]) for o in grupo[i + 1:] if mismo_hecho(a, o)]
    exactas = sum(n - 1 for n in Counter(t["pregunta"] for t in preguntas).values() if n > 1)
    control(b, "Hechos repetidos entre las no rechazadas", "AVISO" if pares or exactas else "OK",
            f"{len(pares)} pares con el mismo hecho, {exactas} preguntas idénticas"
            + (f"; ej.: {pares[0][0]} / {pares[0][1]}" if pares else ""))

    larga = en_enunciado = n = 0
    for t in vivas:
        ops = t.get("opciones") or []
        correcta = respuesta_correcta(t)
        if len(ops) != 4 or not correcta:
            continue
        n += 1
        otras = [len(o["texto"]) for o in ops if o["texto"] != correcta]
        larga += len(correcta) > max(otras, default=0)
        en_enunciado += len(correcta) > 3 and correcta.casefold() in (t.get("pregunta") or "").casefold()
    control(b, "La correcta es la opción más larga", "AVISO" if n and larga / n > 0.35 else "OK", wilson(larga, n))
    control(b, "La respuesta aparece en el enunciado", "AVISO" if en_enunciado else "OK", f"{en_enunciado} de {n}")


# ------------------------------------------------------------------ bloque 2: etiquetas y evaluación

def bloque_evaluacion(trivias, rondas):
    b = "2 · Evaluación"
    principal, segunda = rondas["principal"], rondas["consistencia"]
    por_id = {t["id"]: t for t in trivias}

    for brazo in ("agente", "baseline"):
        etiquetas = [e for i, e in principal.items() if por_id.get(i, {}).get("origen") == brazo]
        si = sum(bool(e["publicable"]) for e in etiquetas)
        control(b, f"Publicables según la persona ({brazo})", "OK", wilson(si, len(etiquetas)))

    negativos = sum(not e["publicable"] for i, e in principal.items() if por_id.get(i, {}).get("origen") == "agente")
    control(b, "«No publicar» del agente (mínimo 40 para no ser exploratorio)",
            "OK" if negativos >= 40 else "AVISO", str(negativos))
    motivos = Counter(e.get("motivo") for e in principal.values() if not e["publicable"])
    sin_uso = [m for m in ("evidencia_no_sustenta", "ambigua", "desactualizada") if not motivos[m]]
    control(b, "Motivos de «No publicar»", "AVISO" if sin_uso else "OK",
            ", ".join(f"{m} {c}" for m, c in motivos.most_common())
            + (f"; nunca usados: {', '.join(sin_uso)}" if sin_uso else ""))
    autores = Counter(e.get("revisado_por") for e in principal.values())
    control(b, "Quién etiquetó", "OK" if len(autores) == 1 else "AVISO", str(dict(autores)))

    por_dia = defaultdict(list)
    for e in principal.values():
        por_dia[e["revisado_en"][:10]].append(datetime.fromisoformat(e["revisado_en"]))
    medianas = {}
    for dia, fechas in sorted(por_dia.items()):
        fechas.sort()
        saltos = [(y - x).total_seconds() for x, y in zip(fechas, fechas[1:])]
        saltos = [s for s in saltos if s < 120]
        if len(saltos) >= 10:
            medianas[dia[5:]] = f"{statistics.median(saltos):.0f} s ({len(fechas)})"
    control(b, "Mediana entre etiquetas, por día (cantidad)", "AVISO", str(medianas))

    pares = [(bool(principal[i]["publicable"]), bool(e["publicable"])) for i, e in segunda.items() if i in principal]
    control(b, "Ronda de consistencia (40)", "OK" if len(pares) >= 40 else "FALLA",
            f"{len(pares)} de 40; iguales {sum(a == c for a, c in pares)}")

    revisores = Counter(t.get("proveedor_rev") or "sin revisor" for t in trivias if t["origen"] == "agente")
    control(b, "Quién hizo de revisor (agente)", "AVISO" if revisores.get("anthropic") else "OK", str(dict(revisores)))
    rechazos = sum(1 for t in trivias if t["origen"] == "agente" and t.get("veredicto_revisor")
                   and not (t["veredicto_revisor"].get("sustenta_respuesta") and t["veredicto_revisor"].get("unica_correcta")))
    revisadas = sum(bool(t.get("veredicto_revisor")) for t in trivias if t["origen"] == "agente")
    control(b, "Rechazos del revisor", "AVISO" if revisadas and rechazos / revisadas < 0.05 else "OK",
            wilson(rechazos, revisadas))

    mismo = [t for t in trivias if t.get("proveedor_rev") and t.get("proveedor_gen") == t.get("proveedor_rev")]
    control(b, "Revisor del mismo proveedor que el generador", "AVISO" if mismo else "OK",
            f"{len(mismo)} {dict(Counter(t['proveedor_rev'] for t in mismo))}")
    modelos = Counter(t.get("modelo_gen") or "vacío" for t in trivias if t["origen"] == "agente")
    desconocidos = modelos["desconocido"] + modelos["vacío"]
    # Antes de este arreglo se guardaba el proveedor que reanudaba el lote, no el que generaba.
    arreglo = git("log", "-1", "--format=%cI", "f6d3a9d")
    anteriores = sum(t["origen"] == "agente" and datetime.fromisoformat(t["creado_en"]) < datetime.fromisoformat(arreglo)
                     for t in trivias) if arreglo else 0
    control(b, "Modelo generador registrado y confiable", "AVISO" if desconocidos or anteriores else "OK",
            f"{anteriores} de {sum(modelos.values())} son anteriores al arreglo de procedencia (no confiables); "
            f"{desconocidos} sin dato")
    total_no = sum(not e["publicable"] for e in principal.values())
    control(b, "«No publicar» en total (SPEC 4.5 pide 60)", "OK" if total_no >= 60 else "FALLA", f"{total_no} de 60")

    mezcladas = [t for t in trivias if t["origen"] == "agente" and t.get("semilla") is not None]
    conteos = [sum(t.get("correcta_idx") == i for t in mezcladas) for i in range(4)]
    x, p = chi2(conteos)
    control(b, "H1: posición de la correcta (agente, mezcladas)", "OK" if p > 0.05 else "FALLA",
            f"{conteos} χ²={x:.2f} p={p:.2g}")

    titulos = set()
    csv_h2 = ROOT / "datos" / "temas_comparacion.csv"
    if csv_h2.is_file():
        import csv
        with open(csv_h2, encoding="utf-8-sig", newline="") as f:
            titulos = {fila["tema"] for fila in csv.DictReader(f)}
    votos = {"agente": defaultdict(list), "baseline": defaultdict(list)}
    for t in trivias:
        e = principal.get(t["id"])
        if e and t.get("titulo") in titulos and (
                t["origen"] == "baseline" or (t["origen"] == "agente" and t.get("proveedor_gen") == "gemini")):
            votos[t["origen"]][t["titulo"]].append(bool(e["publicable"]))
    comunes = sorted(votos["agente"].keys() & votos["baseline"].keys())
    if comunes:
        def tasa(brazo, muestra):
            valores = [v for titulo in muestra for v in votos[brazo][titulo]]
            return sum(valores) / len(valores)
        azar = random.Random(1)
        difs = sorted(tasa("agente", m) - tasa("baseline", m)
                      for m in (azar.choices(comunes, k=len(comunes)) for _ in range(10_000)))
        partes = {br: wilson(sum(v for t in comunes for v in votos[br][t]), sum(len(votos[br][t]) for t in comunes))
                  for br in votos}
        dif = tasa("agente", comunes) - tasa("baseline", comunes)
        control(b, "H2: mismos artículos", "AVISO" if difs[250] <= 0 <= difs[9749] else "OK",
                f"{len(comunes)} de {len(titulos)} artículos; agente {partes['agente']}; baseline {partes['baseline']}; "
                f"diferencia {100 * dif:+.1f} [{100 * difs[250]:+.1f}, {100 * difs[9749]:+.1f}]")
        revisor_h2 = Counter(t.get("proveedor_rev") or "sin revisor" for t in trivias
                             if t["origen"] == "agente" and t.get("titulo") in comunes and t["id"] in principal
                             and t.get("proveedor_gen") == "gemini")
        control(b, "H2: revisor del brazo agente", "AVISO" if revisor_h2.get("anthropic") else "OK", str(dict(revisor_h2)))


# ------------------------------------------------------------------ bloques 3 a 6

def bloque_repo(trivias):
    versionados = set((git("ls-files") or "").splitlines())
    agente_py = "".join((ROOT / "agente" / n).read_text(encoding="utf-8") for n in ("agente.py", "generar.py"))
    control("3 · Agente", "Subagente `revisor` declarado (SPEC 4.3)", "OK" if "subagents=" in agente_py else "FALLA",
            "create_deep_agent usa `subagents=`" if "subagents=" in agente_py
            else "no hay `subagents=`: el revisor es una tool que llama al LLM directamente")
    skill = (ROOT / "skills/trivia-quality/references/uso_mcp.md").read_text(encoding="utf-8")
    config = (ROOT / "agente/config.py").read_text(encoding="utf-8")
    defecto = re.search(r'MAX_CARACTERES_ARTICULO", "(\d+)"', config).group(1)
    control("3 · Agente", "Skill y código dicen el mismo máximo de caracteres",
            "OK" if defecto in skill else "AVISO", f"código {defecto}; skill {re.findall(r'[0-9]{4,}', skill)[:1]}")

    panel = (ROOT / "scripts/revisar_trivias.py").read_text(encoding="utf-8")
    control("4 · Panel", "Control de Origin/Host en el panel",
            "OK" if re.search(r'headers\.get\("(Origin|Host)"', panel) else "AVISO",
            "presente" if re.search(r'headers\.get\("(Origin|Host)"', panel) else "no hay ningún control")

    b = "5 · Seguridad"
    privados = [r for r in versionados if re.search(r"(^|/)\.env$|\.db(-wal|-shm)?$", r)]
    control(b, ".env y bases sin versionar", "FALLA" if privados else "OK", ", ".join(privados) or "ninguno versionado")
    historial_env = git("log", "--all", "--format=%h", "--", ".env")
    control(b, ".env nunca estuvo en el historial", "OK" if not historial_env else "FALLA", historial_env or "0 commits")
    for nombre, patron in PATRONES_CLAVE.items():
        commits = (git("log", "--all", "-G", patron, "--format=%h") or "").split()
        control(b, f"Claves con forma de {nombre} en el historial", "AVISO" if commits else "OK",
                f"{len(commits)} commits ({', '.join(commits[:4])}): revisar a mano" if commits else "ninguna")
    requisitos = {re.split(r"[=<>\[]", l)[0].strip().lower().replace("_", "-")
                  for l in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines() if l.strip()}
    modulos = {"dotenv": "python-dotenv", "sklearn": "scikit-learn", "google": "google-genai"}
    importados = set()
    for ruta in versionados:
        if ruta.endswith(".py") and not ruta.startswith(".claude/"):
            importados |= set(re.findall(r"^\s*(?:from|import) ([a-zA-Z_]\w*)",
                                         (ROOT / ruta).read_text(encoding="utf-8"), re.M))
    locales = {Path(r).stem for r in versionados if r.endswith(".py")} | {r.split("/")[0] for r in versionados}
    faltan = sorted(m for m in importados - set(sys.stdlib_module_names) - locales - {"xgboost"}
                    if modulos.get(m, m.replace("_", "-")).lower() not in requisitos)
    control(b, "Todo lo importado está en requirements.txt", "AVISO" if faltan else "OK", ", ".join(faltan) or "sí")

    b = "6 · Entrega"
    for origen, carpeta, gravedad in (("agente", "datos/articulos", "FALLA"), ("baseline", "datos/wikipedia", "AVISO")):
        archivos = {Path(t["archivo"]).name for t in trivias if t.get("archivo") and t["origen"] == origen}
        sin_git = sorted(a for a in archivos if f"{carpeta}/{a}" not in versionados)
        control(b, f"Artículos fuente versionados ({origen}, {carpeta}/)", gravedad if sin_git else "OK",
                f"{len(archivos) - len(sin_git)} de {len(archivos)}")
    lee_export = any("from_jsonl" in f or "importar_jsonl" in f for f in
                     ((ROOT / r).read_text(encoding="utf-8") for r in versionados
                      if r.endswith(".py") and not r.startswith(".claude/")))
    control(b, "La base se puede reconstruir desde el export (evaluar.py y juego)",
            "OK" if lee_export else "FALLA", "hay importación" if lee_export else "solo existe exportar_jsonl")
    for nombre in ("docs/informe.md", "LICENSE"):
        control(b, nombre, "OK" if nombre in versionados else "FALLA" if "informe" in nombre else "AVISO",
                "versionado" if nombre in versionados else "no existe")
    readme = (ROOT / "README.md").read_text(encoding="utf-8").lower()
    ausentes = [p for p in ("agente.lotes", "agente.revisar", "clasificador", "juego", "evaluacion.evaluar", "deepagents")
                if p not in readme]
    control(b, "README describe lo que hay", "FALLA" if ausentes else "OK",
            f"no menciona: {', '.join(ausentes)}" if ausentes else "completo")
    ignorados = []
    for ruta in versionados:
        if ruta.endswith(".md") and not ruta.startswith((".agents/", ".claude/", "docs/auditorias/")):
            for citado in set(re.findall(r"`(docs/[\w./-]+\.(?:md|csv))`", (ROOT / ruta).read_text(encoding="utf-8"))):
                if citado not in versionados:
                    ignorados.append(f"{ruta} → {citado}")
    control(b, "Documentos citados que no están en el repo", "AVISO" if ignorados else "OK",
            "; ".join(sorted(ignorados)) or "ninguno")
    atras = git("rev-list", "--count", "origin/main..HEAD")
    if atras is None:
        control(b, "La rama por defecto del remoto está al día", "N/V", "no hay origin/main")
    else:
        control(b, "La rama por defecto del remoto está al día", "OK" if atras == "0" else "FALLA",
                f"origin/main está {atras} commits atrás de HEAD")


def informe(fuente, trivias, rondas):
    lineas = [
        "# Controles de la auditoría",
        "",
        f"Generado por `.claude/skills/auditar-trivias/scripts/auditar.py` el {datetime.now():%Y-%m-%d %H:%M}. No editar a mano.",
        "",
        f"Rama `{git('rev-parse', '--abbrev-ref', 'HEAD')}`, commit `{git('rev-parse', '--short', 'HEAD')}`. "
        f"Datos leídos de {fuente}: {len(trivias)} trivias, {len(rondas['principal'])} etiquetas, "
        f"{len(rondas['consistencia'])} de consistencia.",
        "",
        "Resumen: " + ", ".join(f"{e} {n}" for e, n in sorted(Counter(r[2] for r in resultados).items())) + ".",
        "",
        "| Bloque | Control | Estado | Resultado |",
        "|---|---|---|---|",
        *[f"| {b} | {n} | {e} | {str(d).replace('|', '/')} |" for b, n, e, d in resultados],
        "",
    ]
    return "\n".join(lineas)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--salida", type=Path, help="además de imprimir, guardar el informe acá")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    conn, trivias, rondas = desde_db() if DB.is_file() else desde_export()
    bloque_datos(conn, trivias, rondas)
    bloque_evaluacion(trivias, rondas)
    bloque_repo(trivias)
    texto = informe("`datos/trivias.db` (solo lectura)" if conn else "`datos/trivias.jsonl`", trivias, rondas)
    if conn:
        conn.close()
    print(texto)
    if args.salida:
        args.salida.write_text(texto, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
