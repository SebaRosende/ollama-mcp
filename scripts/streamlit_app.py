"""Panel Streamlit para validar y clasificar las trivias generadas."""

import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st


ROOT = Path(__file__).resolve().parent.parent
RESULTADOS = ROOT / "datos" / "resultados_trivia.json"
ARTICULOS = ROOT / "datos" / "wikipedia"
CATALOGO = ROOT / "datos" / "catalogo_trivias.json"

TEMAS_DEFAULT = {
    "deportes": "Deportes",
    "olavarria_zona": "Olavarría y zona",
    "argentina": "Argentina",
    "argentinos_mundo": "Argentinos del mundo",
    "cultura_geografia": "Cultura y geografía",
}
DIFICULTADES = {"facil": "Fácil", "media": "Media", "dificil": "Difícil"}
SUBTEMAS_DEFAULT = {
    "deportes": {
        "futbol": "Fútbol",
        "basquet": "Básquet",
        "automovilismo": "Automovilismo",
        "atletismo": "Atletismo",
        "boxeo": "Boxeo",
        "ciclismo": "Ciclismo",
        "hockey": "Hockey",
        "rugby": "Rugby",
        "tenis": "Tenis",
        "polo": "Polo",
        "pato": "Pato",
        "olimpico": "Olímpico",
        "paralimpico": "Paralímpico",
        "clubes": "Clubes",
        "otro": "Otro deporte",
    },
    "olavarria_zona": {
        "historia_local": "Historia local",
        "deportes_locales": "Deportes locales",
        "personajes": "Personajes",
        "localidades": "Localidades",
        "geografia": "Geografía",
        "patrimonio": "Patrimonio",
        "instituciones": "Instituciones",
        "otro": "Otro",
    },
    "argentina": {
        "historia": "Historia",
        "deportes": "Deportes",
        "cultura": "Cultura",
        "geografia": "Geografía",
        "sociedad": "Sociedad",
        "ciencia_tecnologia": "Ciencia y tecnología",
        "personajes": "Personajes",
        "otro": "Otro",
    },
    "argentinos_mundo": {
        "deportistas": "Deportistas",
        "artistas": "Artistas",
        "cientificos": "Científicos",
        "escritores": "Escritores",
        "politicos": "Políticos",
        "empresarios": "Empresarios",
        "trayectoria": "Trayectoria",
        "otro": "Otro",
    },
    "cultura_geografia": {
        "cultura": "Cultura",
        "literatura": "Literatura",
        "cine": "Cine",
        "musica": "Música",
        "arte": "Arte",
        "geografia": "Geografía",
        "patrimonio": "Patrimonio",
        "otro": "Otro",
    },
}


def cargar_catalogo():
    temas = dict(TEMAS_DEFAULT)
    subtemas = {clave: dict(valores) for clave, valores in SUBTEMAS_DEFAULT.items()}
    if CATALOGO.exists():
        try:
            guardado = json.loads(CATALOGO.read_text(encoding="utf-8"))
            temas.update(guardado.get("temas", {}))
            for clave, valores in guardado.get("subtemas", {}).items():
                subtemas.setdefault(clave, {}).update(valores)
        except (OSError, json.JSONDecodeError):
            pass
    return temas, subtemas


