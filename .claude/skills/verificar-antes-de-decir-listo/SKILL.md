---
name: verificar-antes-de-decir-listo
description: Usar antes de afirmar que algo está terminado, funciona, pasa las pruebas o que un número es correcto en el proyecto de trivias (agente, MCP, skill, base, panel, evaluación o clasificador). Define qué prueba corresponde según el cambio.
---

# Verificar antes de decir «listo»

> **NO DIGO «LISTO», «ANDA» NI «DA TAL NÚMERO» SIN HABER CORRIDO LA PRUEBA Y LEÍDO LA SALIDA EN ESTA SESIÓN.**

Si no la corrí, digo exactamente eso: «no lo verifiqué», y por qué.

## Qué prueba corresponde

Todo desde la raíz, con `venv\Scripts\python.exe`.

| Cambio | Prueba mínima |
|---|---|
| Documentación | Que las rutas, comandos y números citados existan |
| Validadores (`skills/trivia-quality/scripts/`) | `pytest` de `test_validar`, `test_duplicados` y `test_mezclar` |
| Reglas o textos de la skill `trivia-quality` | `test_skill_mcp`, y que `SKILL.md`, referencias, prompt y `config.py` digan lo mismo |
| `agente/` o `mcp_wikipedia/` | `pytest` completo con modelos falsos. Una corrida real gasta cuota: solo con OK del usuario |
| `almacen/db.py` | `pytest`, y la migración probada sobre una **copia** de `datos/trivias.db` |
| Panel (`web/`, `scripts/revisar_trivias.py`) | `node --check web/app.js`, `test_web_tarjeta`, `test_generacion_web`, `test_consistencia`. Lo visual, en el navegador |
| Métricas (`evaluacion/`) | `pytest`, regenerar con `python -m evaluacion.evaluar`, leer el diff de `reportes/` y **recalcular el número por otro camino** |
| Clasificador | `test_features` y `test_entrenar` **sin saltearse**. Entrenar con datos reales, solo con OK del usuario |
| Dependencias | `pip check` y que lo importado esté fijado en `requirements.txt` |

## Dos trampas de este proyecto

- **Los datos de prueba deben tener el formato de la base real.** El panel dejó de marcar la opción correcta porque leía
  `es_correcta` y la base guarda `correcta`.
- **El panel no recarga el código Python.** Si el servidor ya estaba abierto, hay que reiniciarlo antes de probar.

## Excusas que no valen

| Excusa | Lo que corresponde |
|---|---|
| «Debería andar» | Correr la prueba y leer la salida |
| «Pasan los tests» y hay alguno salteado | Decir cuál y por qué |
| «Está en `reportes/`, así que es correcto» | Revisar qué población entra en la cuenta |
| «Lo probé hace un rato» | Si algo cambió después, volver a probar |

## Al terminar

Decir en una línea qué se verificó, con qué comando y qué quedó sin verificar. Commit, sin push.
