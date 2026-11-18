import streamlit as st
from datetime import datetime
from pathlib import Path

def cargar_css_cuestionarios():
    """Carga los estilos CSS para los cuestionarios."""
    ruta_css = Path(__file__).parent.parent / "assets" / "css" / "pruebas.css"
    if ruta_css.exists():
        with open(ruta_css, "r", encoding="utf-8") as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

def render(paciente_seleccionado, eb):
    cargar_css_cuestionarios()

    st.markdown("## Cuestionario KCCQ-12 (Kansas City)")
    st.caption(f"Evaluación para: **{paciente_seleccionado}**")
    st.markdown("---")

    # Opciones extraídas exactamente de las imágenes originales
    opciones_lim = [
        "Extremadamente limitado/a", "Bastante limitado/a", "Moderadamente limitado/a", 
        "Ligeramente limitado/a", "Nada limitado/a", "Limitado/a por otras razones o no realicé esta actividad"
    ]
    
    opciones_frec_hinchazon = [
        "Todas las mañanas", "3 o más veces por semana pero no todos los días", 
        "1-2 veces por semana", "Menos de una vez por semana", "Nunca en las últimas 2 semanas"
    ]
    
    opciones_frec_sintomas = [
        "Todo el tiempo", "Varias veces al día", "Al menos una vez al día", 
        "3 o más veces por semana pero no todos los días", "1-2 veces por semana", 
        "Menos de una vez por semana", "Nunca en las últimas 2 semanas"
    ]
    
    opciones_frec_dormir = [
        "Todas las noches", "3 o más veces por semana pero no todas las noches", 
        "1-2 veces por semana", "Menos de una vez por semana", "Nunca en las últimas 2 semanas"
    ]
    
    opciones_calidad_vida = [
        "Extremadamente", "Bastante", "Moderadamente", "Ligeramente", "Para nada"
    ]
    
    opciones_satisfaccion = [
        "Completamente insatisfecho/a", "Bastante insatisfecho/a", "Algo satisfecho/a", 
        "Bastante satisfecho/a", "Completamente satisfecho/a"
    ]

    key_respuestas = f"kccq_respuestas_{paciente_seleccionado}"
    if key_respuestas not in st.session_state:
        st.session_state[key_respuestas] = {}

    respuestas_guardadas = st.session_state[key_respuestas]

    def obtener_indice(opciones, clave, indice_defecto):
        valor_previo = respuestas_guardadas.get(clave)
        if valor_previo in opciones:
            return opciones.index(valor_previo)
        return indice_defecto

    with st.form(key=f"form_kccq_{paciente_seleccionado}"):
        st.markdown("#### 1. Limitación Física")
        k_1a = st.selectbox("a. Ducharse/bañarse:", opciones_lim, index=obtener_indice(opciones_lim, "k_1a", 4))
        k_1b = st.selectbox("b. Caminar una cuadra en terreno plano:", opciones_lim, index=obtener_indice(opciones_lim, "k_1b", 4))
        k_1c = st.selectbox("c. Correr o apresurarse (como para alcanzar el autobús):", opciones_lim, index=obtener_indice(opciones_lim, "k_1c", 4))
        
        st.markdown("---")
        st.markdown("#### 2. Frecuencia de Síntomas")
        k_2 = st.selectbox("Hinchazón de pies/piernas al despertarse:", opciones_frec_hinchazon, index=obtener_indice(opciones_frec_hinchazon, "k_2", 4))
        k_3 = st.selectbox("Limitación por fatiga:", opciones_frec_sintomas, index=obtener_indice(opciones_frec_sintomas, "k_3", 6))
        k_4 = st.selectbox("Limitación por falta de aire:", opciones_frec_sintomas, index=obtener_indice(opciones_frec_sintomas, "k_4", 6))
        k_5 = st.selectbox("Dormir sentado/a o con 3 almohadas por falta de aire:", opciones_frec_dormir, index=obtener_indice(opciones_frec_dormir, "k_5", 4))

        st.markdown("---")
        st.markdown("#### 3. Calidad de Vida y Limitación Social")
        k_6 = st.selectbox("Limitación para disfrutar de la vida:", opciones_calidad_vida, index=obtener_indice(opciones_calidad_vida, "k_6", 4))
        k_7 = st.selectbox("Satisfacción si viviera con IC el resto de su vida:", opciones_satisfaccion, index=obtener_indice(opciones_satisfaccion, "k_7", 4))
        
        st.markdown("---")
        st.markdown("#### 4. Interferencia en el Estilo de Vida")
        k_8a = st.selectbox("a. Pasatiempos, actividades recreativas:", opciones_lim, index=obtener_indice(opciones_lim, "k_8a", 4))
        k_8b = st.selectbox("b. Trabajar o hacer tareas de la casa en general:", opciones_lim, index=obtener_indice(opciones_lim, "k_8b", 4))
        k_8c = st.selectbox("c. Ir a visitar a familiares o amigos:", opciones_lim, index=obtener_indice(opciones_lim, "k_8c", 4))

        if st.form_submit_button("Guardar Cuestionario KCCQ-12", type="primary", use_container_width=True):
            st.session_state[key_respuestas] = {
                "k_1a": k_1a, "k_1b": k_1b, "k_1c": k_1c,
                "k_2": k_2, "k_3": k_3, "k_4": k_4, "k_5": k_5,
                "k_6": k_6, "k_7": k_7,
                "k_8a": k_8a, "k_8b": k_8b, "k_8c": k_8c
            }

            usuario_logueado = st.session_state.get('usuario_activo', 'Usuario').capitalize()

            # Guardamos la evaluación utilizando la estructura relacional recomendada previamente
            eb.guardar_evaluacion_clinica(
                paciente_id=paciente_seleccionado,
                tipo_cuestionario="KCCQ-12",
                autor=usuario_logueado,
                respuestas=st.session_state[key_respuestas]
            )
            
            st.toast("Cuestionario KCCQ-12 registrado correctamente.")

    if st.button("Volver a inicio", key="btn_back_kccq", type="secondary"):
        st.session_state.vista_actual = "dashboard"
        st.rerun()