def guardar_catalogo(temas, subtemas):
    temporal = CATALOGO.with_suffix(".tmp")
    temporal.write_text(
        json.dumps({"temas": temas, "subtemas": subtemas}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporal.replace(CATALOGO)


def slugificar(texto):
    limpio = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    limpio = re.sub(r"[^a-zA-Z0-9]+", "_", limpio.lower()).strip("_")
    return limpio or "nuevo_tema"


TEMAS, SUBTEMAS = cargar_catalogo()


def cargar():
    if not RESULTADOS.exists():
        return []
    datos = json.loads(RESULTADOS.read_text(encoding="utf-8"))
    if not isinstance(datos, list):
        raise ValueError("resultados_trivia.json no contiene una lista")
    return datos


def guardar(datos):
    temporal = RESULTADOS.with_suffix(".streamlit.tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    temporal.replace(RESULTADOS)


def fuente(archivo):
    try:
        articulo = json.loads((ARTICULOS / archivo).read_text(encoding="utf-8"))
        return articulo.get("url")
    except (OSError, json.JSONDecodeError):
        return None


def clasificar(datos, indice, estado=None, dificultad=None, tema=None, subtema=None):
    registro = datos[indice]
    if estado is not None:
        registro["estado"] = estado
    if dificultad:
        registro["dificultad"] = dificultad
    if tema:
        registro["tema"] = tema
    if subtema is not None:
        registro["subtema"] = subtema.strip()
    registro["revisado_en"] = datetime.now(timezone.utc).isoformat()
    guardar(datos)


def eliminar_definitivamente(datos, indice):
    """Quita un registro del JSON luego de una confirmación explícita."""
    datos.pop(indice)
    guardar(datos)


st.set_page_config(page_title="Validación de trivias", page_icon="🧠", layout="wide")
st.markdown(
    """
    <style>
    .block-container { max-width: 1180px; padding-top: 1.5rem; padding-bottom: 4rem; }
    .block-container h1 { margin-top: 0; }
    [data-testid="stVerticalBlockBorderWrapper"] { border-radius: 16px; border-color: #dfe5ec; padding: .65rem .8rem; }
    [data-testid="stVerticalBlockBorderWrapper"] [data-testid="stVerticalBlock"] { gap: .5rem; }
    [data-testid="stButton"] button { width: 100%; min-height: 2.3rem; border-radius: 9px; font-weight: 600; font-size: .9rem; }
    [data-testid="stHorizontalBlock"] { align-items: end; }
    .question-file { color: #687386; font-size: .75rem; margin-bottom: -.35rem; }
    .status-pill { display: inline-block; padding: .3rem .6rem; border-radius: 999px; background: #e8eefc; color: #2457d6; font-size: .72rem; font-weight: 700; text-align: center; }
    .option-box { border: 1px solid #dfe5ec; border-radius: 9px; padding: .45rem .6rem; min-height: 2.25rem; margin-bottom: .35rem; font-size: .9rem; }
    .option-correct { border-color: #80c69e; background: #effbf4; }
    .evidence-box { border-left: 4px solid #aac0f4; padding: .1rem 0 .1rem .7rem; color: #435064; font-size: .9rem; }
    [data-testid="stVerticalBlockBorderWrapper"] h3 { font-size: 1.15rem; line-height: 1.25; margin: .2rem 0 .35rem; }
    [data-testid="stVerticalBlockBorderWrapper"] p { font-size: .9rem; }
    [class*="st-key-decision-actions-"] [data-testid="stHorizontalBlock"]:has(> div:nth-child(3)) > div:nth-child(1) [data-testid="stButton"] button { background: #198754; border-color: #198754; color: white; }
    [class*="st-key-decision-actions-"] [data-testid="stHorizontalBlock"]:has(> div:nth-child(3)) > div:nth-child(2) [data-testid="stButton"] button { background: #f0ad00; border-color: #d99a00; color: #332600; }
    [class*="st-key-decision-actions-"] [data-testid="stHorizontalBlock"]:has(> div:nth-child(3)) > div:nth-child(3) [data-testid="stButton"] button { background: #dc3545; border-color: #dc3545; color: white; }
    [class*="st-key-decision-actions-"] [data-testid="stHorizontalBlock"]:not(:has(> div:nth-child(3))) > div:nth-child(1) [data-testid="stButton"] button[kind="primary"] { background: #198754; border-color: #198754; color: white; }
    [class*="st-key-decision-actions-"] [data-testid="stHorizontalBlock"]:not(:has(> div:nth-child(3))) > div:nth-child(1) [data-testid="stButton"] button[kind="secondary"] { background: #f0ad00; border-color: #d99a00; color: #332600; }
    [class*="st-key-decision-actions-"] [data-testid="stHorizontalBlock"]:not(:has(> div:nth-child(3))) > div:nth-child(2) [data-testid="stButton"] button { background: #dc3545; border-color: #dc3545; color: white; }
    [class*="st-key-paper-actions-"] [data-testid="stHorizontalBlock"] > div:nth-child(1) [data-testid="stButton"] button { background: #198754; border-color: #198754; color: white; }
    [class*="st-key-paper-actions-"] [data-testid="stHorizontalBlock"] > div:nth-child(2) [data-testid="stButton"] button { background: #dc3545; border-color: #dc3545; color: white; }
    [class*="st-key-classification-save-"] [data-testid="stButton"] button { background: #8ed1e8; border-color: #65bddb; color: #123746; }
    </style>
    """,
    unsafe_allow_html=True,
)
st.title("🧠 Validación de trivias")
st.caption("Revisá, clasificá y aprobá las preguntas generadas automáticamente.")

datos = cargar()
estados = {
    "Validación": "validacion",
    "Aprobadas": "aprobada",
    "A revisión": "a_revision",
    "Errores": "error",
    "Eliminadas": "eliminada",
}

with st.sidebar:
    st.header("Filtros")
    vista = st.radio("Estado", list(estados), index=0)
    tema_filtro = st.selectbox("Tema", ["Todos"] + list(TEMAS.values()))

    with st.expander("Administrar temas", expanded=False):
        st.caption("Agregá categorías nuevas al catálogo.")
        nuevo_tema = st.text_input("Nuevo tema", placeholder="Ej.: Provincias argentinas", key="nuevo_tema")
        if st.button("Agregar tema", key="agregar_tema", use_container_width=True):
            nombre = nuevo_tema.strip()
            clave = slugificar(nombre)
            if not nombre:
                st.warning("Escribí un nombre para el tema.")
            elif clave in TEMAS:
                st.warning("Ese tema ya existe.")
            else:
                TEMAS[clave] = nombre
                SUBTEMAS[clave] = {"otro": "Otro"}
                guardar_catalogo(TEMAS, SUBTEMAS)
                st.success("Tema agregado.")
                st.rerun()

        tema_nuevo_subtema = st.selectbox(
            "Tema del subtema",
            list(TEMAS),
            format_func=lambda valor: TEMAS[valor],
            key="tema_nuevo_subtema",
        )
        nuevo_subtema = st.text_input(
            "Nuevo subtema",
            placeholder="Ej.: Historia ferroviaria",
            key="nuevo_subtema",
        )
        if st.button("Agregar subtema", key="agregar_subtema", use_container_width=True):
            nombre = nuevo_subtema.strip()
            clave = slugificar(nombre)
            subtemas_tema = SUBTEMAS.setdefault(tema_nuevo_subtema, {})
            if not nombre:
                st.warning("Escribí un nombre para el subtema.")
            elif clave in subtemas_tema:
                st.warning("Ese subtema ya existe para el tema elegido.")
            else:
                subtemas_tema[clave] = nombre
                guardar_catalogo(TEMAS, SUBTEMAS)
                st.success("Subtema agregado.")
                st.rerun()

    st.divider()
    total_preguntas = sum(bool(item.get("pregunta")) for item in datos if isinstance(item, dict))
    st.metric("Preguntas generadas", total_preguntas)
    st.metric("Registros", len(datos))


def coincide(item):
    estado = item.get("estado")
    filtro_estado = estados[vista]
    if filtro_estado == "validacion":
        pasa_estado = estado == "aprobada_automaticamente"
    elif filtro_estado == "aprobada":
        pasa_estado = estado in {"aprobada", "aprobada_automaticamente"}
    else:
        pasa_estado = estado == filtro_estado
    pasa_tema = tema_filtro == "Todos" or TEMAS.get(item.get("tema")) == tema_filtro
    return pasa_estado and pasa_tema


filtradas = [(indice, item) for indice, item in enumerate(datos) if isinstance(item, dict) and coincide(item)]
st.write(f"**{len(filtradas)}** trivia(s) en `{vista}`")

if not filtradas:
    st.info("No hay trivias en esta vista.")

for indice, item in filtradas:
    with st.container(border=True):
        encabezado, estado_col = st.columns([5, 1], vertical_alignment="top")
        with encabezado:
            st.markdown(f"<div class='question-file'>{item.get('archivo', 'Sin archivo')}</div>", unsafe_allow_html=True)
            st.subheader(item.get("pregunta", "Sin pregunta"))
        with estado_col:
            st.markdown(
                f"<div class='status-pill'>{item.get('estado', 'sin estado').replace('_', ' ').title()}</div>",
                unsafe_allow_html=True,
            )

        opciones = item.get("opciones", [])
        opciones_columnas = st.columns(2)
        for posicion, opcion in enumerate(opciones):
            marca = "✅" if opcion.get("correcta") else "▫️"
            clase = "option-box option-correct" if opcion.get("correcta") else "option-box"
            with opciones_columnas[posicion % 2]:
                st.markdown(
                    f"<div class='{clase}'>{marca} {opcion.get('texto', '')}</div>",
                    unsafe_allow_html=True,
                )

        with st.expander("Clasificación y fuente", expanded=True):
            meta1, meta2, meta3, meta4 = st.columns([1, 1, 1, 1])
            with meta1:
                dificultad_actual = item.get("dificultad", "")
                dificultad = st.selectbox(
                    "Dificultad", ["", *DIFICULTADES],
                    index=(["", *DIFICULTADES].index(dificultad_actual) if dificultad_actual in DIFICULTADES else 0),
                    format_func=lambda valor: "Sin definir" if not valor else DIFICULTADES[valor],
                    key=f"dificultad-{indice}",
                )
            with meta2:
                tema_actual = item.get("tema", "")
                tema = st.selectbox(
                    "Tema", ["", *TEMAS],
                    index=(["", *TEMAS].index(tema_actual) if tema_actual in TEMAS else 0),
                    format_func=lambda valor: "Sin definir" if not valor else TEMAS[valor],
                    key=f"tema-{indice}",
                )
            with meta3:
                opciones_subtema = SUBTEMAS.get(tema, {"otro": "Otro"})
                subtema_actual = item.get("subtema", "")
                valores_subtema = ["", *opciones_subtema]
                if subtema_actual and subtema_actual not in valores_subtema:
                    valores_subtema.append(subtema_actual)
                subtema = st.selectbox(
                    "Subtema",
                    valores_subtema,
                    index=valores_subtema.index(subtema_actual) if subtema_actual in valores_subtema else 0,
                    format_func=lambda valor: "Sin definir" if not valor else opciones_subtema.get(valor, valor.replace("_", " ").title()),
                    key=f"subtema-{indice}",
                )
            with meta4:
                st.write("**Fuente**")
                url = fuente(item.get("archivo", ""))
                if url:
                    st.link_button("Abrir Wikipedia", url, use_container_width=True)
                else:
                    st.caption("No disponible")

            with st.container(key=f"classification-save-{indice}"):
                if st.button("Guardar clasificación", key=f"guardar-{indice}"):
                    clasificar(datos, indice, dificultad=dificultad, tema=tema, subtema=subtema)
                    st.rerun()

        with st.expander("Explicación y evidencia"):
            st.write(item.get("explicacion", "Sin explicación"))
            st.markdown(
                f"<div class='evidence-box'>{item.get('evidencia', 'Sin evidencia')}</div>",
                unsafe_allow_html=True,
            )

        if vista == "Eliminadas":
            with st.container(key=f"paper-actions-{indice}"):
                st.markdown("**Papelera**")
                acciones = st.columns([1, 1, 2])
                if acciones[0].button("↩️ Recuperar", key=f"recuperar-{indice}", type="primary"):
                    clasificar(
                        datos,
                        indice,
                        estado="aprobada_automaticamente",
                        dificultad=dificultad,
                        tema=tema,
                        subtema=subtema,
                    )
                    st.rerun()

                if acciones[1].button("🗑️ Borrar definitivo", key=f"borrar-{indice}"):
                    eliminar_definitivamente(datos, indice)
                    st.session_state.pop("confirmar_borrado", None)
                    st.rerun()
        else:
            with st.container(key=f"decision-actions-{indice}"):
                st.markdown("**Decisión**")
                decisiones = []
                if vista != "Aprobadas":
                    decisiones.append(("Aprobada", "aprobar", "aprobada", "primary"))
                if vista != "A revisión":
                    decisiones.append(("A revisión", "revision", "a_revision", "secondary"))
                decisiones.append(("Eliminar de la trivia", "eliminar", "eliminada", "secondary"))

                acciones = st.columns(len(decisiones))
                for columna, (etiqueta, clave, nuevo_estado, tipo) in zip(acciones, decisiones):
                    with columna:
                        if st.button(etiqueta, key=f"{clave}-{indice}", type=tipo):
                            clasificar(
                                datos,
                                indice,
                                estado=nuevo_estado,
                                dificultad=dificultad,
                                tema=tema,
                                subtema=subtema,
                            )
                            st.rerun()
