"""
Tablero de asteroides cercanos a la Tierra
API: NASA Asteroids NeoWs (https://api.nasa.gov)
Herramientas de Visualización · IDIA224 · Unidad III · UPQ
"""

from datetime import date, timedelta

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

# ---------------------------------------------------------------------------
# Configuración y paleta del curso
# ---------------------------------------------------------------------------
st.set_page_config(page_title="Asteroides cercanos a la Tierra", page_icon="☄️", layout="wide")

GRIS = "#B9C3D1"   # contexto
AZUL = "#1C4C9A"   # lo que se destaca
URL_FEED = "https://api.nasa.gov/neo/rest/v1/feed"
MAX_DIAS = 90      # rango máximo para no agotar el límite de la API

# Clases de tamaño (diámetro promedio estimado, en metros)
CORTES = [0, 25, 100, 300, 1000, float("inf")]
CLASES = ["Muy pequeño (<25 m)", "Pequeño (25–100 m)", "Mediano (100–300 m)",
          "Grande (300 m–1 km)", "Muy grande (>1 km)"]


class ErrorAPI(Exception):
    """Error al consultar la API, con un mensaje claro para el usuario."""


# ---------------------------------------------------------------------------
# Consulta a la API (con caché)
# ---------------------------------------------------------------------------
@st.cache_data(ttl=6 * 60 * 60, show_spinner=False)
def consultar_semana(inicio: str, fin: str, token: str) -> list:
    """Consulta hasta 7 días del feed de NeoWs y devuelve una lista de registros."""
    try:
        r = requests.get(
            URL_FEED,
            params={"start_date": inicio, "end_date": fin, "api_key": token},
            timeout=20,
        )
    except requests.exceptions.RequestException:
        raise ErrorAPI("No se pudo conectar con la API de la NASA. Revisa tu conexión e intenta de nuevo.")

    if r.status_code == 403:
        raise ErrorAPI("La NASA rechazó la llave (403). Revisa que el token en Secrets sea correcto.")
    if r.status_code == 429:
        raise ErrorAPI("Se agotó el límite de consultas de la API (429). Espera un rato y recarga.")
    if r.status_code != 200:
        raise ErrorAPI(f"La API respondió con un error ({r.status_code}). Intenta más tarde.")

    try:
        datos = r.json()["near_earth_objects"]
    except (ValueError, KeyError):
        raise ErrorAPI("La API respondió, pero no con el formato esperado.")

    registros = []
    for dia, asteroides in datos.items():
        for a in asteroides:
            try:
                acercamiento = a["close_approach_data"][0]
                diam = a["estimated_diameter"]["meters"]
                registros.append({
                    "id": a.get("id"),
                    "nombre": a.get("name", "").strip("()"),
                    "fecha": acercamiento.get("close_approach_date", dia),
                    "magnitud_absoluta": a.get("absolute_magnitude_h"),
                    "diametro_m": (diam["estimated_diameter_min"] + diam["estimated_diameter_max"]) / 2,
                    "velocidad_kms": acercamiento["relative_velocity"]["kilometers_per_second"],
                    "distancia_ld": acercamiento["miss_distance"]["lunar"],
                    "peligroso": a.get("is_potentially_hazardous_asteroid"),
                })
            except (KeyError, IndexError, TypeError):
                continue  # registro incompleto: se descarta
    return registros


