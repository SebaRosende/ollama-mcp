"""Arma el agente de trivias con create_deep_agent.

- Modelo: Gemini (generador).
- Tools: las del servidor MCP de Wikipedia (buscar_articulo, obtener_articulo)
  más la tool local registrar_trivia.
- Skill: skills/trivia-quality, montada de solo lectura en /skills/.
- Archivos de trabajo del agente: en el estado (StateBackend), no en disco.

Fase 3 (agente mínimo): un solo proveedor, sin revisor ni aprobación humana.
"""

import sys

from deepagents import FilesystemPermission, create_deep_agent
from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend
from langchain_mcp_adapters.client import MultiServerMCPClient

from agente import config
from agente.tools import crear_tools

SYSTEM_PROMPT = f"""Sos un agente que genera trivias deportivas verificables a partir de
Wikipedia en español, para una app dirigida a deportistas y personas afines al deporte.

Para CADA tema que te asignen:
1. Buscá el artículo con buscar_articulo y elegí el título que corresponde al tema.
2. Leelo con obtener_articulo (max_caracteres={config.MAX_CARACTERES_ARTICULO}).
3. Generá una o varias trivias siguiendo la skill trivia-quality: leé su SKILL.md y
   references/reglas.md antes de la primera trivia.
   Evaluá cuánta información verificable tiene el artículo. Los artículos cortos pueden
   justificar una sola trivia; los artículos extensos pueden justificar varias sobre hechos distintos.
4. Llamá a registrar_trivia con la trivia en JSON, el `archivo` que devolvió
   obtener_articulo y el tema_id. La validación y la mezcla las hace el código.
5. Si queda pendiente, llamá a revisar_trivia con su id para que el revisor configurado la revise.
6. Si queda rechazada, podés intentar otra trivia nueva para ese tema, corrigiendo
   el motivo (por ejemplo, copiar la evidencia textual del artículo).

Reglas:
- La evidencia se copia textual del artículo, sin parafrasear.
- No inventes datos; si el artículo no sirve, pasá al siguiente tema.
- Español neutro e impersonal.
- Al terminar, respondé con un resumen: tema, id y estado de cada trivia.
"""


def _backend():
    # /skills/ → la carpeta real de skills; el resto, en memoria del agente.
    return CompositeBackend(
        default=StateBackend(),
        routes={"/skills/": FilesystemBackend(root_dir=config.SKILLS, virtual_mode=True)},
    )


async def crear_agente(
    ruta_db=None, lote_id=None, checkpointer=None, proveedor=None,
    system_prompt=None, tools_adicionales=None, version_de=None,
):
    """Devuelve (agente, cliente_mcp). El cliente mantiene vivo el servidor."""
    proveedor_actual = proveedor or config.PROVEEDOR_GEN
    cliente = MultiServerMCPClient({
        "wikipedia": {
            "command": sys.executable,
            "args": [str(config.SERVIDOR_MCP)],
            "transport": "stdio",
        }
    })
    tools_mcp = await cliente.get_tools()
    agente = create_deep_agent(
        model=config.modelo_generador(proveedor_actual),
        tools=[
            *tools_mcp,
            *crear_tools(ruta_db, lote_id, proveedor_actual, version_de),
            *(tools_adicionales or []),
        ],
        system_prompt=system_prompt or SYSTEM_PROMPT,
        skills=["/skills/"],
        backend=_backend(),
        # La skill es de solo lectura para el agente.
        permissions=[FilesystemPermission(operations=["write"], paths=["/skills/**"], mode="deny")],
        interrupt_on={
            "registrar_trivia": {
                "allowed_decisions": ["approve", "reject"],
                "description": "Aprobar o rechazar el guardado de esta trivia.",
            }
        },
        checkpointer=checkpointer,
        name="trivias",
    )
    return agente, cliente
