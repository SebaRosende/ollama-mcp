"""Genera una nueva trivia a partir de una decisión humana no publicable."""

import json
import random

from langchain_core.tools import tool
from langgraph.types import Command

from agente import config
from agente.agente import crear_agente
from agente.checkpoint import abrir_checkpointer
from agente.tools import leer_articulo
from almacen import db

ESTRATEGIAS = {
    "evidencia_no_sustenta": (
        "La evidencia no respalda la respuesta: elige otro hecho del artículo que "
        "sí esté respaldado textualmente. Si no encuentras uno, no registres una trivia."
    ),
    "ambigua": (
        "Puede tener más de una respuesta: reescribe la pregunta y las opciones para "
        "que haya exactamente una respuesta correcta."
    ),
    "obvia": (
        "Es demasiado obvia: elige un hecho verificable menos evidente del artículo "
        "y crea distractores plausibles."
    ),
    "desactualizada": (
        "El dato puede estar desactualizado: vuelve a buscar el artículo con las herramientas "
        "MCP de Wikipedia y basa la trivia en la versión actual. Si no puedes verificar "
        "un dato estable, no registres una trivia."
    ),
    "poco_interesante": (
        "No resulta interesante: elige otro hecho deportivo del mismo artículo, "
        "relevante para deportistas o personas afines al deporte."
    ),
    "redaccion": (
        "La redacción es deficiente: infiere qué parte necesita mejora y corrige el "
        "enunciado, las opciones o la explicación. Conserva el hecho correcto y usa "
        "español neutro e impersonal."
    ),
    "fuera_de_alcance": (
        "Está fuera del alcance: descarta el artículo original y usa únicamente el "
        "tema alternativo autorizado que se te proporciona."
    ),
    "otro": (
        "Aplica la corrección indicada en el comentario humano. Si no alcanza para "
        "entender qué cambiar, no registres una trivia."
    ),
}


def _tool_articulo_original(archivo):
    @tool
    def leer_articulo_original() -> str:
        """Lee la copia local del artículo que originó la trivia."""
        return json.dumps(leer_articulo(archivo), ensure_ascii=False)

    return leer_articulo_original


def _familia_prompt(trivia, motivo, comentario, tema_alternativo):
    datos = {
        "motivo_humano": motivo,
        "instruccion": ESTRATEGIAS[motivo],
        "trivia_original": {
            "titulo": trivia.get("titulo"),
            "pregunta": trivia.get("pregunta"),
            "opciones": trivia.get("opciones"),
            "correcta_idx": trivia.get("correcta_idx"),
            "evidencia": trivia.get("evidencia"),
            "explicacion": trivia.get("explicacion"),
            "tema_id": trivia.get("tema_id"),
            "tema": trivia.get("tema"),
            "subtema": trivia.get("subtema"),
            "archivo": (
                f"datos/articulos/{trivia['archivo']}"
                if trivia.get("archivo") else None
            ),
        },
        "comentario_humano": comentario,
        "tema_alternativo": tema_alternativo,
    }
    return json.dumps(datos, ensure_ascii=False)


def _prompt_sistema(motivo):
    instrucciones_fuente = (
        "Utiliza leer_articulo_original para leer el artículo guardado."
        if motivo not in {"desactualizada", "fuera_de_alcance"}
        else "Para desactualizada, obtén una versión actualizada usando Wikipedia por MCP. "
        "Para fuera_de_alcance, busca por MCP el tema alternativo autorizado."
    )
    return f"""Eres un agente que rehace una trivia deportiva rechazada por una persona.
La persona eligió un motivo; sigue la instrucción específica que aparece en el pedido.

1. Lee la skill trivia-quality y sus reglas.
2. {instrucciones_fuente}
3. Genera una sola trivia que atienda el motivo. No inventes datos.
4. Conserva la fuente factual y la cita textual requeridas; si no es posible cumplir
   el motivo con una trivia válida, explícalo y no llames a registrar_trivia.
5. Llama a registrar_trivia exactamente una vez con el JSON de trivia, la ruta de
   archivo indicada en trivia_original y el tema_id correspondiente. Usa la ruta
   completa datos/articulos/..., no solo el nombre del archivo. La tool valida y
   guarda el intento; si falla por código, también se conserva como rechazada.
6. No llames a revisar_trivia: la interfaz la dejará pendiente de revisión IA.
7. No publiques ni cambies la etiqueta humana de la trivia original.

Reglas: cuatro opciones distintas, una sola correcta, evidencia textual exacta, sin la respuesta en la pregunta ni referencias al artículo,
explicación coherente y español neutro e impersonal. Responde al final con un resumen
breve del resultado.
"""


