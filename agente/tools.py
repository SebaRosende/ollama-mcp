"""Tools locales del agente: validar y registrar trivias en la base.

`registrar_trivia` es el único punto de escritura del agente. Aplica la skill
trivia-quality por código (estructura, evidencia, duplicados), mezcla las
opciones si pasa y guarda SIEMPRE, también las rechazadas con su motivo.
"""

import hashlib
import json
from pathlib import Path

from langchain_core.tools import tool

from agente import config
from almacen import db
from duplicados import UMBRAL_DEFECTO, buscar_duplicado, preguntas_de
from mezclar import mezclar_trivia
from validar import validar_trivia
from agente import revisor


def leer_articulo(archivo):
    """Lee la copia local completa que guardó el MCP (datos/articulos/...)."""
    ruta_archivo = Path(archivo)
    if not ruta_archivo.is_absolute() and len(ruta_archivo.parts) == 1:
        ruta = config.ARTICULOS / ruta_archivo
    else:
        ruta = config.ROOT / ruta_archivo
    ruta = ruta.resolve()
    if config.ARTICULOS.resolve() not in ruta.parents:
        raise ValueError(f"El archivo {archivo!r} no está en datos/articulos/")
    if not ruta.exists():
        raise ValueError(f"No existe {archivo!r}: obtené el artículo con obtener_articulo")
    return json.loads(ruta.read_text(encoding="utf-8"))


def _familia_versiones(conn, trivia_id):
    """Ids de la misma cadena de versiones para no detectar un autorrepetido."""
    relaciones = {
        registro["id"]: registro.get("version_de")
        for registro in db.listar_trivias(conn)
    }
    familia = {trivia_id}
    while True:
        nuevas = {
            id_
            for id_, padre_id in relaciones.items()
            if id_ in familia or padre_id in familia
        }
        nuevas.update(
            padre_id
            for id_, padre_id in relaciones.items()
            if id_ in familia and padre_id
        )
        if nuevas <= familia:
            return familia
        familia.update(nuevas)


def _id_trivia(lote_id, archivo, pregunta):
    clave = f"{lote_id}|{archivo}|{pregunta}"
    return "agente-" + hashlib.sha1(clave.encode("utf-8")).hexdigest()[:12]


def _motivo(veredicto, duplicado):
    motivos = list(veredicto["errores_estructura"])
    if not veredicto["evidencia"]:
        motivos.append("la evidencia no aparece textual en el artículo")
    if duplicado["duplicada"]:
        motivos.append(f"duplicada ({duplicado['similitud']:.0%}) de: {duplicado['contra']}")
    return "; ".join(motivos) or None


def evaluar_y_guardar(
    conn, trivia, archivo, tema_id=None, lote_id=None, origen="agente",
    proveedor_gen=None, version_de=None,
):
    """Lógica de registrar_trivia, sin LLM (testeable). Devuelve un resumen."""
    articulo = leer_articulo(archivo)
    if not isinstance(trivia, dict):
        raise ValueError("La trivia tiene que ser un objeto JSON")

    veredicto = validar_trivia(trivia, articulo["texto"])
    registros = db.listar_trivias(conn)
    familia = _familia_versiones(conn, version_de) if version_de else set()
    existentes = preguntas_de(r for r in registros if r["id"] not in familia)
    pregunta = trivia.get("pregunta") or ""
    duplicado = (
        buscar_duplicado(pregunta, existentes, UMBRAL_DEFECTO) if pregunta
        else {"duplicada": False, "similitud": 0.0, "contra": None}
    )
    veredicto["duplicado"] = not duplicado["duplicada"]
    veredicto["similitud_max"] = duplicado["similitud"]

    pasa = veredicto["estructura"] and veredicto["evidencia"] and veredicto["duplicado"]
    if pasa:
        trivia = mezclar_trivia(trivia)  # la posición la decide el código
    correctas = [i for i, o in enumerate(trivia.get("opciones") or [])
                 if isinstance(o, dict) and o.get("correcta") is True]

    tema = db.obtener_tema(conn, tema_id) if tema_id is not None else None
    registro = {
        "id": _id_trivia(lote_id, archivo, pregunta),
        "origen": origen,
        "lote_id": lote_id,
        "archivo": Path(archivo).name,
        "titulo": articulo.get("titulo"),
        "url": articulo.get("url"),
        "revision_id": articulo.get("revision_id"),
        "tema_id": tema_id,
        "categoria": trivia.get("categoria"),
        "tema": trivia.get("tema"),
        "subtema": trivia.get("subtema"),
        "deporte": tema["deporte"] if tema else trivia.get("subtema"),
        "pregunta": pregunta or None,
        "opciones": trivia.get("opciones"),
        "correcta_idx": trivia.get("correcta_idx") if pasa else (correctas[0] if len(correctas) == 1 else None),
        "evidencia": trivia.get("evidencia"),
        "explicacion": trivia.get("explicacion"),
        "proveedor_gen": proveedor_gen or config.PROVEEDOR_GEN,
        "modelo_gen": {
            "groq": config.MODELO_RESPALDO,
            "openrouter": config.MODELO_OPENROUTER,
        }.get(proveedor_gen or config.PROVEEDOR_GEN, config.MODELO_GEN),
        "veredicto_codigo": veredicto,
        # "pendiente" = pasó el código y espera revisor + decisión humana.
        "estado": "pendiente" if pasa else "rechazada",
        "motivo_rechazo": None if pasa else _motivo(veredicto, duplicado),
        "dificultad_llm": trivia.get("dificultad"),
        "semilla": trivia.get("semilla") if pasa else None,
        "version_de": version_de,
    }
    db.guardar_trivia(conn, registro)
    return {
        "id": registro["id"],
        "estado": registro["estado"],
        "motivo_rechazo": registro["motivo_rechazo"],
        "veredicto_codigo": veredicto,
    }


