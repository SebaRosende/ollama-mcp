# Plan de auditoría completa del agente de trivias (permanente)

Creado el 2026-12-22, adaptado del plan de `depo-app`. El plan no cambia con cada auditoría: los resultados van a un informe
aparte en `docs/auditorias/`. Del original se conservan el método, la gravedad y el formato del informe. Se quitaron PWA,
SEO, Core Web Vitals y AWS, que acá no aplican, y se agregaron datos, evaluación, agente y ML, que son el centro del TP.

## 1. Cómo se usa

- **Pedido:** «auditoría, bloque N» o «auditoría completa» (los 6 bloques, en orden).
- **Antes de empezar se anota:** fecha, rama, commit, cantidad de trivias y de etiquetas. Sin eso no se puede comparar.
- **Informe:** `docs/auditorias/AAAA-MM-DD-informe.md`, con una sección por bloque (§9). Se guarda al cerrar cada bloque.

| Cuándo | Qué |
|---|---|
| Antes de entregar o compartir el repo | Los 6 bloques |
| Antes de entrenar o de publicar números en el informe del TP | Bloques 1 y 2 |
| Cambio en `agente/`, `mcp_wikipedia/` o `skills/` | Bloque 3 |
| Cambio en `web/` o `scripts/revisar_trivias.py` | Bloque 4 |
| Cambio en dependencias, claves o antes de un push | Bloque 5 |

## 2. Reglas

1. **Solo lectura.** Se audita y se informa; el usuario elige qué se arregla. La base se abre con `mode=ro`
   (`db.conectar()` no sirve: crea tablas y migra).
2. **Sin gastar cuota:** ninguna llamada real a un LLM sin autorización.
3. **Sin secretos:** no se lee `.env`. Al buscar claves en el historial se muestran archivos, nunca valores.
4. **Evidencia en cada hallazgo:** archivo y línea, o consulta y resultado. Lo que no se pudo mirar va como «no verificado».
5. **Recalcular, no creerle al reporte:** cada número de `reportes/` se vuelve a calcular desde la base por otro camino.
6. **No repetir:** antes se leen `retomar.md` y el informe anterior. Lo dado por resuelto se vuelve a comprobar.
7. **No es error lo que el usuario decidió** (no limpiar `checkpoints.db`, no medir consultas por trivia, SPEC local).
8. No se tocan `datos/resultados_trivia.json` ni las etiquetas humanas.

## 3. Bloque 1 · Datos y etiquetas

- [ ] **Integridad:** `quick_check`, `foreign_key_check`, y mismos ids en `trivias.db` y `trivias.jsonl`.
- [ ] **Nada se pierde:** ids de exports anteriores (historial de git) que ya no están.
- [ ] **Estados coherentes:** ninguna trivia rechazada por código quedó activa; el estado IA no fue pisado por la decisión humana.
- [ ] **Evidencia:** revalidar contra la copia local todas las no rechazadas.
- [ ] **Repetidas:** pares con el mismo hecho entre las no rechazadas.
- [ ] **Calidad de las opciones:** correcta más larga que el resto, respuesta dentro del enunciado, datos «actuales».
- [ ] **Etiquetado:** qué veía el usuario al etiquetar, ritmo entre etiquetas, motivos usados y ronda de consistencia.
- [ ] **Procedencia:** proveedor y modelo reales; cuántos registros son confiables.

## 4. Bloque 2 · Evaluación y clasificador

- [ ] **Hipótesis H1–H3 (SPEC §5):** cada una con su prueba, su n y su conclusión. ¿Los datos permiten responderla?
- [ ] **Comparación justa entre brazos:** mismos artículos, mismo criterio de etiquetado y mismo alcance.
- [ ] **Población correcta en cada métrica:** por ejemplo, la posición de la correcta solo sobre trivias mezcladas.
- [ ] **Revisor contra humano:** ¿juzgan lo mismo? ¿Hay etiquetas de lo que el revisor rechaza?
- [ ] **Preregistro:** lo que se corre coincide con `docs/preregistro.md`; los desvíos se declaran.
- [ ] **Fugas:** ninguna variable permite deducir `origen`, `estado` o la etiqueta. TF-IDF y escalado, dentro de cada fold.
- [ ] **Incertidumbre:** los intervalos respetan la agrupación por artículo; con < 40 negativos del agente, exploratorio.
- [ ] **Reproducible:** `python -m evaluacion.evaluar` y `python -m clasificador.entrenar` regeneran los reportes.

## 5. Bloque 3 · Agente, MCP y skill

- [ ] **MCP:** solo lectura, tools mínimas, errores claros, reintentos y `revision_id` guardado.
- [ ] **Skill:** `SKILL.md`, referencias, prompt y código dicen lo mismo (límites, criterios, nombres de tools).
- [ ] **Todo se guarda**, también lo rechazado, con motivo.
- [ ] **Aprobación humana:** `interrupt_on` pausa, y la aprobación automática solo guarda; nunca publica.
- [ ] **Revisor:** proveedor distinto del generador, artículo completo y veredicto persistido en los dos modos (`tool` y `rubrica`).
- [ ] **Fallas de proveedor:** cambio de proveedor, esperas y reanudación sin duplicar ni perder trivias.
- [ ] **Texto malicioso en un artículo:** qué podría hacer el agente con sus tools si le hiciera caso.

