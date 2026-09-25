import streamlit as st
from pathlib import Path

def cargar_css():
    ruta_css = Path(__file__).resolve().parent.parent / "assets" / "css" / "login.css"

        
    if ruta_css.exists():
        with open(ruta_css, "r", encoding="utf-8") as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

def login_screen():
    cargar_css()
    
    st.markdown("<br>", unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns([1, 1.2, 1])
    with col2:
        ruta_logo = Path(__file__).resolve().parent.parent / "assets" / "images" / "logo.png"
        if not ruta_logo.exists():
            ruta_logo = Path(__file__).resolve().parent.parent / "assests" / "images" / "logo.png"

        if ruta_logo.exists():
            _, col_img, _ = st.columns([1, 2, 1])
            with col_img:
                st.image(str(ruta_logo), use_container_width=True)

        st.markdown(
            """
            <div style="text-align: center; margin-bottom: 1.5rem; margin-top: -10px;">
                <h1 style="color: #1e293b; font-size: 2.1rem; font-weight: 700; margin-bottom: 0.3rem;">Acceso a la Plataforma ICFEp</h1>
                <p style="color: #64748b; font-size: 0.95rem;">Por favor, introduzca sus credenciales clínicas para acceder.</p>
            </div>
            """, 
            unsafe_allow_html=True
        )
        
        with st.form("login_form"):
            usuario = st.text_input("Usuario / ID Profesional")
            password = st.text_input("Contraseña", type="password")
            submit_button = st.form_submit_button("Iniciar Sesión", use_container_width=True)
            
            if submit_button:
                if usuario in ["admin", "medico", "clinico"] and password == "icfep2026":
                    st.session_state.logged_in = True
                    st.session_state.usuario_activo = usuario
                    st.success("Autenticación exitosa.")
                    st.rerun()
                else:
                    st.error("Usuario o contraseña incorrectos.")

    st.markdown("<br><br><br><br>", unsafe_allow_html=True)
    st.markdown(
        """
        <div style="text-align: center; color: #64748b; font-size: 0.82rem; padding: 0 2rem;">
            <b>Aviso legal / Exención de responsabilidad:</b> Esta aplicación es un prototipo desarrollado 
            exclusivamente con fines educativos y de investigación en el marco de un Trabajo de Fin de Grado (TFG) 
            de la Universidad de Málaga. No constituye una herramienta de diagnóstico clínico oficial ni un dispositivo médico certificado.
        </div>
        """,
        unsafe_allow_html=True
    )