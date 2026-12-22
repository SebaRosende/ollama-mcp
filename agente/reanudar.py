"""Reanuda un lote pausado por Human-in-the-loop."""

from langgraph.types import Command

from agente import config
from agente.checkpoint import abrir_checkpointer
from agente.revisor import modelo_desde_metadatos


def inferir_proveedor(modelo):
    """Deduce el proveedor a partir del nombre de modelo en metadatos."""
    if not modelo:
        return None
    bajo = modelo.lower()
    if "gemini" in bajo:
        return "gemini"
    if bajo.startswith("groq/") or modelo in {config.MODELO_RESPALDO, config.MODELO_REV_RESPALDO}:
        return "groq"
    if "/" in modelo or modelo in {config.MODELO_OPENROUTER, config.MODELO_REV}:
        return "openrouter"
    if any(k in bajo for k in ("llama", "mixtral", "gpt-oss", "qwen")):
        return "groq"
    return None


def procedencia_desde_estado(estado):
    """Devuelve (proveedor, modelo) del último mensaje AI que llamó a registrar_trivia."""
    valores = getattr(estado, "values", None) or {}
    mensajes = valores.get("messages") or []
    for mensaje in reversed(mensajes):
        llamadas = getattr(mensaje, "tool_calls", None) or []
        if any(ll.get("name") == "registrar_trivia" for ll in llamadas):
            modelo = modelo_desde_metadatos(mensaje)
            return inferir_proveedor(modelo), modelo
    return None, None


async def reanudar_lote(lote_id, tipo="approve", mensaje=None, ruta_db=None, cantidad=None):
    """Reanuda el thread del lote con una decisión HITL."""
    if tipo not in {"approve", "reject"}:
        raise ValueError("decisión HITL inválida")
    from agente.agente import crear_agente

    base_proveedores = []
    for p in (config.PROVEEDOR_GEN, "groq", "openrouter"):
        if p and p not in base_proveedores:
            base_proveedores.append(p)

    ultimo_error = None
    async with abrir_checkpointer() as checkpointer:
        agente_inspeccion, _ = await crear_agente(
            ruta_db, lote_id, checkpointer=checkpointer, proveedor=base_proveedores[0]
        )
        estado = await agente_inspeccion.aget_state(
            {"configurable": {"thread_id": lote_id}}
        )
        prov_real, modelo_real = procedencia_desde_estado(estado)
        proveedores = list(base_proveedores)
        if prov_real:
            proveedores = [prov_real, *[p for p in base_proveedores if p != prov_real]]

        pendientes = 0
        for tarea in estado.tasks:
            for interrupcion in getattr(tarea, "interrupts", ()) or ():
                valor = getattr(interrupcion, "value", {})
                pendientes += len(valor.get("action_requests", ()))
        cant = cantidad or pendientes or 1
        decisiones = []
        for _ in range(cant):
            d = {"type": tipo}
            if tipo == "reject" and mensaje:
                d["message"] = mensaje
            decisiones.append(d)

        for prov in proveedores:
            agente, _cliente = await crear_agente(
                ruta_db, lote_id, checkpointer=checkpointer,
                proveedor=prov, modelo_gen=modelo_real,
            )
            try:
                return await agente.ainvoke(
                    Command(resume={"decisions": decisiones}),
                    config={"configurable": {"thread_id": lote_id}},
                )
            except ValueError as error:
                raise ValueError(
                    f"{error} (decisiones enviadas: {len(decisiones)})"
                ) from error
            except Exception as error:
                ultimo_error = error
                continue
    raise ultimo_error
