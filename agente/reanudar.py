"""Reanuda un lote pausado por Human-in-the-loop."""

from langgraph.types import Command

from agente import config
from agente.checkpoint import abrir_checkpointer


async def reanudar_lote(lote_id, tipo="approve", mensaje=None, ruta_db=None, cantidad=None):
    """Reanuda el thread del lote con una decisión HITL."""
    if tipo not in {"approve", "reject"}:
        raise ValueError("decisión HITL inválida")
    from agente.agente import crear_agente

    decision = {"type": tipo}
    if tipo == "reject" and mensaje:
        decision["message"] = mensaje
    async with abrir_checkpointer() as checkpointer:
        agente, _cliente = await crear_agente(
            ruta_db, lote_id, checkpointer=checkpointer
        )
        estado = await agente.aget_state(
            {"configurable": {"thread_id": lote_id}}
        )
        pendientes = 0
        for tarea in estado.tasks:
            for interrupcion in getattr(tarea, "interrupts", ()) or ():
                valor = getattr(interrupcion, "value", {})
                pendientes += len(valor.get("action_requests", ()))
        cantidad = cantidad or pendientes or 1
        decisiones = []
        for _ in range(cantidad):
            decision = {"type": tipo}
            if tipo == "reject" and mensaje:
                decision["message"] = mensaje
            decisiones.append(decision)
        try:
            return await agente.ainvoke(
                Command(resume={"decisions": decisiones}),
                config={"configurable": {"thread_id": lote_id}},
            )
        except ValueError as error:
            raise ValueError(
                f"{error} (decisiones enviadas: {len(decisiones)})"
            ) from error
