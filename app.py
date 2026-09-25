import streamlit as st
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
from frontend.views.login import login_screen

st.set_page_config(
    page_title="Plataforma de Biomarcadores Funcionales - ICFEp",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="collapsed" 
)

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "derivadas_calculadas" not in st.session_state:
    st.session_state.derivadas_calculadas = {}

if not st.session_state.logged_in:
    login_screen()
    st.stop()

top_col1, top_col2 = st.columns([8, 2])

with top_col1:
    st.caption(f"Sesión activa: **{st.session_state.get('usuario_activo', 'Usuario').capitalize()}**")

with top_col2:
    if st.button("🔒 Cerrar Sesión", key="btn_logout_top", use_container_width=True):
        st.session_state.logged_in = False
        st.session_state.clear()
        st.rerun()


pg = st.navigation(
    {
        "General": [
            st.Page("frontend/views/dashboard.py", title="Dashboard General", icon="📊"),
        ],
        "Pruebas Funcionales": [
            st.Page("frontend/views/marcha.py", title="Análisis de Marcha (4MWT/6MWT)", icon="🏃"),
            st.Page("frontend/views/equilibrio.py", title="Control Postural y Sway", icon="🎯"),
            st.Page("frontend/views/fuerza_sts.py", title="Fuerza y Potencia (STS)", icon="🦵"),
            st.Page("frontend/views/alcance_mdrt.py", title="Límites de Alcance (MDRT/LTS)", icon="📐"),
        ]
    },
    position="hidden" 
)

pg.run()