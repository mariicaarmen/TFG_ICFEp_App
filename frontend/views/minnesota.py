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

    st.markdown("## Cuestionario MLHFQ (Minnesota)")
    st.caption(f"Evaluación para: **{paciente_seleccionado}** ")
    
    st.markdown("""
    **Instrucciones: (Escala de 0: No afecta, a 5: Mucho)** 
    
    Señale en qué medida la insuficiencia cardíaca le ha impedido a su paciente vivir como quería durante el último mes al...
    
    """)
    st.markdown("---")

    preguntas_mlhfq = [
        "1. ¿Causarle hinchazón en las piernas, tobillos o pies?",
        "2. ¿Obligarle a descansar o tumbarse durante el día?",
        "3. ¿Dificultarle el caminar o subir escaleras?",
        "4. ¿Dificultarle las tareas del hogar o del jardín?",
        "5. ¿Dificultarle los desplazamientos fuera de casa?",
        "6. ¿Dificultarle el dormir bien por la noche?",
        "7. ¿Dificultarle las relaciones o actividades con amigos o familiares?",
        "8. ¿Dificultarle el trabajo o sus actividades laborales?",
        "9. ¿Dificultarle la práctica de sus aficiones o deportes?",
        "10. ¿Afectar a su vida sexual?",
        "11. ¿Obligarle a comer menos cantidad o modificar sus comidas?",
        "12. ¿Causarle falta de aire (disnea)?",
        "13. ¿Hacer que se sienta cansado o con fatiga?",
        "14. ¿Obligarle a ingresar o permanecer en el hospital?",
        "15. ¿Generarle gastos económicos relacionados con su salud?",
        "16. ¿Producirle efectos secundarios por los medicamentos?",
        "17. ¿Hacerle sentir que es una carga para su familia o amigos?",
        "18. ¿Hacerle sentir que pierde el control sobre su vida?",
        "19. ¿Causarle preocupación o ansiedad?",
        "20. ¿Dificultarle la concentración o la memoria?",
        "21. ¿Hacerle sentir triste, desanimado o deprimido?"
    ]

    key_respuestas = f"mlhfq_respuestas_{paciente_seleccionado}"
    if key_respuestas not in st.session_state:
        st.session_state[key_respuestas] = {}

    respuestas_guardadas = st.session_state[key_respuestas]

    respuestas = {}
    score_total = 0

    with st.form(key=f"form_mlhfq_{paciente_seleccionado}"):
        for idx, preg in enumerate(preguntas_mlhfq):
            clave_q = f"Q{idx+1}"
            val_inicial = respuestas_guardadas.get(clave_q, 0)

            val = st.slider(
                preg, 
                min_value=0, 
                max_value=5, 
                value=val_inicial, 
                key=f"mlhfq_{paciente_seleccionado}_q_{idx}"
            )
            respuestas[clave_q] = val
            score_total += val
        
        st.markdown(f"### **Puntuación Total MLHFQ: {score_total} / 105**")
        
        if st.form_submit_button("Guardar Cuestionario MLHFQ", type="primary", use_container_width=True):
            st.session_state[key_respuestas] = respuestas

            usuario_logueado = st.session_state.get('usuario_activo', 'Usuario').capitalize()

            eb.guardar_evaluacion_clinica(
                paciente_id=paciente_seleccionado,
                tipo_cuestionario="MLHFQ",
                autor=usuario_logueado,
                respuestas=respuestas,
                puntuacion_total=score_total
            )
            
            st.toast("Cuestionario MLHFQ guardado.")

    if st.button("Volver a inicio", key="btn_back_mlhfq", type="secondary"):
        st.session_state.vista_actual = "dashboard"
        st.rerun()