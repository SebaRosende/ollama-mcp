"""Prueba mínima de la fase 2: conecta al servidor MCP por stdio con
langchain-mcp-adapters, busca un tema y obtiene un artículo.

    python mcp_wikipedia/probar_cliente.py ["consulta"]
"""

import asyncio
import json
import sys
from pathlib import Path

from langchain_mcp_adapters.client import MultiServerMCPClient

SERVIDOR = Path(__file__).resolve().parent / "server.py"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def a_datos(resultado):
    """Las tools MCP devuelven bloques de contenido; se extrae el JSON."""
    if isinstance(resultado, (list, tuple)) and resultado and isinstance(resultado[0], dict) and "text" in resultado[0]:
        textos = [bloque["text"] for bloque in resultado if bloque.get("type") == "text"]
        valores = [json.loads(t) for t in textos]
        return valores[0] if len(valores) == 1 else valores
    if isinstance(resultado, str):
        return json.loads(resultado)
    return resultado


async def main(consulta):
    cliente = MultiServerMCPClient({
        "wikipedia": {
            "command": sys.executable,
            "args": [str(SERVIDOR)],
            "transport": "stdio",
        }
    })
    tools = {t.name: t for t in await cliente.get_tools()}
    print("Tools:", ", ".join(sorted(tools)))

    resultados = a_datos(await tools["buscar_articulo"].ainvoke({"consulta": consulta, "limite": 5}))
    if isinstance(resultados, dict):
        resultados = [resultados]
    print(f"\nBúsqueda «{consulta}»:")
    for r in resultados:
        print(f"  - {r['titulo']}")

    articulo = a_datos(await tools["obtener_articulo"].ainvoke({"titulo": resultados[0]["titulo"]}))
    print(f"\nArtículo: {articulo['titulo']}")
    print(f"  url:         {articulo['url']}")
    print(f"  revision_id: {articulo['revision_id']} ({articulo['fecha_revision']})")
    print(f"  texto:       {len(articulo['texto'])} caracteres")
    print(f"  guardado en: {articulo['archivo']}")

    # Resource: índice de guardados y el artículo recién obtenido.
    indice = json.loads((await cliente.get_resources("wikipedia", uris="articulos://guardados"))[0].as_string())
    print(f"\nResource articulos://guardados: {len(indice)} artículos")
    nombre = Path(articulo["archivo"]).stem
    guardado = json.loads(
        (await cliente.get_resources("wikipedia", uris=f"articulos://guardados/{nombre}"))[0].as_string()
    )
    print(f"  articulos://guardados/{nombre} → revision_id {guardado['revision_id']}")

    # Prompt: plantilla de generación con las reglas de la skill.
    mensajes = await cliente.get_prompt("wikipedia", "generar_trivia", arguments={"titulo": articulo["titulo"]})
    print(f"\nPrompt generar_trivia: {len(mensajes)} mensaje(s), {len(mensajes[0].content)} caracteres")
    print("  " + mensajes[0].content.splitlines()[0])


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "Club Atlético Estudiantes Olavarría"))
