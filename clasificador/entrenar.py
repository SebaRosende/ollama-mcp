"""Entrena y evalúa el clasificador "¿publicable?" según docs/preregistro.md.

    python -m clasificador.entrenar [--repeticiones 5] [--bootstrap 500]

Usa StratifiedGroupKFold agrupado por artículo, TF-IDF ajustado solo dentro
de cada fold, y evalúa la clase positiva = "No publicar" (1) con F1 y PR-AUC
e intervalos de confianza al 95 % por bootstrap de artículos completos.

Excluye explícitamente `estado` y `origen` como features.
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

from almacen import db
from clasificador.features import extraer_features

ROOT = Path(__file__).resolve().parent.parent
ARTICULOS = ROOT / "datos" / "articulos"
REPORTES = ROOT / "reportes"

COLS_NUM_BASE = [
    "pregunta_chars",
    "pregunta_words",
    "evidencia_chars",
    "evidencia_words",
    "explicacion_chars",
    "articulo_chars",
    "solapamiento_pregunta_evidencia",
    "similitud_distractores",
    "cantidad_opciones",
    "correcta_idx",
    "longitud_correcta_chars",
    "longitud_distractores_media",
    "ratio_longitud_correcta_distractores",
    "codigo_pasa",
    "codigo_sin_duplicado",
]
COLS_NUM_REVISOR = [
    "revisor_presente",
    "revisor_sustenta",
    "revisor_unica_correcta",
]
COLS_CAT = ["deporte", "tipo_respuesta"]
COL_TXT = "pregunta"

# Rasgos que delatan de qué brazo es una trivia, aunque se excluya `origen`: en el
# baseline el deporte es nulo, no hay copia del artículo ni veredicto del revisor, y la
# correcta cae casi siempre en la 2.ª posición. No se usan al mezclar brazos.
COLS_DELATAN_ORIGEN = {"deporte", "articulo_chars", "correcta_idx", *COLS_NUM_REVISOR}
MIN_NEGATIVOS = 40


def _xgboost_disponible():
    try:
        from xgboost import XGBClassifier  # noqa: F401
        return True
    except ImportError:
        return False


def _leer_texto_articulo(nombre_archivo, carpeta_articulos=ARTICULOS):
    if not nombre_archivo:
        return ""
    ruta = (Path(carpeta_articulos) / Path(nombre_archivo).name).resolve()
    base = Path(carpeta_articulos).resolve()
    if base not in ruta.parents or not ruta.exists():
        return ""
    try:
        return json.loads(ruta.read_text(encoding="utf-8")).get("texto", "") or ""
    except (OSError, json.JSONDecodeError):
        return ""


def cargar_dataset(ruta_db=None, solo_agente=True, incluir_revisor=True, carpeta_articulos=ARTICULOS):
    """Carga trivias etiquetadas y devuelve (filas_dict, y_no_pub, grupos).

    `y_no_pub` vale 1 cuando la etiqueta humana es "No publicar" y 0 cuando es "Publicar".
    """
    conn = db.conectar(ruta_db)
    try:
        etiquetas = db.etiquetas(conn, "principal")
        trivias = db.listar_trivias(conn, origen="agente" if solo_agente else None)
    finally:
        conn.close()

    cache_art = {}
    filas, y, grupos = [], [], []
    for trivia in trivias:
        etiq = etiquetas.get(trivia["id"])
        if not etiq:
            continue
        archivo = trivia.get("archivo")
        if archivo not in cache_art:
            cache_art[archivo] = _leer_texto_articulo(archivo, carpeta_articulos)
        copia = dict(trivia)
        copia["articulo_texto"] = cache_art[archivo]
        rasgos = extraer_features(copia, incluir_revisor=incluir_revisor)
        rasgos[COL_TXT] = copia.get("pregunta") or ""
        filas.append(rasgos)
        # Clase positiva = "No publicar" (1) para medir F1 y PR-AUC directamente.
        y.append(0 if etiq["publicable"] else 1)
        grupos.append((copia.get("titulo") or copia.get("archivo") or copia["id"]).strip().lower())
    return filas, np.array(y, dtype=int), np.array(grupos, dtype=object)


def _matriz_desde_filas(filas, cols_num, cols_cat=COLS_CAT):
    """Convierte una lista de dicts en arreglos numéricos, categóricos y de texto."""
    return {
        "num": np.array([[float(f.get(c, 0.0) or 0.0) for c in cols_num] for f in filas], dtype=float),
        "cat": [[str(f.get(c) or "desconocido") for c in cols_cat] for f in filas],
        "txt": [str(f.get(COL_TXT) or "") for f in filas],
    }


def _crear_preprocesador_y_matriz(filas_train, filas_test, cols_num, cols_cat=COLS_CAT):
    """Ajusta scaler, one-hot y TF-IDF solo en train y transforma ambos."""
    tr = _matriz_desde_filas(filas_train, cols_num, cols_cat)
    te = _matriz_desde_filas(filas_test, cols_num, cols_cat)

    scaler = StandardScaler()
    x_num_tr = scaler.fit_transform(tr["num"])
    x_num_te = scaler.transform(te["num"])

    ohe = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    x_cat_tr = ohe.fit_transform(tr["cat"])
    x_cat_te = ohe.transform(te["cat"])

    if any(t.strip() for t in tr["txt"]):
        tfidf = TfidfVectorizer(max_features=300, ngram_range=(1, 2))
        x_txt_tr = tfidf.fit_transform(tr["txt"]).toarray()
        x_txt_te = tfidf.transform(te["txt"]).toarray()
        x_tr = np.hstack([x_num_tr, x_cat_tr, x_txt_tr])
        x_te = np.hstack([x_num_te, x_cat_te, x_txt_te])
    else:
        x_tr = np.hstack([x_num_tr, x_cat_tr])
        x_te = np.hstack([x_num_te, x_cat_te])
    return x_tr, x_te


def _prediccion_revisor(filas):
    """Regla determinista del revisor LLM: predice 1 (No publicar) si el revisor rechazó."""
    scores = []
    for f in filas:
        presente = bool(f.get("revisor_presente"))
        aprueba = bool(f.get("revisor_sustenta")) and bool(f.get("revisor_unica_correcta"))
        scores.append(1.0 if (presente and not aprueba) else 0.0)
    arr = np.array(scores, dtype=float)
    return arr.astype(int), arr


def _modelos(seed, ratio_pos_neg):
    lista = {
        "mayoritaria": lambda: DummyClassifier(strategy="most_frequent"),
        "regresion_logistica": lambda: LogisticRegression(
            class_weight="balanced", max_iter=1000, random_state=seed
        ),
        "arbol_decision": lambda: DecisionTreeClassifier(
            max_depth=4, min_samples_leaf=5, class_weight="balanced", random_state=seed
        ),
    }
    if _xgboost_disponible():
        from xgboost import XGBClassifier

        lista["xgboost"] = lambda: XGBClassifier(
            n_estimators=50,
            max_depth=3,
            learning_rate=0.1,
            subsample=0.8,
            colsample_bytree=0.8,
            scale_pos_weight=max(1.0, ratio_pos_neg),
            eval_metric="logloss",
            random_state=seed,
        )
    return lista


def _metricas_y_bootstrap(y_true, y_pred, y_score, grupos, n_bootstrap=500, seed=42):
    """Calcula F1 y PR-AUC (clase 'No publicar' = 1) con IC 95 % por bootstrap.

    Remuestrea artículos enteros, no trivias sueltas: las del mismo artículo se
    parecen, y tratarlas como independientes daría intervalos demasiado angostos.
    """
    if len(y_true) == 0 or y_true.sum() == 0:
        return {"f1": float("nan"), "f1_ic": (float("nan"), float("nan")),
                "pr_auc": float("nan"), "pr_auc_ic": (float("nan"), float("nan"))}

    f1 = float(f1_score(y_true, y_pred, zero_division=0))
    pr = float(average_precision_score(y_true, y_score))

    if n_bootstrap <= 0:
        return {"f1": f1, "f1_ic": (f1, f1), "pr_auc": pr, "pr_auc_ic": (pr, pr)}

    rng = np.random.default_rng(seed)
    indices_por_grupo = [np.flatnonzero(grupos == g) for g in sorted(set(grupos))]
    n_grupos = len(indices_por_grupo)
    f1s, prs = [], []
    for _ in range(n_bootstrap):
        idx = np.concatenate([indices_por_grupo[g] for g in rng.integers(0, n_grupos, size=n_grupos)])
        yt = y_true[idx]
        if yt.sum() == 0 or yt.sum() == len(yt):
            continue
        f1s.append(f1_score(yt, y_pred[idx], zero_division=0))
        prs.append(average_precision_score(yt, y_score[idx]))

    def _ic(vals, punto):
        if not vals:
            return (punto, punto)
        return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))

    return {
        "f1": f1,
        "f1_ic": _ic(f1s, f1),
        "pr_auc": pr,
        "pr_auc_ic": _ic(prs, pr),
    }


def columnas(incluir_revisor=True, mezcla_brazos=False):
    """(numéricas, categóricas) de una variante; al mezclar brazos saca las que delatan el origen."""
    num = COLS_NUM_BASE + (COLS_NUM_REVISOR if incluir_revisor else [])
    excluidas = COLS_DELATAN_ORIGEN if mezcla_brazos else set()
    return [c for c in num if c not in excluidas], [c for c in COLS_CAT if c not in excluidas]


def evaluar_variante(filas, y, grupos, incluir_revisor=True, repeticiones=5, n_bootstrap=500, seed=42,
                     mezcla_brazos=False, negativos_agente=None):
    """Corre StratifiedGroupKFold repetido y devuelve métricas agregadas por modelo.

    `negativos_agente` decide si es exploratorio (preregistro §7): en la variante
    extendida los "No publicar" del baseline no cuentan para ese mínimo.
    """
    if mezcla_brazos and incluir_revisor:
        raise ValueError("Con los dos brazos no se usa el revisor: el baseline no tiene veredictos")
    n_neg = int(y.sum())
    n_grupos = len(set(grupos))
    n_splits = min(5, n_neg, n_grupos)
    if n_splits < 2:
        raise ValueError(f"Muestra insuficiente para validación agrupada (negativos={n_neg}, grupos={n_grupos})")

    cols_num, cols_cat = columnas(incluir_revisor, mezcla_brazos)
    ratio_pos_neg = (len(y) - n_neg) / max(1, n_neg)
    nombres_modelos = list(_modelos(seed, ratio_pos_neg).keys())
    if incluir_revisor:
        nombres_modelos.insert(1, "revisor_llm")

    acumulado = {
        m: {"scores": [[] for _ in range(len(y))], "preds": [[] for _ in range(len(y))]}
        for m in nombres_modelos
    }

    for rep in range(repeticiones):
        rep_seed = seed + rep
        sgkf = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=rep_seed)
        modelos_rep = _modelos(rep_seed, ratio_pos_neg)
        for train_idx, test_idx in sgkf.split(np.zeros(len(y)), y, grupos):
            y_tr, y_te = y[train_idx], y[test_idx]
            if y_tr.sum() == 0 or y_tr.sum() == len(y_tr):
                continue
            filas_tr = [filas[i] for i in train_idx]
            filas_te = [filas[i] for i in test_idx]
            x_tr, x_te = _crear_preprocesador_y_matriz(filas_tr, filas_te, cols_num, cols_cat)

            for nombre, factory in modelos_rep.items():
                modelo = factory()
                modelo.fit(x_tr, y_tr)
                pred = modelo.predict(x_te)
                if hasattr(modelo, "predict_proba"):
                    probs = modelo.predict_proba(x_te)
                    if probs.shape[1] == 2:
                        score = probs[:, 1]
                    else:
                        score = np.ones(len(y_te)) if modelo.classes_[0] == 1 else np.zeros(len(y_te))
                else:
                    score = pred.astype(float)
                for pos, idx_orig in enumerate(test_idx):
                    acumulado[nombre]["scores"][idx_orig].append(float(score[pos]))
                    acumulado[nombre]["preds"][idx_orig].append(int(pred[pos]))

            if incluir_revisor:
                pred_r, score_r = _prediccion_revisor(filas_te)
                for pos, idx_orig in enumerate(test_idx):
                    acumulado["revisor_llm"]["scores"][idx_orig].append(float(score_r[pos]))
                    acumulado["revisor_llm"]["preds"][idx_orig].append(int(pred_r[pos]))

    resultados = {}
    for nombre, datos in acumulado.items():
        # Promedio out-of-fold por trivia única para no inflar n en el bootstrap.
        indices_eval = [i for i, vals in enumerate(datos["scores"]) if vals]
        if not indices_eval:
            continue
        yt = y[indices_eval]
        ys = np.array([float(np.mean(datos["scores"][i])) for i in indices_eval], dtype=float)
        yp = np.array([int(np.mean(datos["preds"][i]) >= 0.5) for i in indices_eval], dtype=int)
        resultados[nombre] = _metricas_y_bootstrap(
            yt, yp, ys, grupos[indices_eval], n_bootstrap=n_bootstrap, seed=seed)

    revisor_con_veredicto = (
        sum(1 for f in filas if f.get("revisor_presente")) if incluir_revisor else None
    )
    return {
        "n": len(y),
        "n_neg": n_neg,
        "n_grupos": n_grupos,
        "n_splits": n_splits,
        "repeticiones": repeticiones,
        "revisor_con_veredicto": revisor_con_veredicto,
        "exploratorio": (n_neg if negativos_agente is None else negativos_agente) < MIN_NEGATIVOS,
        "modelos": resultados,
    }


def _fmt_metrica(valor, ic):
    if math.isnan(valor):
        return "n/a"
    return f"{valor:.3f} [{ic[0]:.3f}–{ic[1]:.3f}]"


def a_markdown(reportes):
    """Formatea los resultados de todas las variantes en Markdown."""
    lineas = [
        "# Clasificador \"¿publicable?\" (T6)",
        "",
        "Generado por `clasificador/entrenar.py` siguiendo `docs/preregistro.md`. "
        "Internamente se codifica **No publicar = 1** y Publicar = 0 (equivalente a evaluar la clase `0` del preregistro). "
        "Intervalos al 95 % por bootstrap de artículos completos sobre el promedio *out-of-fold* de cada trivia.",
        "",
        f"XGBoost instalado: **{'sí' if _xgboost_disponible() else 'no'}**.",
        "",
    ]
    for titulo, res in reportes:
        nota_exp = " **(exploratorio: < 40 negativos del agente)**" if res["exploratorio"] else ""
        lineas += [
            f"## {titulo}{nota_exp}",
            "",
            f"- Muestra: **{res['n']}** trivias ({res['n_neg']} No publicar, {res['n'] - res['n_neg']} Publicar) "
            f"en **{res['n_grupos']}** artículos.",
            f"- Validación: `StratifiedGroupKFold(n_splits={res['n_splits']})` × {res['repeticiones']} repeticiones "
            f"(agregadas por trivia única antes del bootstrap).",
            *(
                [f"- Revisor LLM con veredicto presente: **{res['revisor_con_veredicto']}/{res['n']}** trivias."]
                if res.get("revisor_con_veredicto") is not None
                else []
            ),
            "",
            "| Modelo | F1 (No publicar) [IC 95 %] | PR-AUC (No publicar) [IC 95 %] |",
            "|---|---|---|",
        ]
        for modelo, m in res["modelos"].items():
            lineas.append(
                f"| {modelo} | {_fmt_metrica(m['f1'], m['f1_ic'])} | {_fmt_metrica(m['pr_auc'], m['pr_auc_ic'])} |"
            )
        lineas.append("")

    lineas += [
        "## Limitaciones",
        "- Un solo etiquetador humano (sin acuerdo inter-anotador).",
        "- Cantidad reducida de ejemplos negativos ('No publicar'), lo que produce intervalos amplios.",
        "- La variante agente + baseline no usa deporte, largo del artículo, posición de la correcta ni revisor, "
        "porque delatan el brazo. Aun así, el resto de los rasgos permite adivinarlo (AUC 0,91 medido el 2026-12-22): "
        "esa variante no sirve para sacar conclusiones, solo la del agente.",
        "- Se excluyen `estado` y `origen` de las features; TF-IDF y escalado se ajustan solo dentro de cada fold.",
        "",
    ]
    return "\n".join(lineas)


def main():
    parser = argparse.ArgumentParser(description="Entrena y evalúa el clasificador (T6).")
    parser.add_argument("--ruta-db", type=Path, default=None)
    parser.add_argument("--salida", type=Path, default=REPORTES / "clasificador.md")
    parser.add_argument("--repeticiones", type=int, default=5)
    parser.add_argument("--bootstrap", type=int, default=500)
    args = parser.parse_args()

    combinaciones = [
        ("Brazo agente — sin revisor", True, False),
        ("Brazo agente — con revisor", True, True),
        ("Agente + baseline — sin revisor", False, False),
    ]
    reportes = []
    negativos_agente = None  # la primera variante es solo del agente
    for titulo, solo_agente, incluir_revisor in combinaciones:
        filas, y, grupos = cargar_dataset(
            args.ruta_db, solo_agente=solo_agente, incluir_revisor=incluir_revisor
        )
        if negativos_agente is None:
            negativos_agente = int(y.sum())
        res = evaluar_variante(
            filas, y, grupos,
            incluir_revisor=incluir_revisor,
            repeticiones=args.repeticiones,
            n_bootstrap=args.bootstrap,
            mezcla_brazos=not solo_agente,
            negativos_agente=negativos_agente,
        )
        reportes.append((titulo, res))

    args.salida.parent.mkdir(parents=True, exist_ok=True)
    texto = a_markdown(reportes)
    args.salida.write_text(texto, encoding="utf-8", newline="\n")
    print(texto)
    print(f"\nEscrito en {args.salida}")


if __name__ == "__main__":
    main()
