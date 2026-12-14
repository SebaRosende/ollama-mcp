import json
import os
import re
import time
import requests
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

API = "https://es.wikipedia.org/w/api.php"
CARPETA = str(ROOT / "datos" / "wikipedia")

TEMAS = [
    "deportes Olavarría",
    "clubes deportivos Olavarría",
    "básquet Olavarría",
    "fútbol Olavarría",
    "deportistas de Olavarría",
    "historia de Olavarría",
    "deporte argentino",
    "historia del básquet argentino",
    "historia del fútbol argentino",
    "deportistas argentinos"
    ,"fútbol argentino historia clubes"
    ,"básquet argentino clubes históricos"
    ,"deporte olímpico argentino"
    ,"deporte paralímpico argentino"
    ,"atletismo argentino historia"
    ,"automovilismo argentino pilotos"
    ,"boxeo argentino campeones"
    ,"tenis argentino historia"
    ,"rugby argentino historia"
    ,"hockey argentino historia"
    ,"ciclismo argentino historia"
    ,"natación argentina deportistas"
    ,"voleibol argentino historia"
    ,"polo argentino historia"
    ,"clubes deportivos argentinos históricos"
    ,"estadios históricos de Argentina"
    ,"escritores argentinos biografías"
    ,"músicos argentinos historia"
    ,"cine argentino historia"
    ,"artistas argentinos reconocidos"
    ,"científicos argentinos biografías"
    ,"inventores argentinos"
    ,"educadores argentinos historia"
    ,"políticos argentinos historia"
    ,"ciudades históricas de Argentina"
    ,"provincias argentinas historia"
    ,"ríos de Argentina"
    ,"patrimonio cultural argentino"
    ,"inmigración en Argentina historia"
]

SESION = requests.Session()
SESION.headers.update({
    "User-Agent": "SebastianTriviaBot/1.0 (proyecto educativo)"
})

os.makedirs(CARPETA, exist_ok=True)


def consultar(parametros):
    while True:
        try:
            respuesta = SESION.get(API, params=parametros, timeout=30)

            if respuesta.status_code == 429:
                espera = respuesta.headers.get("Retry-After")
                espera = int(espera) if espera and espera.isdigit() else 300
                print(f"  Wikipedia limita las consultas. Espero {espera} segundos...")
                time.sleep(espera)
                continue

            if respuesta.status_code >= 500:
                print("  Error temporal de Wikipedia. Espero 60 segundos...")
                time.sleep(60)
                continue

            respuesta.raise_for_status()
            time.sleep(3)
            return respuesta.json()

        except requests.RequestException as error:
            print(f"  Error de conexión: {error}. Reintento en 60 segundos...")
            time.sleep(60)


def buscar_articulos(tema):
    parametros = {
        "action": "query",
        "list": "search",
        "srsearch": tema,
        "format": "json",
        "srlimit": 10,
        "maxlag": 5
    }
    return consultar(parametros)["query"]["search"]


def descargar_articulo(titulo):
    parametros = {
        "action": "query",
        "prop": "extracts",
        "explaintext": 1,
        "titles": titulo,
        "format": "json",
        "maxlag": 5
    }

    paginas = consultar(parametros)["query"]["pages"]

    for pagina in paginas.values():
        if pagina.get("extract", "").strip():
            return {
                "titulo": pagina["title"],
                "pageid": pagina["pageid"],
                "texto": pagina["extract"],
                "fuente": "Wikipedia en español",
                "url": "https://es.wikipedia.org/wiki/" +
                       requests.utils.quote(pagina["title"].replace(" ", "_"))
            }

    return None


def nombre_archivo(titulo):
    nombre = re.sub(r'[^\w-]', '_', titulo)
    return nombre[:120] + ".json"


def ejecutar():
    encontrados = {}

    print("=== BUSCANDO ARTÍCULOS ===")

    for tema in TEMAS:
        print(f"\nBuscando: {tema}")
        articulos = buscar_articulos(tema)

        for articulo in articulos:
            encontrados[articulo["title"]] = True

        print(f"  Encontrados: {len(articulos)}")

    print(f"\nArtículos únicos: {len(encontrados)}")
    print("\n=== DESCARGANDO ARTÍCULOS ===")

    descargados = 0
    existentes = 0

    for numero, titulo in enumerate(encontrados, 1):
        archivo = os.path.join(CARPETA, nombre_archivo(titulo))

        if os.path.exists(archivo):
            existentes += 1
            continue

        print(f"\n[{numero}/{len(encontrados)}] {titulo}")

        datos = descargar_articulo(titulo)

        if datos:
            with open(archivo, "w", encoding="utf-8") as f:
                json.dump(datos, f, ensure_ascii=False, indent=2)

            descargados += 1
            print("  OK: guardado")

        else:
            print("  Sin contenido disponible")

    print("\n=== PROCESO TERMINADO ===")
    print(f"Artículos nuevos: {descargados}")
    print(f"Artículos que ya existían: {existentes}")
    print(f"Carpeta: {CARPETA}")


if __name__ == "__main__":
    ejecutar()