def cargar_datos(inicio: date, fin: date, token: str) -> pd.DataFrame:
    """Parte el rango en bloques de 7 días (límite de la API) y limpia el resultado."""
    registros = []
    actual = inicio
    while actual <= fin:
        tope = min(actual + timedelta(days=6), fin)
        registros += consultar_semana(actual.isoformat(), tope.isoformat(), token)
        actual = tope + timedelta(days=1)

    df = pd.DataFrame(registros)
    if df.empty:
        return df

    # Limpieza
    for col in ["magnitud_absoluta", "diametro_m", "velocidad_kms", "distancia_ld"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    df = df.dropna(subset=["fecha", "diametro_m", "velocidad_kms", "distancia_ld"])
    df = df.drop_duplicates(subset=["id", "fecha"])
    df["peligroso"] = df["peligroso"].fillna(False).astype(bool)
    df["clase"] = pd.cut(df["diametro_m"], bins=CORTES, labels=CLASES, right=False)
    return df.sort_values("fecha").reset_index(drop=True)


def estilo(fig, titulo, eje_x, eje_y, leyenda=False):
    """Formato común: título con hallazgo, ejes con unidad, fondo limpio."""
    fig.update_layout(
        title=dict(text=titulo, font=dict(size=16)),
        xaxis_title=eje_x, yaxis_title=eje_y,
        plot_bgcolor="white", showlegend=leyenda,
        margin=dict(l=10, r=10, t=60, b=10), height=420,
        legend=dict(orientation="h", y=1.02, x=0, yanchor="bottom"),
    )
    fig.update_xaxes(showgrid=False, linecolor="#888")
    fig.update_yaxes(gridcolor="#EEF1F5", linecolor="#888")
    return fig


# ---------------------------------------------------------------------------
# Token (vive en Secrets, nunca en el código)
# ---------------------------------------------------------------------------
st.title("☄️ Asteroides que pasan cerca de la Tierra")
st.caption("Datos: NASA Asteroids NeoWs · Una distancia lunar (LD) ≈ 384,400 km")

try:
    TOKEN = st.secrets["nasa_token"]
except Exception:
    TOKEN = None

if not TOKEN or TOKEN == "AQUI_VA_TU_TOKEN":
    st.error(
        "No encontré el token de la API. Agrega la línea `nasa_token = \"...\"` en "
        "`.streamlit/secrets.toml` (en tu equipo) o en la sección **Secrets** de Streamlit Cloud."
    )
    st.stop()

# ---------------------------------------------------------------------------
# Barra lateral: controles
# ---------------------------------------------------------------------------
st.sidebar.header("Filtros")
hoy = date.today()
rango = st.sidebar.date_input(
    "Rango de fechas de acercamiento",
    value=(hoy - timedelta(days=49), hoy),
    max_value=hoy + timedelta(days=365),
    help=f"Máximo {MAX_DIAS} días para cuidar el límite de la API.",
)

if not isinstance(rango, (tuple, list)) or len(rango) != 2:
    st.info("Elige la fecha final del rango en la barra lateral.")
    st.stop()

inicio, fin = rango
if (fin - inicio).days + 1 > MAX_DIAS:
    st.warning(f"El rango elegido es de {(fin - inicio).days + 1} días. Elige como máximo {MAX_DIAS}.")
    st.stop()

with st.spinner("Consultando a la NASA..."):
    try:
        df = cargar_datos(inicio, fin, TOKEN)
    except ErrorAPI as e:
        st.error(str(e))
        st.stop()

if df.empty:
    st.warning("La API no devolvió asteroides para ese rango de fechas. Prueba con otro.")
    st.stop()

clases_sel = st.sidebar.multiselect("Clase de tamaño", CLASES, default=CLASES)
peligro = st.sidebar.radio(
    "Peligrosidad (según la NASA)",
    ["Todos", "Solo potencialmente peligrosos", "Solo no peligrosos"],
)
dist_max = float(df["distancia_ld"].max())
limite_ld = st.sidebar.slider(
    "Distancia máxima de paso (LD)", min_value=0.0, max_value=round(dist_max + 1),
    value=float(round(dist_max + 1)), step=1.0,
)

# Aplicar filtros
f = df[df["clase"].isin(clases_sel) & (df["distancia_ld"] <= limite_ld)]
if peligro == "Solo potencialmente peligrosos":
    f = f[f["peligroso"]]
elif peligro == "Solo no peligrosos":
    f = f[~f["peligroso"]]

st.sidebar.caption(f"{len(df):,} registros descargados · {len(f):,} después de filtrar")

if f.empty:
    st.warning("No hay asteroides con esos filtros. Amplía el rango o quita alguna restricción.")
    st.stop()

# ---------------------------------------------------------------------------
# Indicadores
# ---------------------------------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
mas_cercano = f.loc[f["distancia_ld"].idxmin()]
c1.metric("Asteroides", f"{len(f):,}")
c2.metric("Potencialmente peligrosos", f"{f['peligroso'].mean():.0%}", f"{int(f['peligroso'].sum())} objetos", delta_color="off")
c3.metric("Paso más cercano", f"{mas_cercano['distancia_ld']:.2f} LD", mas_cercano["nombre"], delta_color="off")
c4.metric("Velocidad media", f"{f['velocidad_kms'].mean():.1f} km/s")

st.divider()
col_a, col_b = st.columns(2)

# ---------------------------------------------------------------------------
# 1. Distribución: velocidad
# ---------------------------------------------------------------------------
with col_a:
    mediana = f["velocidad_kms"].median()
    maxima = f["velocidad_kms"].max()
    fig1 = go.Figure(go.Histogram(x=f["velocidad_kms"], nbinsx=30, marker_color=GRIS,
                                  marker_line_color="white", marker_line_width=1))
    fig1.add_vline(x=mediana, line_color=AZUL, line_width=3,
                   annotation_text=f"Mediana: {mediana:.1f} km/s",
                   annotation_font_color=AZUL, annotation_position="top right")
    estilo(fig1,
           f"La mitad pasa a menos de {mediana:.0f} km/s; el más rápido va a {maxima:.0f} km/s",
           "Velocidad relativa (km/s)", "Número de asteroides")
    st.plotly_chart(fig1, width="stretch")

# ---------------------------------------------------------------------------
# 2. Comparación: clases de tamaño
# ---------------------------------------------------------------------------
with col_b:
    conteo = f["clase"].value_counts().reindex([c for c in CLASES if c in clases_sel], fill_value=0)
    top = conteo.idxmax()
    colores = [AZUL if c == top else GRIS for c in conteo.index]
    fig2 = go.Figure(go.Bar(x=conteo.values, y=conteo.index, orientation="h",
                            marker_color=colores, text=conteo.values, textposition="outside"))
    fig2.update_yaxes(autorange="reversed")
    estilo(fig2,
           f"El grupo más común es «{top.split(' (')[0].lower()}»: {conteo[top]} de {conteo.sum()} ({conteo[top] / conteo.sum():.0%})",
           "Número de asteroides", "Clase de tamaño (diámetro estimado)")
    st.plotly_chart(fig2, width="stretch")

col_c, col_d = st.columns(2)

# ---------------------------------------------------------------------------
# 3. Relación: tamaño vs distancia de paso
# ---------------------------------------------------------------------------
with col_c:
    fig3 = go.Figure()
    for es_peligroso, color, etiqueta in [(False, GRIS, "No peligroso"),
                                          (True, AZUL, "Potencialmente peligroso")]:
        sub = f[f["peligroso"] == es_peligroso]
        if not sub.empty:
            fig3.add_trace(go.Scatter(
                x=sub["diametro_m"], y=sub["distancia_ld"], mode="markers", name=etiqueta,
                marker=dict(color=color, size=7, opacity=0.8),
                customdata=sub[["nombre"]], hovertemplate="%{customdata[0]}<br>%{x:.0f} m · %{y:.1f} LD<extra></extra>",
            ))
    if len(f) >= 3:
        # Spearman = correlación de Pearson entre los rangos (no requiere scipy)
        rho = f["diametro_m"].rank().corr(f["distancia_ld"].rank())
        if abs(rho) < 0.2:
            titulo3 = f"El tamaño casi no anticipa qué tan cerca pasa un asteroide (ρ = {rho:.2f})"
        elif rho > 0:
            titulo3 = f"Los asteroides más grandes tienden a pasar más lejos (ρ = {rho:.2f})"
        else:
            titulo3 = f"Los asteroides más grandes tienden a pasar más cerca (ρ = {rho:.2f})"
    else:
        titulo3 = "Muy pocos asteroides para medir la relación entre tamaño y distancia"
    fig3.update_xaxes(type="log")
    # La leyenda solo aparece si hay dos colores (el color sí carga información)
    estilo(fig3, titulo3, "Diámetro estimado (m, escala logarítmica)",
           "Distancia de paso (distancias lunares, LD)", leyenda=f["peligroso"].nunique() > 1)
    st.plotly_chart(fig3, width="stretch")

# ---------------------------------------------------------------------------
# 4. Evolución: acercamientos por día
# ---------------------------------------------------------------------------
with col_d:
    por_dia = f.groupby(f["fecha"].dt.date).size()
    por_dia = por_dia.reindex(pd.date_range(inicio, fin).date, fill_value=0)
    pico = por_dia.idxmax()
    fig4 = go.Figure()
    fig4.add_trace(go.Scatter(x=list(por_dia.index), y=por_dia.values, mode="lines",
                              line=dict(color=GRIS, width=2.5)))
    fig4.add_trace(go.Scatter(x=[pico], y=[por_dia[pico]], mode="markers+text",
                              marker=dict(color=AZUL, size=12), text=[f"{por_dia[pico]}"],
                              textposition="top center", textfont=dict(color=AZUL)))
    fig4.add_hline(y=por_dia.mean(), line_dash="dot", line_color="#888",
                   annotation_text=f"Promedio: {por_dia.mean():.1f}/día", annotation_position="bottom right")
    estilo(fig4,
           f"El {pico.strftime('%d/%m/%Y')} fue el día con más acercamientos: {por_dia[pico]} asteroides",
           "Fecha de acercamiento", "Asteroides por día")
    st.plotly_chart(fig4, width="stretch")

# ---------------------------------------------------------------------------
# Tabla de detalle
# ---------------------------------------------------------------------------
with st.expander("Ver los 10 pasos más cercanos"):
    tabla = f.nsmallest(10, "distancia_ld")[["nombre", "fecha", "diametro_m", "velocidad_kms", "distancia_ld", "peligroso"]]
    tabla.columns = ["Nombre", "Fecha", "Diámetro (m)", "Velocidad (km/s)", "Distancia (LD)", "Potencialmente peligroso"]
    st.dataframe(tabla.round(2), hide_index=True, width="stretch")
