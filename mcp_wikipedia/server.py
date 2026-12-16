"""Servidor MCP de Wikipedia en español (solo lectura, transporte stdio).

Expone los tres tipos de MCP:
- Tools:
  - buscar_articulo(consulta, limite) → lista de {titulo, pageid, fragmento}
  - obtener_articulo(titulo, max_caracteres) → {titulo, pageid, url, texto
    (acotado), largo_total, texto_truncado, revision_id, fecha_revision,
    fecha_consulta, archivo}
- Resources:
  - articulos://guardados → índice de los artículos ya obtenidos
  - articulos://guardados/{nombre} → un artículo guardado (texto y revisión)
- Prompts:
  - generar_trivia(titulo) → instrucciones de generación con las reglas de la
    skill trivia-quality (skills/trivia-quality/references/reglas.md)

Cada artículo obtenido se guarda en datos/articulos/ (o en WIKI_MCP_CARPETA)
para poder reproducir la generación con la misma revisión.

Se eligió escribir uno propio porque el servidor existente evaluado
(wikipedia-mcp 2.0.1, MIT) no expone el revision_id y trae 13 tools más
autenticación HTTP que el agente no necesita.

    python mcp_wikipedia/server.py
"""

import html
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from fastmcp import FastMCP

ROOT = Path(__file__).resolve().parent.parent
API = "https://es.wikipedia.org/w/api.php"
USER_AGENT = "TriviaWikipediaMCP/0.1 (proyecto educativo; solo lectura)"
TIMEOUT = 30
REINTENTOS = 3
LIMITE_MAXIMO = 20

CARPETA = Path(os.getenv("WIKI_MCP_CARPETA", ROOT / "datos" / "articulos"))
REGLAS = ROOT / "skills" / "trivia-quality" / "references" / "reglas.md"

mcp = FastMCP(
    "wikipedia-es",
    instructions=(
        "Wikipedia en español, solo lectura. Usá buscar_articulo para encontrar "
        "títulos y obtener_articulo para leer el texto con su revision_id."
    ),
)
_sesion = requests.Session()
_sesion.headers.update({"User-Agent": USER_AGENT})


class ErrorWikipedia(Exception):
    """Error con mensaje pensado para que lo lea el agente."""


def _consultar(parametros):
    """GET a la API con reintentos ante 429/503/maxlag. Devuelve el JSON."""
    parametros = {"format": "json", "formatversion": 2, "maxlag": 5, **parametros}
    for intento in range(1, REINTENTOS + 1):
        try:
            respuesta = _sesion.get(API, params=parametros, timeout=TIMEOUT)
        except requests.Timeout:
            ultimo = f"Wikipedia no respondió en {TIMEOUT} s"
        except requests.RequestException as error:
            ultimo = f"No se pudo conectar con Wikipedia: {type(error).__name__}"
        else:
            if respuesta.status_code in (429, 503):
                ultimo = f"Wikipedia respondió {respuesta.status_code} (saturada)"
                espera = respuesta.headers.get("Retry-After", "")
                time.sleep(min(int(espera), 30) if espera.isdigit() else 2 * intento)
                continue
            if respuesta.status_code != 200:
                raise ErrorWikipedia(f"Wikipedia respondió HTTP {respuesta.status_code}")
            datos = respuesta.json()
            if "error" in datos:
                if datos["error"].get("code") == "maxlag":
                    ultimo = "Wikipedia pidió esperar (maxlag)"
                    time.sleep(2 * intento)
                    continue
                raise ErrorWikipedia(f"Error de la API: {datos['error'].get('info', datos['error'])}")
            return datos
        if intento < REINTENTOS:
            time.sleep(2 * intento)
    raise ErrorWikipedia(f"{ultimo} (tras {REINTENTOS} intentos)")


def _limpiar_fragmento(fragmento):
    return html.unescape(re.sub(r"<[^>]+>", "", fragmento or "")).strip()


def _nombre_archivo(titulo, revision_id):
    seguro = re.sub(r'[\\/:*?"<>|\s]+', "_", titulo).strip("_")[:120]
    return f"{seguro}__rev{revision_id}.json"


def buscar(consulta, limite=10):
    consulta = (consulta or "").strip()
    if not consulta:
        raise ErrorWikipedia("La consulta está vacía")
    limite = max(1, min(int(limite), LIMITE_MAXIMO))
    datos = _consultar({
        "action": "query",
        "list": "search",
        "srsearch": consulta,
        "srlimit": limite,
        "srnamespace": 0,
    })
    return [
        {
            "titulo": r["title"],
            "pageid": r["pageid"],
            "fragmento": _limpiar_fragmento(r.get("snippet")),
        }
        for r in datos.get("query", {}).get("search", [])
    ]


