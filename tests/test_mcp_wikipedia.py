"""Tests del servidor MCP con la API de Wikipedia simulada (sin red)."""

import json

import pytest
import requests

server = pytest.importorskip("server", reason="requiere mcp (pip install -r requirements.txt)")


class Respuesta:
    def __init__(self, datos=None, status=200, headers=None):
        self._datos = datos
        self.status_code = status
        self.headers = headers or {}

    def json(self):
        return self._datos


@pytest.fixture
def api(monkeypatch):
    """Cola de respuestas para _sesion.get; registra los parámetros pedidos."""
    cola, pedidos = [], []

    def get(url, params, timeout):
        pedidos.append(params)
        respuesta = cola.pop(0)
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta

    monkeypatch.setattr(server._sesion, "get", get)
    monkeypatch.setattr(server.time, "sleep", lambda s: None)
    return cola, pedidos


PAGINA = {
    "pageid": 123,
    "title": "Club Atlético Estudiantes (Olavarría)",
    "fullurl": "https://es.wikipedia.org/wiki/Club_Atl%C3%A9tico_Estudiantes_(Olavarr%C3%ADa)",
    "extract": "El Club Atlético Estudiantes es un club de Olavarría.",
    "revisions": [{"revid": 999, "parentid": 998, "timestamp": "2026-11-30T19:45:05Z"}],
}


def test_buscar_limpia_html_y_acota_limite(api):
    cola, pedidos = api
    cola.append(Respuesta({"query": {"search": [
        {"title": "Olavarría", "pageid": 1, "snippet": 'Ciudad de <span class="searchmatch">Olavarría</span> &amp; zona'},
    ]}}))
    resultados = server.buscar("Olavarría", limite=500)
    assert resultados == [{"titulo": "Olavarría", "pageid": 1, "fragmento": "Ciudad de Olavarría & zona"}]
    assert pedidos[0]["srlimit"] == server.LIMITE_MAXIMO
    assert pedidos[0]["srnamespace"] == 0


def test_buscar_vacia(api):
    with pytest.raises(server.ErrorWikipedia, match="vacía"):
        server.buscar("   ")


def test_obtener_guarda_con_revision(api, tmp_path):
    cola, pedidos = api
    cola.append(Respuesta({"query": {"pages": [PAGINA]}}))
    articulo = server.obtener("Estudiantes de Olavarría", carpeta=tmp_path)

    assert articulo["revision_id"] == 999
    assert articulo["titulo"] == PAGINA["title"]
    assert articulo["titulo_pedido"] == "Estudiantes de Olavarría"  # redirección
    assert articulo["texto"] == PAGINA["extract"]
    assert pedidos[0]["redirects"] == 1 and pedidos[0]["explaintext"] == 1

    guardados = list(tmp_path.iterdir())
    assert [p.name for p in guardados] == ["Club_Atlético_Estudiantes_(Olavarría)__rev999.json"]
    en_disco = json.loads(guardados[0].read_text(encoding="utf-8"))
    assert en_disco["revision_id"] == 999 and en_disco["texto"] == PAGINA["extract"]


def test_obtener_inexistente(api, tmp_path):
    cola, _ = api
    cola.append(Respuesta({"query": {"pages": [{"title": "Nada", "missing": True}]}}))
    with pytest.raises(server.ErrorWikipedia, match="No existe"):
        server.obtener("Nada", carpeta=tmp_path)
    assert not list(tmp_path.iterdir())


def test_reintenta_ante_429_y_luego_responde(api, tmp_path):
    cola, pedidos = api
    cola += [Respuesta(status=429, headers={"Retry-After": "1"}), Respuesta({"query": {"pages": [PAGINA]}})]
    assert server.obtener("x", carpeta=tmp_path)["revision_id"] == 999
    assert len(pedidos) == 2


def test_reintenta_ante_maxlag(api):
    cola, pedidos = api
    cola += [Respuesta({"error": {"code": "maxlag", "info": "lag"}}), Respuesta({"query": {"search": []}})]
    assert server.buscar("x") == []
    assert len(pedidos) == 2


def test_falla_clara_tras_timeouts(api):
    cola, _ = api
    cola += [requests.Timeout()] * server.REINTENTOS
    with pytest.raises(server.ErrorWikipedia, match="no respondió"):
        server.buscar("x")


def test_error_de_api_no_se_reintenta(api):
    cola, pedidos = api
    cola.append(Respuesta({"error": {"code": "badvalue", "info": "Valor inválido"}}))
    with pytest.raises(server.ErrorWikipedia, match="Valor inválido"):
        server.buscar("x")
    assert len(pedidos) == 1


def test_nombre_archivo_seguro():
    nombre = server._nombre_archivo('A/B: "C" <D>|E', 5)
    assert not any(c in nombre for c in '\\/:*?"<>| ')
    assert nombre.endswith("__rev5.json")


def test_misma_revision_no_se_reescribe(api, tmp_path):
    cola, _ = api
    cola += [Respuesta({"query": {"pages": [PAGINA]}})] * 2
    server.obtener("x", carpeta=tmp_path)
    ruta = next(tmp_path.iterdir())
    primera = ruta.read_text(encoding="utf-8")
    server.obtener("x", carpeta=tmp_path)
    assert ruta.read_text(encoding="utf-8") == primera


def test_resources_indice_y_articulo(api, tmp_path):
    cola, _ = api
    cola.append(Respuesta({"query": {"pages": [PAGINA]}}))
    server.obtener("x", carpeta=tmp_path)
    indice = server.listar_guardados(tmp_path)
    assert len(indice) == 1 and indice[0]["revision_id"] == 999
    articulo = server.leer_guardado(indice[0]["nombre"], tmp_path)
    assert articulo["texto"] == PAGINA["extract"]


def test_resource_no_sale_de_la_carpeta(tmp_path):
    (tmp_path / "afuera.json").write_text("{}", encoding="utf-8")
    carpeta = tmp_path / "articulos"
    carpeta.mkdir()
    with pytest.raises(server.ErrorWikipedia):
        server.leer_guardado("../afuera", carpeta)
    with pytest.raises(server.ErrorWikipedia):
        server.leer_guardado("no_existe", carpeta)


def test_listar_sin_carpeta(tmp_path):
    assert server.listar_guardados(tmp_path / "nada") == []


def test_prompt_incluye_reglas_de_la_skill():
    texto = server.armar_prompt("Olavarría")
    assert "«Olavarría»" in texto
    assert "obtener_articulo" in texto
    assert "Exactamente 4 opciones y una sola correcta" in texto
    assert "una o varias trivias" in texto


def test_recortar_acota_el_texto_sin_tocar_el_original():
    articulo = {"titulo": "x", "texto": "a" * 5000}
    corto = server.recortar(articulo, 2000)
    assert len(corto["texto"]) == 2000
    assert corto["texto_truncado"] is True
    assert corto["largo_total"] == 5000
    assert len(articulo["texto"]) == 5000
    assert server.recortar(articulo, 10)["texto"] == "a" * 1000  # mínimo 1000
    assert server.recortar(articulo, 9000)["texto_truncado"] is False