def crear_tools(ruta_db=None, lote_id=None, proveedor_gen=None, version_de=None):
    """Tools ligadas a una base y a un lote."""

    @tool
    def registrar_trivia(trivia_json: str, archivo: str, tema_id: int) -> str:
        """Valida por código y guarda una trivia generada (también si falla).

        Args:
            trivia_json: la trivia como JSON, con el formato de
                references/reglas.md (pregunta, opciones, evidencia, ...).
            archivo: el campo `archivo` que devolvió obtener_articulo
                (datos/articulos/...). La evidencia se compara con ese texto.
            tema_id: el id del tema asignado.

        Devuelve el estado (pendiente | rechazada), el motivo y el veredicto.
        Si queda rechazada podés generar otra trivia nueva para ese tema.
        """
        try:
            trivia = json.loads(trivia_json)
        except json.JSONDecodeError as e:
            print(f"  [registrar_trivia error] JSON inválido: {e}", flush=True)
            return json.dumps({"error": f"JSON inválido: {e}"}, ensure_ascii=False)
        conn = db.conectar(ruta_db)
        try:
            resultado = evaluar_y_guardar(
                conn, trivia, archivo, tema_id, lote_id,
                proveedor_gen=proveedor_gen,
                version_de=version_de,
            )
        except ValueError as e:
            print(f"  [registrar_trivia error] {e}", flush=True)
            return json.dumps({"error": str(e)}, ensure_ascii=False)
        finally:
            conn.close()
        return json.dumps(resultado, ensure_ascii=False)

    @tool
    def revisar_trivia(trivia_id: str) -> str:
        """Revisa una trivia pendiente y guarda el veredicto."""
        conn = db.conectar(ruta_db)
        try:
            registro = db.obtener_trivia(conn, trivia_id)
            if not registro:
                return json.dumps({"error": "trivia no encontrada"}, ensure_ascii=False)
            articulo = leer_articulo(registro["archivo"])
            veredicto, proveedor_rev, modelo_rev = revisor.revisar_trivia_con_metadatos(
                registro, articulo
            )
            db.guardar_veredicto_revisor(
                conn, trivia_id, veredicto, modelo_rev, proveedor_rev
            )
            estado = "a_revision" if veredicto["sustenta_respuesta"] and veredicto["unica_correcta"] else "rechazada"
            return json.dumps(
                {"id": trivia_id, "estado": estado, "veredicto_revisor": veredicto},
                ensure_ascii=False,
            )
        except Exception as error:
            return json.dumps({"error": f"falló el revisor: {type(error).__name__}"}, ensure_ascii=False)
        finally:
            conn.close()

    return [registrar_trivia, revisar_trivia]
