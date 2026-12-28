# Retomar: estado del proyecto

Para retomar si se corta el chat. Se actualiza en cada paso, **en corto**: estado, decisiones y pendientes. La fuente de
verdad es `docs/SPEC_tp_seminario.md`. El detalle día por día hasta el 2026-12-28 está en [`retomar_bk.md`](retomar_bk.md).

## Estado al 2026-12-28

- **Pre-entrega subida** a GitHub (`main` y `feature/regenerar-trivia-motivo`) para el profesor (`andresdp`). Sin fecha de
  entrega definida; el formato es el repo. Lo que se commitee después no está subido.
- **Base:** 959 trivias (892 del agente, 67 baseline), 524 etiquetas y 40 de consistencia. Juego: 301 preguntas. Cola sin
  etiquetar: 235. Temas: 357 activos, 94 agotados.
- **Control de calidad:** Claude Code sacó 174 preguntas mal hechas (`docs/revision_claude.md`); se deshace desde el panel.
  Se sumaron controles por código para las nuevas.
- **Resultados:** H1 se sostiene; H2 no concluyente y en contra (79 % contra 93 %); consistencia κ = 0,23; H3 sin
  resultados. Todo en `docs/informe.md`.
- **Pruebas:** 213 pasan.

## Decisiones vigentes del usuario

- **No entrenar ni reportar el clasificador** hasta que lo pida (se corrió una vez por error; `preregistro.md` §9).
- Push solo con su autorización; commit siempre.
- No eliminar las trivias rechazadas que se reactivaron. El botón «Eliminar» queda como está.
- Pestaña «Comparación H2» oculta (`hidden` en `web/index.html`); se retoma si hace falta.
- Juego: un desafío por día, ranking local, sonidos hechos por código. Probarlo desde el celular: por ahora no.
- El revisor no suma Gemini ni un proveedor pago por ahora.
- Informe y README, breves.

## Pendientes

1. **Revisión automática:** en modo `tool` el generador no siempre llama al revisor (pasó en la última prueba real). El
   profesor pidió el middleware, que hoy sirve solo de a una trivia: falta llevarlo a lotes.
2. **Clasificador:** entrenar (cuando lo pida) y conectarlo como señal.
3. **Redacción:** nada la revisa. Con los modelos gratis no funcionó.
4. Etiquetar la cola, si quiere sumar datos (ya viene filtrada por el control de calidad).
5. Menores: 51 trivias revisadas solo con la evidencia (`datos/rerevisar_ui_ids.json`) sin volver a revisar; 9 artículos
   de la comparación H2 sin generar; proveedor y fecha de entrega a confirmar con el profesor.

6. **Error sin corregir:** si el agente guarda dos veces la misma pregunta en un lote, la segunda sale «duplicada» de sí
   misma y pisa a la válida (`agente/tools.py`, `evaluar_y_guardar`). En la base hay al menos 2 casos que parecen de esto.
7. **Middleware con `--tam 1`:** probado el 2026-12-28 sobre una copia, **no funcionó**: Gemini llegó a su límite, generó un
   modelo de respaldo chico, salieron 5 rechazadas de un solo tema y ningún veredicto quedó guardado. Sin terminar.

## Cómo se usa

```
python scripts/revisar_trivias.py    # panel: http://127.0.0.1:8000 (reiniciar si cambia el código)
python -m juego                      # juego: http://127.0.0.1:8010
python -m agente.lotes --cantidad N  # genera (gasta cuota)
python -m agente.revisar             # revisa las pendientes (gasta cuota)
python -m evaluacion.evaluar         # reportes
```

Modelos: genera `gemini-3.5-flash-lite` (plan gratis: 15 pedidos/min, 500/día); revisa OpenRouter con modelos gratis y
Groq de respaldo.

## Anotaciones

- 2026-12-28: se resumió este archivo a pedido del usuario, con copia completa en `retomar_bk.md`. Se le explicó qué es un
  middleware.
