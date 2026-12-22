"""Tests de T1: skill trivia-quality conectada al MCP y accesible desde /skills/."""

from agente import agente as agente_mod
from agente import config


def test_skill_referencia_uso_mcp():
    skill_dir = config.SKILLS / "trivia-quality"
    skill_md = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    uso_mcp = (skill_dir / "references" / "uso_mcp.md").read_text(encoding="utf-8")

    assert "references/uso_mcp.md" in skill_md
    for token in ("buscar_articulo", "obtener_articulo", "max_caracteres", "archivo", "registrar_trivia"):
        assert token in uso_mcp


def test_system_prompt_delega_y_backend_expone_skills():
    assert "SKILL.md" in agente_mod.SYSTEM_PROMPT
    assert "references/uso_mcp.md" in agente_mod.SYSTEM_PROMPT
    assert "references/reglas.md" in agente_mod.SYSTEM_PROMPT
    assert "buscar_articulo" not in agente_mod.SYSTEM_PROMPT

    backend = agente_mod._backend()
    lectura = backend.read("/skills/trivia-quality/references/uso_mcp.md")
    assert lectura.error is None
    assert "obtener_articulo" in lectura.file_data["content"]
