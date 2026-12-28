"""Arma datos/trivias.db desde el export versionado datos/trivias.jsonl.

    python -m almacen.importar

Pensado para un clon recién bajado. Carga los temas, las trivias y las etiquetas
humanas con su fecha. No pisa una base que ya tenga trivias. No están en el
export: la muestra sorteada de consistencia, qué temas quedaron agotados, los
lotes pausados ni el ranking del juego.

Los temas se numeran según el orden de datos/temas.csv: si se insertan filas en
el medio, las trivias quedan apuntando a otro tema (no afecta a la evaluación).
"""

from almacen import db

TEMAS = db.ROOT / "datos" / "temas.csv"


def importar(ruta_db=None, ruta_jsonl=None):
    conn = db.conectar(ruta_db, crear=True)
    try:
        db.importar_temas(conn, TEMAS)
        db.reservar_temas_comparacion(conn, db.TEMAS_COMPARACION)
        return db.importar_jsonl(conn, ruta_jsonl)
    finally:
        conn.close()


def main():
    try:
        trivias, etiquetas = importar()
    except ValueError as error:
        raise SystemExit(str(error))
    print(f"Base armada: {trivias} trivias y {etiquetas} etiquetas en datos/trivias.db")


if __name__ == "__main__":
    main()
