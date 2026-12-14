import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for carpeta in (
    ROOT,
    ROOT / "skills" / "trivia-quality" / "scripts",
    ROOT / "evaluacion",
    ROOT / "mcp_wikipedia",
):
    if str(carpeta) not in sys.path:
        sys.path.insert(0, str(carpeta))