## 6. Bloque 4 · Panel de revisión

- [ ] **La tarjeta muestra lo necesario para decidir**, con la opción correcta marcada, y no muestra el veredicto antes.
- [ ] **Recorridos:** publicar, no publicar con cada motivo, reabrir, eliminar, generar otra versión, reanudar un lote.
- [ ] **Acciones destructivas:** piden confirmación y dejan rastro.
- [ ] **Servidor:** solo `127.0.0.1`, control de `Origin`/`Host`, entrada validada y errores sin datos internos.
- [ ] **Concurrencia:** panel, `agente.lotes` y `agente.revisar` a la vez.
- [ ] **Uso:** teclado, foco, contraste y estados de carga, vacío y error.

## 7. Bloque 5 · Seguridad, dependencias y operación

- [ ] **Secretos:** patrones de claves en el historial; `.env` y `*.db` nunca versionados; logs sin claves.
- [ ] **Dependencias:** todo lo importado está fijado en `requirements.txt`; instalación en un entorno limpio; vulnerabilidades.
- [ ] **Terceros:** las skills y servidores instalados fueron revisados y se usan.
- [ ] **Copias:** se puede reconstruir la base desde lo versionado, **y se probó**.
- [ ] **Pruebas:** `pytest` en verde, qué se saltea y qué partes no tienen pruebas.
- [ ] **Deuda, hasta 10:** código sin uso, documentos viejos y archivos grandes.

## 8. Bloque 6 · Entrega del TP

- [ ] **Consignas y observaciones del profesor:** cada una, respondida y con dónde se ve.
- [ ] **`README.md`:** alguien que clona el repo puede instalar y correr sin ayuda.
- [ ] **`docs/informe.md`:** cada número sale de `reportes/`, con n, intervalo y límites.
- [ ] **Coherencia** entre SPEC, preregistro, `retomar.md`, informe y código.
- [ ] **Licencia:** atribución a Wikipedia (CC BY-SA) con enlace a la revisión.

## 9. Informe

**Gravedad:** `Crítico` (invalida un resultado del TP, pierde datos o expone una clave) · `Alto` (antes de entregar) ·
`Medio` (declararlo en el informe o arreglarlo después) · `Bajo` (cuando se toque esa parte).

```
# Auditoría AAAA-MM-DD
Rama y commit / trivias y etiquetas / bloques hechos:
## Resumen (hasta 10 renglones: qué decidir primero)
## Bloque N
| Id | Gravedad | Qué pasa y qué afecta | Evidencia | Arreglo propuesto | Esfuerzo (S/M/L) | Estado |
Revisado y bien:
No verificado (y qué falta):
## Comparado con la anterior: resueltos / siguen / nuevos
```

Ids: `AUD-AAAAMMDD-nn`. Un arreglo se cierra cuando se vuelve a correr **el mismo control** que lo encontró.

## 10. Skills: cuál usar en cada bloque

| Skill | Dónde está | Para qué | Bloque |
|---|---|---|---|
| `code-review` | Claude Code | Errores en un cambio o en una ruta | 3, 4 |
| `security-review` | Claude Code | Cambios pendientes de la rama, antes del push | 5 |
| `simplify` | Claude Code | Limpieza posterior; no busca errores y aplica cambios | 5 |
| `run` | Claude Code | Levantar el panel y probar los recorridos | 4 |
| `dataviz` | Claude Code | Gráficos del informe | 6 |
| `skill-creator` | Claude Code | Medir si `trivia-quality` se activa y se cumple | 3 |
| `trivia-quality` | `skills/` | Es del agente, no de auditoría; sus validadores sirven para revalidar datos | 1 |

**Adaptadas de `depo-app`, en `.claude/skills/`** (separadas de `skills/`, que es la carpeta que lee el agente de trivias):
- `verificar-antes-de-decir-listo`: qué prueba corresponde a cada cambio. Todos los bloques.
- `diagnosticar-por-causa`: recorre las capas, de Wikipedia al navegador, antes de arreglar. Bloques 1 a 4.

**No adaptada:** `auditar-seguridad`: casi todo es AWS, Cognito y RDS. No conviene; sus reglas ya están en §2.

**Ya instaladas en `.agents/skills/`** (`python-pro`, `async-python-patterns`, `ml-engineer`): son genéricas. `ml-engineer` apunta a
PyTorch y servicio en producción, no a una muestra chica. No aparecen entre las skills disponibles en Claude Code.

**Propia:** `.claude/skills/auditar-trivias/` (desde el 2026-12-27), con un script de solo lectura para los controles
repetibles y el procedimiento de la auditoría completa.

## 11. Registro

| Fecha | Alcance | Informe |
|---|---|---|
| 2026-12-22 | Primera, 6 bloques (con partes no verificadas) | `docs/auditorias/2026-12-22-informe.md` |
| 2026-12-27 | 6 bloques, con clon limpio y skill `auditar-trivias` | `docs/auditorias/2026-12-27-informe.md` |
