"""Reanuda un lote pausado por Human-in-the-loop."""

from langgraph.types import Command

from agente import config
from agente.checkpoint import abrir_checkpointer


async def reanudar_lote(lote_id, tipo="approve", mensaje=None, ruta_db=None):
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
        return await agente.ainvoke(
            Command(resume={"decisions": [decision]}),
            config={"configurable": {"thread_id": lote_id}},
        )
