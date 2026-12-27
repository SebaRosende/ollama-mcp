# Controles de la auditoría

Generado por `.claude/skills/auditar-trivias/scripts/auditar.py` el 2026-12-27 20:52. No editar a mano.

Rama `feature/regenerar-trivia-motivo`, commit `1a6b53a`. Datos leídos de `datos/trivias.db` (solo lectura): 959 trivias, 523 etiquetas, 0 de consistencia.

Resumen: AVISO 15, FALLA 9, OK 17.

| Bloque | Control | Estado | Resultado |
|---|---|---|---|
| 1 · Datos | Integridad de la base | OK | quick_check=ok, claves foráneas rotas=0 |
| 1 · Datos | Base y export coinciden | OK | base 959, export 959, etiquetas distintas 0 |
| 1 · Datos | Trivias que desaparecieron del historial | AVISO | 3 (baseline-41eea9f6cf1d (baseline), baseline-cd8f9f52e680 (baseline), baseline-e46d3be6ee0a (baseline)) |
| 1 · Datos | Evidencia textual en las no rechazadas del agente | FALLA | 756/757; sin evidencia: agente-357f176e4935 |
| 1 · Datos | Rechazadas por código que hoy están activas | FALLA | 3, de ellas publicables: 2 (agente-d16b8d0a81b6, agente-357f176e4935) |
| 1 · Datos | Hechos repetidos entre las no rechazadas | AVISO | 11 pares con el mismo hecho, 0 preguntas idénticas; ej.: baseline-0a8188236022 / agente-15b9b21ec525 |
| 1 · Datos | La correcta es la opción más larga | OK | 138/814 = 17% [15%–20%] |
| 1 · Datos | La respuesta aparece en el enunciado | AVISO | 3 de 814 |
| 2 · Evaluación | Publicables según la persona (agente) | OK | 411/456 = 90% [87%–93%] |
| 2 · Evaluación | Publicables según la persona (baseline) | OK | 56/67 = 84% [73%–91%] |
| 2 · Evaluación | «No publicar» del agente (mínimo 40 para no ser exploratorio) | OK | 45 |
| 2 · Evaluación | Motivos de «No publicar» | AVISO | poco_interesante 29, redaccion 13, fuera_de_alcance 7, otro 6, obvia 1; nunca usados: evidencia_no_sustenta, ambigua, desactualizada |
| 2 · Evaluación | Quién etiquetó | OK | {'usuario': 523} |
| 2 · Evaluación | Mediana entre etiquetas, por día (cantidad) | AVISO | {'12-15': '5 s (85)', '12-19': '7 s (86)', '12-22': '7 s (286)', '12-23': '9 s (54)'} |
| 2 · Evaluación | Ronda de consistencia (40) | FALLA | 0 de 40; iguales 0 |
| 2 · Evaluación | Quién hizo de revisor (agente) | AVISO | {'sin revisor': 144, 'openrouter': 145, 'groq': 237, 'anthropic': 366} |
| 2 · Evaluación | Rechazos del revisor | AVISO | 11/748 = 1% [1%–3%] |
| 2 · Evaluación | Revisor del mismo proveedor que el generador | OK | 0 {} |
| 2 · Evaluación | Modelo generador registrado y confiable | AVISO | 825 de 892 son anteriores al arreglo de procedencia (no confiables); 0 sin dato |
| 2 · Evaluación | «No publicar» en total (SPEC 4.5 pide 60) | FALLA | 56 de 60 |
| 2 · Evaluación | H1: posición de la correcta (agente, mezcladas) | OK | [184, 194, 206, 179] χ²=2.24 p=0.52 |
| 2 · Evaluación | H2: mismos artículos | AVISO | 42 de 53 artículos; agente 38/48 = 79% [66%–88%]; baseline 39/42 = 93% [81%–98%]; diferencia -13.7 [-28.2, +0.3] |
| 2 · Evaluación | H2: revisor del brazo agente | AVISO | {'anthropic': 48} |
| 3 · Agente | Subagente `revisor` declarado (SPEC 4.3) | FALLA | no hay `subagents=`: el revisor es una tool que llama al LLM directamente |
| 3 · Agente | Skill y código dicen el mismo máximo de caracteres | AVISO | código 15000; skill ['25000'] |
| 4 · Panel | Control de Origin/Host en el panel | AVISO | no hay ningún control |
| 5 · Seguridad | .env y bases sin versionar | OK | ninguno versionado |
| 5 · Seguridad | .env nunca estuvo en el historial | OK | 0 commits |
| 5 · Seguridad | Claves con forma de Google en el historial | OK | ninguna |
| 5 · Seguridad | Claves con forma de Groq en el historial | OK | ninguna |
| 5 · Seguridad | Claves con forma de OpenRouter en el historial | OK | ninguna |
| 5 · Seguridad | Claves con forma de OpenAI en el historial | OK | ninguna |
| 5 · Seguridad | Todo lo importado está en requirements.txt | OK | sí |
| 6 · Entrega | Artículos fuente versionados (agente, datos/articulos/) | OK | 429 de 429 |
| 6 · Entrega | Artículos fuente versionados (baseline, datos/wikipedia/) | AVISO | 0 de 67 |
| 6 · Entrega | La base se puede reconstruir desde el export (evaluar.py y juego) | FALLA | solo existe exportar_jsonl |
| 6 · Entrega | docs/informe.md | FALLA | no existe |
| 6 · Entrega | LICENSE | AVISO | no existe |
| 6 · Entrega | README describe lo que hay | FALLA | no menciona: agente.lotes, agente.revisar, clasificador, juego, evaluacion.evaluar, deepagents |
| 6 · Entrega | Documentos citados que no están en el repo | AVISO | docs/SPEC_tp_seminario.md → docs/informe.md; docs/plan-auditoria-completa.md → docs/auditorias/AAAA-MM-DD-informe.md; docs/plan-auditoria-completa.md → docs/informe.md; retomar.md → docs/SPEC_etapa_final.md; retomar.md → docs/fuentes_datina.md; retomar.md → docs/informe.md |
| 6 · Entrega | La rama por defecto del remoto está al día | FALLA | origin/main está 72 commits atrás de HEAD |
