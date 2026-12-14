"""Rutas compartidas y acceso a los validadores de la skill."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATOS = ROOT / "datos"
TRIVIAS_JSONL = DATOS / "trivias.jsonl"  # export versionable de la base
TRIVIAS_DB = DATOS / "trivias.db"  # fuente de verdad (SPEC 4.4)
REPORTES = ROOT / "reportes"
SKILL_SCRIPTS = ROOT / "skills" / "trivia-quality" / "scripts"

# La carpeta de la skill lleva guion, así que no es un paquete importable:
# se agregan sus scripts al path.
for carpeta in (SKILL_SCRIPTS, ROOT):  # ROOT: para importar el paquete almacen
    if str(carpeta) not in sys.path:
        sys.path.insert(0, str(carpeta))

# La consola de Windows usa cp1252 por defecto y no puede imprimir χ² ni →.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