def _tema_alternativo(conn, tema_id_original):
    db.importar_temas(conn, config.ROOT / "datos" / "temas.csv")
    temas = [t for t in db.listar_temas(conn) if t["id"] != tema_id_original]
    if not temas:
        raise ValueError("No hay temas alternativos disponibles en datos/temas.csv")
    return random.choice(temas)


def _buscar_version(conn, lote_id, version_de):
    return next(
        (
            t for t in db.listar_trivias(conn, lote_ids=[lote_id])
            if t.get("version_de") == version_de
        ),
        None,
    )


async def regenerar_trivia(trivia_id, lote_id, ruta_db=None):
    conn = db.conectar(ruta_db)
    try:
        original = db.obtener_trivia(conn, trivia_id)
        if not original:
            raise ValueError("No se encontró la trivia original")
        etiqueta = db.etiquetas(conn).get(trivia_id)
        if not etiqueta or etiqueta["publicable"]:
            raise ValueError("Solo se puede generar otra versión de una trivia marcada No publicar")
        if original.get("origen") != "agente":
            raise ValueError("Por ahora solo se pueden rehacer trivias generadas por el agente")

        motivo = etiqueta["motivo"]
        comentario = etiqueta.get("comentario")
        if motivo not in ESTRATEGIAS:
            raise ValueError("El motivo de la etiqueta no tiene una estrategia de regeneración")
        if motivo == "otro" and not (comentario or "").strip():
            raise ValueError('El motivo "Otro" requiere un comentario')

        tema_alternativo = None
        if motivo == "fuera_de_alcance":
            tema_alternativo = _tema_alternativo(conn, original.get("tema_id"))
        else:
            ruta_articulo = config.ARTICULOS / (original.get("archivo") or "")
            if not ruta_articulo.is_file():
                raise ValueError("No está disponible la copia local del artículo original")
    finally:
        conn.close()

    archivo_original = f"datos/articulos/{original['archivo']}"
    tools_adicionales = (
        []
        if motivo in {"desactualizada", "fuera_de_alcance"}
        else [_tool_articulo_original(archivo_original)]
    )
    pedido = (
        "Genera una única versión alternativa siguiendo esta información estructurada. "
        "La instrucción corresponde al motivo humano y no requiere un comentario adicional:\n"
        + _familia_prompt(original, motivo, comentario, tema_alternativo)
    )
    proveedores = tuple(dict.fromkeys((config.PROVEEDOR_GEN, config.PROVEEDOR_RESPALDO, "openrouter")))
    ultimo_error = None

    async with abrir_checkpointer() as checkpointer:
        for proveedor in proveedores:
            try:
                agente, _cliente = await crear_agente(
                    ruta_db,
                    lote_id,
                    checkpointer=checkpointer,
                    proveedor=proveedor,
                    system_prompt=_prompt_sistema(motivo),
                    tools_adicionales=tools_adicionales,
                    version_de=trivia_id,
                )
                config_thread = {"configurable": {"thread_id": lote_id}, "recursion_limit": 30}
                await agente.ainvoke(
                    {"messages": [{"role": "user", "content": pedido}]},
                    config=config_thread,
                )
                estado = await agente.aget_state(config_thread)
                decisiones = []
                for tarea in estado.tasks:
                    for interrupcion in getattr(tarea, "interrupts", ()) or ():
                        valor = getattr(interrupcion, "value", {})
                        cantidad = len(valor.get("action_requests", ())) if isinstance(valor, dict) else 0
                        decisiones.extend({"type": "approve"} for _ in range(cantidad))
                if not decisiones:
                    raise RuntimeError("El agente no propuso guardar una nueva trivia")

                await agente.ainvoke(
                    Command(resume={"decisions": decisiones}),
                    config=config_thread,
                )
                conn = db.conectar(ruta_db)
                try:
                    version = _buscar_version(conn, lote_id, trivia_id)
                    if not version:
                        raise RuntimeError("El agente no guardó la nueva versión")
                    db.exportar_jsonl(conn)
                    return {
                        "id": version["id"],
                        "estado": version["estado"],
                        "lote_id": lote_id,
                        "version_de": trivia_id,
                    }
                finally:
                    conn.close()
            except Exception as error:
                conn = db.conectar(ruta_db)
                try:
                    version = _buscar_version(conn, lote_id, trivia_id)
                    if version:
                        db.exportar_jsonl(conn)
                        return {
                            "id": version["id"],
                            "estado": version["estado"],
                            "lote_id": lote_id,
                            "version_de": trivia_id,
                            "advertencia": (
                                "La versión quedó guardada, pero falló una llamada "
                                f"posterior al modelo ({type(error).__name__})."
                            ),
                        }
                finally:
                    conn.close()
                ultimo_error = error

    raise RuntimeError(
        f"No se pudo generar otra versión ({type(ultimo_error).__name__})"
    ) from ultimo_error
