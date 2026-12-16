import subprocess
from types import SimpleNamespace

from scripts import revisar_trivias


def test_generacion_se_ejecuta_con_limite_mayor_a_cinco_minutos(monkeypatch):
    job_id = "prueba"
    monkeypatch.setattr(
        revisar_trivias,
        "GENERACIONES",
        {job_id: {"job_id": job_id, "estado": "ejecutando"}},
    )
    monkeypatch.setattr(
        revisar_trivias,
        "GENERACIONES_LOCK",
        revisar_trivias.threading.Lock(),
    )
    monkeypatch.setattr(
        revisar_trivias,
        "GENERACION_ACTIVA",
        {"job_id": job_id},
    )
    llamada = {}

    def ejecutar(*args, **kwargs):
        llamada.update(kwargs)
        return SimpleNamespace(
            stdout="Generación lista: lote-20261216-123456",
            stderr="",
            returncode=0,
        )

    monkeypatch.setattr(revisar_trivias.subprocess, "run", ejecutar)

    revisar_trivias.ejecutar_generacion(job_id)

    assert llamada["timeout"] == 20 * 60
    assert revisar_trivias.GENERACIONES[job_id] == {
        "job_id": job_id,
        "estado": "terminado",
        "lote_id": "lote-20261216-123456",
    }
    assert revisar_trivias.GENERACION_ACTIVA["job_id"] is None


def test_generacion_informa_si_alcanza_el_limite(monkeypatch):
    job_id = "timeout"
    monkeypatch.setattr(
        revisar_trivias,
        "GENERACIONES",
        {job_id: {"job_id": job_id, "estado": "ejecutando"}},
    )
    monkeypatch.setattr(
        revisar_trivias,
        "GENERACIONES_LOCK",
        revisar_trivias.threading.Lock(),
    )
    monkeypatch.setattr(
        revisar_trivias,
        "GENERACION_ACTIVA",
        {"job_id": job_id},
    )

    def agotar_tiempo(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])

    monkeypatch.setattr(revisar_trivias.subprocess, "run", agotar_tiempo)

    revisar_trivias.ejecutar_generacion(job_id)

    assert revisar_trivias.GENERACIONES[job_id]["estado"] == "error"
    assert "20 minutos" in revisar_trivias.GENERACIONES[job_id]["error"]
    assert revisar_trivias.GENERACION_ACTIVA["job_id"] is None
