"""Configuración del agente: rutas, modelos y claves (desde .env).

Las claves nunca se imprimen ni se loguean: solo se pasan al cliente del
proveedor.
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

SKILLS = ROOT / "skills"
SKILL_SCRIPTS = SKILLS / "trivia-quality" / "scripts"
ARTICULOS = ROOT / "datos" / "articulos"
SERVIDOR_MCP = ROOT / "mcp_wikipedia" / "server.py"

# La carpeta de la skill lleva guion: sus scripts se importan por path.
for carpeta in (SKILL_SCRIPTS, ROOT):
    if str(carpeta) not in sys.path:
        sys.path.insert(0, str(carpeta))

# Modelos verificados el 2026-12-14 contra los listados de cada API.
PROVEEDOR_GEN = os.getenv("PROVEEDOR_GEN", "gemini")
PROVEEDOR_RESPALDO = os.getenv("PROVEEDOR_RESPALDO", "groq")
MODELO_GEN = os.getenv("MODELO_GEN", "gemini-3.5-flash-lite")
MODELO_RESPALDO = os.getenv("MODELO_RESPALDO", "openai/gpt-oss-120b")
MODELO_OPENROUTER = os.getenv("MODELO_OPENROUTER", "meta/muse-ember-1.1:free")
MODELOS_OPENROUTER = tuple(
    modelo.strip()
    for modelo in os.getenv(
        "MODELOS_OPENROUTER",
        "meta/muse-ember-1.1:free,liquid/lfm-3-1.7b:free,nvidia/nemotron-3.5-super-vl:free",
    ).split(",")
    if modelo.strip()
)
PROVEEDOR_REV = os.getenv("PROVEEDOR_REV", "openrouter")
MODELO_REV = os.getenv("MODELO_REV", MODELO_OPENROUTER)
MODELO_REV_RESPALDO = os.getenv("MODELO_REV_RESPALDO", MODELO_RESPALDO)
REVISION_MODO = os.getenv("REVISION_MODO", "tool")  # tool | rubrica | externa
RUBRICA_MAX_ITERACIONES = int(os.getenv("RUBRICA_MAX_ITERACIONES", "2"))


def proveedor_evaluador_distinto(proveedor_gen):
    """Elige un proveedor de revisión distinto al generador."""
    if PROVEEDOR_REV and PROVEEDOR_REV != proveedor_gen:
        return PROVEEDOR_REV
    return "groq" if proveedor_gen != "groq" else "openrouter"
REINTENTOS_GEN = int(os.getenv("REINTENTOS_GEN", "2"))
TIMEOUT_GEN = float(os.getenv("TIMEOUT_GEN", "90"))
REINTENTOS_REV = int(os.getenv("REINTENTOS_REV", "2"))
TIMEOUT_REV = float(os.getenv("TIMEOUT_REV", "60"))
PAUSA_ENTRE_CONSULTAS = float(os.getenv("PAUSA_ENTRE_CONSULTAS", "5"))
MAX_CONCURRENCIA = int(os.getenv("MAX_CONCURRENCIA", "1"))

# Texto máximo del artículo que se pasa al modelo (la copia en disco va entera).
MAX_CARACTERES_ARTICULO = int(os.getenv("MAX_CARACTERES_ARTICULO", "15000"))


def clave(nombre):
    valor = os.getenv(nombre)
    if not valor:
        raise SystemExit(f"Falta {nombre} en .env")
    return valor


def modelo_generador(proveedor=PROVEEDOR_GEN):
    if proveedor == "groq":
        from langchain_groq import ChatGroq

        return ChatGroq(
            model=MODELO_RESPALDO,
            api_key=clave("GROQ_API_KEY"),
            temperature=0.7,
            max_retries=REINTENTOS_GEN,
            timeout=TIMEOUT_GEN,
        )

    if proveedor == "openrouter":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=MODELO_OPENROUTER,
            api_key=clave("OPENROUTER_API_KEY"),
            base_url="https://openrouter.ai/api/v1",
            max_retries=REINTENTOS_GEN,
            timeout=TIMEOUT_GEN,
            extra_body={
                "models": list(MODELOS_OPENROUTER),
                "route": "fallback",
            },
        )

    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        model=MODELO_GEN,
        google_api_key=clave("GEMINI_API_KEY"),
        temperature=0.7,
        retries=REINTENTOS_GEN,  # 429/503: reintenta pocas veces para no quedar bloqueado
        request_timeout=TIMEOUT_GEN,
    )


def modelo_revisor(proveedor=PROVEEDOR_REV):
    """Crea el cliente del proveedor configurado para revisar trivias."""
    if proveedor == "openrouter":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=MODELO_REV,
            api_key=clave("OPENROUTER_API_KEY"),
            base_url="https://openrouter.ai/api/v1",
            max_retries=REINTENTOS_REV,
            timeout=TIMEOUT_REV,
            extra_body={
                "models": list(MODELOS_OPENROUTER),
                "route": "fallback",
            },
        )

    if proveedor == "groq":
        from langchain_groq import ChatGroq

        return ChatGroq(
            model=MODELO_REV_RESPALDO,
            api_key=clave("GROQ_API_KEY"),
            max_retries=REINTENTOS_REV,
            timeout=TIMEOUT_REV,
        )

    raise ValueError(f"Proveedor de revisor no soportado: {proveedor}")
