import streamlit as st
from datetime import datetime
from pathlib import Path

def cargar_css_cuestionarios():
    ruta_css = Path(__file__).parent.parent / "assets" / "css" / "pruebas.css"
    if ruta_css.exists():
        with open(ruta_css, "r", encoding="utf-8") as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

def render(paciente_seleccionado, eb):
    cargar_css_cuestionarios()

    st.markdown("## Clasificación Funcional NYHA")
    st.caption(f"Paciente: **{paciente_seleccionado}**")
    nyha_opcion = st.radio(
        "Seleccione la Clase Funcional según sintomatología (Criterio Médico):",
        options=[
            "Clase I: Sin síntomas ni limitación de la actividad física normal.",
            "Clase II: Limitación leve de actividad física. La actividad normal causa fatiga, palpitaciones o disnea.",
            "Clase III: Limitación marcada de actividad física. Cómodos solo en reposo.",
            "Clase IV: Incapacidad para cualquier actividad sin incomodidad. Síntomas en reposo."
        ],
        key=f"nyha_select_{paciente_seleccionado}"
    )
    
    st.markdown("---")
    st.markdown("#### Datos de Soporte: Prueba 6MWT (EXPERIMENTAL)")
    
    clave_distancia = f"distancia_6mwt_{paciente_seleccionado}"
    tiene_registro_previo = clave_distancia in st.session_state

    if not tiene_registro_previo:
        st.warning(
            "⚠️ **Sin datos del test 6MWT registrados en esta sesión.** "
            "Para vincular la distancia recorrida a esta evaluación, visualiza primero la prueba en el apartado de **Análisis de Marcha**."
        )

    distancia_previa = st.session_state.get(clave_distancia, 0.0)

    distancia_6mwt = st.number_input(
        "Distancia registrada en test 6MWT (metros):",
        min_value=0.0, 
        max_value=1000.0, 
        value=float(distancia_previa), 
        step=10.0,
        disabled=True,
        key=f"input_6mwt_{paciente_seleccionado}",
        help="Valor de solo lectura extraído automáticamente de la prueba 6MWT."
    )

    col_left, col_center, col_right = st.columns([1, 2, 1])

    with col_center:
        if st.button("Guardar Clasificación NYHA", type="primary", key="btn_save_nyha", use_container_width=True):
            clase_corta = nyha_opcion.split(':')[0]
                        
            usuario_logueado = st.session_state.get('usuario_activo', 'Usuario').capitalize()
            
            eb.guardar_evaluacion_clinica(
                paciente_id=paciente_seleccionado,
                tipo_cuestionario="NYHA",
                autor=usuario_logueado,
                respuestas={"6mwt_ref_m": distancia_6mwt},
                resultado_clase=clase_corta
            )
            
            st.toast("Clasificación NYHA guardada correctamente.")

    if st.button("Volver a inicio", key="btn_back_nyha", type="secondary"):
            st.session_state.vista_actual = "dashboard"
            st.rerun()