def obtener(titulo, carpeta=None):
    titulo = (titulo or "").strip()
    if not titulo:
        raise ErrorWikipedia("El título está vacío")
    datos = _consultar({
        "action": "query",
        "prop": "extracts|info|revisions",
        "explaintext": 1,
        "inprop": "url",
        "rvprop": "ids|timestamp",
        "redirects": 1,
        "titles": titulo,
    })
    paginas = datos.get("query", {}).get("pages", [])
    if not paginas or paginas[0].get("missing") or paginas[0].get("invalid"):
        raise ErrorWikipedia(f"No existe el artículo «{titulo}» en Wikipedia en español")
    pagina = paginas[0]
    texto = pagina.get("extract") or ""
    if not texto.strip():
        raise ErrorWikipedia(f"El artículo «{pagina['title']}» no tiene texto")
    revision = (pagina.get("revisions") or [{}])[0]

    articulo = {
        "titulo": pagina["title"],
        "pageid": pagina["pageid"],
        "url": pagina.get("fullurl"),
        "texto": texto,
        "revision_id": revision.get("revid"),
        "fecha_revision": revision.get("timestamp"),
        "fecha_consulta": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "fuente": "Wikipedia en español",
    }
    if titulo != pagina["title"]:
        articulo["titulo_pedido"] = titulo

    carpeta = Path(carpeta or CARPETA)
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / _nombre_archivo(articulo["titulo"], articulo["revision_id"])
    # Misma revisión = mismo texto: se conserva la primera copia (y su fecha).
    if not ruta.exists():
        ruta.write_text(json.dumps(articulo, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        articulo["archivo"] = ruta.relative_to(ROOT).as_posix()
    except ValueError:
        articulo["archivo"] = str(ruta)
    return articulo


@mcp.tool()
def buscar_articulo(consulta: str, limite: int = 10) -> list[dict]:
    """Busca artículos en Wikipedia en español.

    Devuelve hasta `limite` resultados (máximo 20) con titulo, pageid y un
    fragmento del texto donde aparece la consulta.
    """
    return buscar(consulta, limite)


TEXTO_MAXIMO_DEFECTO = 15000


def recortar(articulo, max_caracteres):
    """Copia del artículo con el texto acotado (la copia en disco queda entera).

    Los artículos largos (Messi, Maradona) superan los 100 000 caracteres y
    agotan la cuota de tokens de los planes gratuitos.
    """
    max_caracteres = max(1000, int(max_caracteres))
    texto = articulo["texto"]
    resultado = dict(articulo)
    resultado["largo_total"] = len(texto)
    resultado["texto_truncado"] = len(texto) > max_caracteres
    resultado["texto"] = texto[:max_caracteres]
    return resultado


@mcp.tool()
def obtener_articulo(titulo: str, max_caracteres: int = TEXTO_MAXIMO_DEFECTO) -> dict:
    """Obtiene el texto plano de un artículo de Wikipedia en español.

    Sigue redirecciones. Devuelve titulo, url, texto (los primeros
    `max_caracteres`, mínimo 1000), largo_total, texto_truncado, revision_id,
    fecha_revision, fecha_consulta y `archivo` (ruta donde quedó guardada la
    copia local completa, para reproducir con la misma revisión).
    """
    return recortar(obtener(titulo), max_caracteres)


def listar_guardados(carpeta=None):
    carpeta = Path(carpeta or CARPETA)
    if not carpeta.exists():
        return []
    indice = []
    for ruta in sorted(carpeta.glob("*.json")):
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        indice.append({
            "nombre": ruta.stem,
            "titulo": datos.get("titulo"),
            "revision_id": datos.get("revision_id"),
            "fecha_consulta": datos.get("fecha_consulta"),
            "caracteres": len(datos.get("texto", "")),
        })
    return indice


def leer_guardado(nombre, carpeta=None):
    carpeta = Path(carpeta or CARPETA).resolve()
    ruta = (carpeta / f"{nombre}.json").resolve()
    # Defensa extra además de la de FastMCP: no salir de la carpeta.
    if ruta.parent != carpeta or not ruta.exists():
        raise ErrorWikipedia(f"No hay un artículo guardado con nombre «{nombre}»")
    return json.loads(ruta.read_text(encoding="utf-8"))


def armar_prompt(titulo):
    reglas = REGLAS.read_text(encoding="utf-8")
    return (
        f"Generá una o varias trivias a partir del artículo de Wikipedia «{titulo}», según la cantidad de hechos distintos y verificables que tenga.\n\n"
        "1. Obtené el texto con la tool obtener_articulo (no uses otra fuente).\n"
        "2. Seguí estas reglas al pie de la letra:\n\n"
        f"{reglas}\n\n"
        "3. Respondé solo con el JSON pedido, sin texto adicional."
    )


@mcp.resource("articulos://guardados", mime_type="application/json")
def recurso_indice() -> list[dict]:
    """Índice de los artículos ya obtenidos (nombre, título, revision_id)."""
    return listar_guardados()


@mcp.resource("articulos://guardados/{nombre}", mime_type="application/json")
def recurso_articulo(nombre: str) -> dict:
    """Un artículo guardado, con el texto exacto de la revisión usada."""
    return leer_guardado(nombre)


@mcp.prompt
def generar_trivia(titulo: str) -> str:
    """Instrucciones para generar una trivia de un artículo con las reglas de
    la skill trivia-quality."""
    return armar_prompt(titulo)


if __name__ == "__main__":
    mcp.run(transport="stdio", show_banner=False)
