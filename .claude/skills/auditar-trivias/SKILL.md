---
name: auditar-trivias
description: Auditoría del proyecto de trivias (datos, etiquetas, evaluación, agente y MCP, panel, seguridad, dependencias y entrega del TP), en solo lectura y sin gastar cuota de LLM. Usar cuando se pida auditar el proyecto o un bloque, antes de compartir o entregar el repo, y antes de publicar números en el informe.
---

# auditar-trivias

El método, la gravedad y el formato del informe están en `docs/plan-auditoria-completa.md`. Esta skill dice
cómo ejecutarlo. Valen las reglas del plan: solo lectura, sin leer `.env`, sin llamadas a LLM y sin arreglar
nada que el usuario no haya pedido.

## Procedimiento

1. **Anotar el punto de partida:** fecha, rama, commit, trivias y etiquetas. Leer `retomar.md` y el último
   informe de `docs/auditorias/`: lo dado por resuelto se vuelve a comprobar.
2. **Controles por código** (bloques 1, 2, 5 y 6, y parte del 3 y el 4):
   ```
   python .claude/skills/auditar-trivias/scripts/auditar.py --salida docs/auditorias/AAAA-MM-DD-controles.md
   ```
   Cada `FALLA` o `AVISO` se abre y se mira el caso antes de anotarlo como hallazgo: el script marca, no juzga.
3. **Probar como lo recibe otra persona:** clonar el repo a una carpeta temporal, crear un entorno nuevo,
   `pip install -r requirements.txt`, `pytest`, `python -m almacen.importar`, `python -m evaluacion.evaluar` y
   `python -m juego`.
   El clon no tiene `datos/trivias.db` ni `.env`.
4. **Panel:** probar los recorridos contra una **copia** de la base (cambiar `almacen.db.RUTA_DB` y
   `RUTA_JSONL` antes de cargar `scripts/revisar_trivias.py`). Nunca contra la base real.
5. **Leer el código** de `agente/`, `mcp_wikipedia/`, `skills/`, `almacen/`, `evaluacion/`, `clasificador/`,
   `scripts/revisar_trivias.py`, `web/` y `juego/`, y compararlo con `docs/SPEC_tp_seminario.md`.
6. **Escribir el informe** en `docs/auditorias/AAAA-MM-DD-informe.md` (plan §9), con una sección de lo no
   verificado y la comparación con el anterior. Sumar la fila al registro del plan (§11).

## Cuidados
- No correr `clasificador.entrenar` sobre los datos reales si la ronda de consistencia no está completa
  (`docs/preregistro.md` §8). Sus pruebas usan datos sintéticos y sí se pueden correr.
- `evaluacion.evaluar` sobrescribe `reportes/`: para recalcular sin tocarlos, correrlo en el clon con una
  copia de la base.
- El script solo ve lo que sabe buscar. Accesibilidad del panel y del juego, y la reacción del agente ante
  texto malicioso en un artículo, necesitan un navegador o cuota.
