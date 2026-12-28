# Preregistro — Clasificador "¿publicable?" (T6)

> Fecha: 2026-12-22. Registrado **antes** de entrenar o evaluar el clasificador sobre `datos/trivias.db`.

## 1. Objetivo
Predecir si una trivia generada será etiquetada como **Publicar (`1`)** o **No publicar (`0`)** en la revisión humana (`etiquetas.ronda = 'principal'`), para usar la predicción como señal previa para el LLM o para priorizar la cola humana.

## 2. Hipótesis
- **H-C1:** Un clasificador supervisado entrenado con rasgos deterministas de estructura, respuesta y texto (TF-IDF de la pregunta) supera en **PR-AUC** y **F1 de la clase "No publicar"** a la línea base de clase mayoritaria y al veredicto actual del revisor LLM.
- **H-C2:** Agregar los veredictos del revisor LLM (`revisor_presente`, `revisor_sustenta`, `revisor_unica_correcta`) aporta señal complementaria frente a usar únicamente rasgos disponibles antes de la revisión IA, aunque ambos conjuntos se reportan por separado.

## 3. Datos y control de fugas
- **Conjunto principal:** trivias con `origen = 'agente'` y etiqueta humana en `ronda = 'principal'`.
- **Conjunto extendido:** `agente + baseline`, reportado aparte.
- **Variables excluidas:** se excluyen explícitamente `estado` y `origen` como *features* para evitar fuga de información posterior al etiquetado o atajos por brazo.
- **Agrupación:** las particiones se agrupan por artículo (`titulo` / `archivo`) para evitar que preguntas del mismo artículo aparezcan simultáneamente en entrenamiento y evaluación.

## 4. Feature engineering (`clasificador/features.py`)
1. **Estructura y longitudes:** caracteres y palabras de `pregunta`, `evidencia`, `explicacion` y `articulo`; `cantidad_opciones`, `correcta_idx`.
2. **Longitud correcta vs. distractores:** longitud de la respuesta correcta, longitud promedio de los distractores y su cociente (`ratio_longitud_correcta_distractores`).
3. **Tipo de respuesta correcta:** categoría heurística (`numero`, `fecha`, `nombre`, `otro`).
4. **Similitud y validadores:** solapamiento Jaccard pregunta–evidencia, similitud máxima entre distractores, `codigo_pasa`, `codigo_sin_duplicado`, `deporte`.
5. **Texto de la pregunta:** representación TF-IDF (`TfidfVectorizer`, ajustada **exclusivamente dentro de cada fold de entrenamiento**).
6. **Variantes evaluadas:**
   - `sin_revisor`: solo rasgos previos al revisor LLM.
   - `con_revisor`: incluye `revisor_presente`, `revisor_sustenta` y `revisor_unica_correcta`.

## 5. Modelos a comparar
1. **Línea base:** clase mayoritaria (`DummyClassifier`).
2. **Revisor LLM:** regla determinista basada en el veredicto del revisor (`sustenta_respuesta and unica_correcta`).
3. **Regresión Logística** (`class_weight='balanced'`, sin ajuste fino masivo).
4. **Árbol de Decisión chico** (`max_depth=4`, `min_samples_leaf=5`, `class_weight='balanced'`).
5. **XGBoost** (opcional; solo si está instalado en el entorno).

## 6. Validación y métricas
- **Esquema:** `StratifiedGroupKFold` (`n_splits=5`, agrupado por artículo), repetido con distintas permutaciones de grupos cuando el tamaño de muestra lo permita.
- **Métricas principales (clase objetivo = "No publicar", `0`):**
  - **F1("No publicar")**
  - **PR-AUC** (Average Precision sobre la clase "No publicar")
- **Incertidumbre:** intervalos de confianza al 95 % por bootstrap sobre las predicciones *out-of-fold*.

## 7. Regla de decisión
- Dado el desbalance esperado y que al momento del preregistro el brazo `agente` cuenta con **< 40 ejemplos negativos ("No publicar")**, el experimento se declara **exploratorio**: se reportarán las métricas con sus intervalos y limitaciones (un solo etiquetador humano y pocos negativos), sin afirmar mejoras concluyentes ni optimizar hiperparámetros sobre el conjunto de prueba.

## 8. Enmiendas anteriores al entrenamiento (2026-12-22)
Decididas tras la auditoría, **antes** de entrenar o ver un resultado del clasificador con datos reales. Mandan sobre lo anterior.
1. **Variante extendida (agente + baseline):** se corre solo sin revisor, y sin `deporte`, `articulo_chars` ni `correcta_idx`, porque delatan el brazo. Con esos rasgos, una regresión logística adivinaba el origen con AUC 1,00; sin ellos, todavía 0,91. Por eso es un complemento y **no** se usa para H-C1 ni H-C2.
2. **Intervalos:** el bootstrap remuestrea artículos completos, no trivias sueltas.
3. **Exploratorio:** lo definen los negativos del brazo agente (hoy 34), también en la variante extendida.
4. **Respecto del SPEC 4.5:** no se separa un 20 % de prueba final ni se usa *random forest*. Con 34 negativos quedarían unos 7 en la prueba; se usa la validación cruzada de la sección 6.
5. **Momento:** se entrena después de la ronda de consistencia.

## 9. Registro
- **2026-12-28:** control de calidad pedido por el usuario: Claude Code sacó 173 trivias (65 sin etiquetar y 108 ya
  «Publicar»). Las etiquetas no se tocaron y las 108 etiquetadas siguen entrando al entrenamiento con su etiqueta. Las 65
  sin etiquetar ya no se van a etiquetar: desde ahora la muestra está filtrada.
- **2026-12-28:** con la ronda ya hecha, `clasificador/entrenar.py` se ejecutó una vez antes de que el usuario decidiera
  entrenar. El reporte no se versionó. Desde esa ejecución no cambiaron el método, los rasgos ni los modelos; cualquier
  cambio posterior se anota acá, porque ya habría un resultado visto.
