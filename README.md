# ☄️ Asteroides que pasan cerca de la Tierra

Tablero en Streamlit que consume la API **NASA Asteroids NeoWs** (https://api.nasa.gov).
Herramientas de Visualización · IDIA224 · Unidad III · UPQ

**App publicada:** https://tablero-asteroides-hyemgeqgjr9mbod5rehvxv.streamlit.app/

## Qué muestra
- **Controles:** rango de fechas (vuelve a consultar la API), clase de tamaño, peligrosidad y distancia máxima de paso.
- **Indicadores:** número de asteroides, % potencialmente peligrosos, paso más cercano y velocidad media.
- **Gráficas:**
  | Tipo | Pregunta |
  |---|---|
  | Distribución | ¿Qué tan rápido pasan? ¿Hay casos extremos? |
  | Comparación | ¿Qué clase de tamaño es la más común? |
  | Relación | ¿Los asteroides más grandes pasan más cerca o más lejos? |
  | Evolución | ¿Cuántos acercamientos hubo cada día? |

## Correr en tu equipo
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
mkdir -p .streamlit
cp secrets.toml.ejemplo .streamlit/secrets.toml   # y pon tu llave real ahí
streamlit run app.py
```

La llave se pide gratis en https://api.nasa.gov. **No se sube al repositorio**: vive en
`.streamlit/secrets.toml` (ignorado por git) y, al publicar, en la sección *Secrets* de Streamlit Cloud.
