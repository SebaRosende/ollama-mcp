"""Checkpointer persistente de LangGraph para retomar lotes interrumpidos."""

from contextlib import asynccontextmanager

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from agente import config


@asynccontextmanager
async def abrir_checkpointer():
    """Abre el checkpointer SQLite y lo cierra al terminar el lote."""
    ruta = config.ROOT / "datos" / "checkpoints.db"
    async with AsyncSqliteSaver.from_conn_string(str(ruta)) as saver:
        yield saver
