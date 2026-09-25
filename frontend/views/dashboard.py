import streamlit as st
import pandas as pd
import json
from pathlib import Path
from datetime import datetime
import backend.biomarcadores as eb
import base64
from frontend.views import nyha, minnesota, kansas_city

ruta_base = Path(__file__).resolve().parent.parent
ruta_icono = ruta_base / "assets" / "images" / "icono.png"

if "vista_actual" not in st.session_state:
    st.session_state.vista_actual = "dashboard"

try:
    df_pacientes = eb.obtener_lista_pacientes()
except Exception as e:
    st.error(f"Error al conectar con la base de datos: {e}")
    st.stop()

if df_pacientes.empty:
    st.warning("No se encontraron pacientes registrados.")
    st.stop()

lista_ids = df_pacientes['PK_ID_paciente'].unique().tolist()

if "paciente_seleccionado" not in st.session_state:
    st.session_state.paciente_seleccionado = lista_ids[0]

paciente_seleccionado = st.session_state.paciente_seleccionado

img_src = None

if ruta_icono.exists():
    with open(ruta_icono, "rb") as f:
        encoded_img = base64.b64encode(f.read()).decode("utf-8")
        img_src = f"data:image/png;base64,{encoded_img}"
        

if st.session_state.vista_actual == "view_nyha":
    nyha.render(paciente_seleccionado, eb)

elif st.session_state.vista_actual == "view_mlhfq":
    minnesota.render(paciente_seleccionado, eb)

elif st.session_state.vista_actual == "view_kccq":
    kansas_city.render(paciente_seleccionado, eb)

else:
    
    def cargar_css():
        ruta_css = Path(__file__).resolve().parent.parent / "assets" / "css" / "dashboard.css"
        if ruta_css.exists():
            with open(ruta_css, "r", encoding="utf-8") as f:
                st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

    cargar_css()

    col_titulo, col_selector = st.columns([6.5, 3.5], gap="large")

    with col_titulo:
        st.title("Portal Clínico de Evaluación Cinemática")
        st.markdown("""
            <p style='color: #475569; font-size: 0.95rem; margin-top: -5px; line-height: 1.4;'>
                Plataforma web para la extracción, análisis cinemático y provisión de biomarcadores biomecánicos 
                en pacientes con <b>Insuficiencia Cardíaca con Fracción de Eyección Preservada (ICFEp)</b>. 
                Sistema de soporte a la decisión clínica instrumentado mediante cámaras de profundidad (<i>Azure Kinect</i>) 
                y validación cruzada en el marco del estudio <b>FUNNEL+</b>.
            </p>
        """, unsafe_allow_html=True)

    with col_selector:
        index_actual = lista_ids.index(paciente_seleccionado) if paciente_seleccionado in lista_ids else 0
        paciente_seleccionado = st.selectbox(
            "PACIENTE ACTIVO:", 
            options=lista_ids,
            index=index_actual,
            key="selector_paciente_top"
        )
        st.session_state.paciente_seleccionado = paciente_seleccionado

    info_paciente = df_pacientes[df_pacientes['PK_ID_paciente'] == paciente_seleccionado].iloc[0]
    st.session_state.info_paciente = info_paciente

    nombre = info_paciente.get('Nombre', 'Nombre no registrado')
    edad = info_paciente.get('Edad', 'N/A')
    sexo = info_paciente.get('Sexo', 'N/A')
    diagnostico = info_paciente.get('Diagnostico', 'Sin diagnóstico registrado')

    st.markdown("---")

    try:
        notas_paciente = eb.obtener_historial_notas_paciente(paciente_seleccionado)
    except Exception:
        notas_paciente = []

    rol_usuario = str(st.session_state.get('usuario', '')).lower()
    usuario_activo = str(st.session_state.get('usuario_activo', '')).lower()
    ROLES_PERMITIDOS = ['medico', 'médico', 'clinico', 'clínico', 'doctor']
    es_medico_o_clinico = rol_usuario in ROLES_PERMITIDOS or usuario_activo in ROLES_PERMITIDOS

    with st.container(border=True):
        col_icono, col_info, col_botones = st.columns([1.2, 5.8, 2.5], gap="medium")
        
        with col_icono:
            st.markdown(f"""
                <div style='text-align: center; padding-top: 5px;'>
                    <img src='{img_src}' style='width: 125px; height: 125px; border-radius: 50%; object-fit: cover; border: 2px solid #cbd5e1;'>
                </div>
            """, unsafe_allow_html=True)
        with col_info:
            st.markdown(f"<h3 style='margin:0; padding-bottom: 8px; font-weight: 800;'>{nombre}</h3>", unsafe_allow_html=True)

            m1, m2, m3 = st.columns(3)
            m1.metric("Edad / Sexo", f"{edad} años | {sexo}")
            m2.metric("Diagnóstico Principal", diagnostico)
            m3.metric("Notas Clínicas", f"{len(notas_paciente)} reg.")
            
        with col_botones:
            st.write("")
            if es_medico_o_clinico:
                with st.popover("Añadir Anotación", use_container_width=True, type="secondary"):
                    st.markdown(f"**Observaciones clínicas ({paciente_seleccionado})**")
                    nota_texto = st.text_area("", key=f"input_nota_{paciente_seleccionado}", height=100)
                    
                    if st.button("Guardar Nota", type="primary", use_container_width=True):
                        if nota_texto.strip():
                            usuario_logueado = st.session_state.get('usuario_activo', 'Usuario').capitalize()
                            eb.guardar_nota_prueba(paciente_id=paciente_seleccionado, 
                                                    texto_nota=nota_texto.strip(), 
                                                    autor=usuario_logueado)
                            st.toast("Nota guardada en el historial permanente")
                            st.rerun()
                        else:
                            st.warning("Escriba un texto antes de guardar.")
            else:
                st.info("🔒 Añadir notas restringido a personal médico/clínico.")

            df_resumen_pdf = eb.obtener_resumen_paciente(paciente_seleccionado)

            pdf_bytes = eb.generar_pdf_paciente_narrativo(
                info_paciente=info_paciente.to_dict(),
                df_resumen=df_resumen_pdf,
                notas_paciente=notas_paciente
            )

            st.download_button(
                label="Exportar Informe PDF",
                data=pdf_bytes, 
                file_name=f"Informe_Clinico_{paciente_seleccionado}_{datetime.now().strftime('%Y%m%d')}.pdf",
                mime="application/pdf",
                use_container_width=True,
                help=(
                    "Antes de exportar el informe, debe visualizar todas las evaluaciones"
                    " de las distintas pruebas, para extraer todos los datos."
                )
            )

        if notas_paciente:
            st.markdown("---")
            with st.expander(f"**Consultar Anotaciones Registradas ({len(notas_paciente)})**", expanded=False):
                for n in notas_paciente:
                    autor_nota = n.get('autor', 'Clínico')
                    fecha_nota = n.get('fecha', '')
                    texto_nota = n.get('texto', n.get('Notas_Clinicas', ''))
                    
                    st.markdown(f"""
                    <div class="card-notas-clinicas" style="margin-bottom: 10px;">
                        <div style="display: flex; justify-content: space-between; color: #64748b; font-size: 0.8rem; margin-bottom: 4px;">
                            <span>Autor: <b>{autor_nota}</b></span>
                            <span>{fecha_nota}</span>
                        </div>
                        <div style="color: #1e293b; font-size: 0.95rem; line-height: 1.4;">{texto_nota}</div>
                    </div>
                    """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.subheader("Módulos de Evaluación Biomecánica")
    st.caption("Seleccione una prueba cinemática para desplegar su ficha de adquisición:")

    if "active_mod" not in st.session_state:
        st.session_state.active_mod = "marcha"

    MODULOS = {
        "marcha": {
            "titulo": "Análisis de Marcha",
            "icono": "🏃",
            "tag": "4MWT (VMC) / 4MWT (VMR) / 6MWT",
            "descripcion": "Extracción cinemática de la cadencia, longitud de zancada y velocidad espacio-temporal mediante cámaras de profundidad Azure Kinect.",
            "page": "frontend/views/marcha.py"
        },
        "postura": {
            "titulo": "Control Postural",
            "icono": "🎯",
            "tag": "EQ1 / EQ2 / EQ3",
            "descripcion": "Evaluación del centro de masa (CoM), área de oscilación postural e índice de estabilidad estática y dinámica.",
            "page": "frontend/views/equilibrio.py"
        },
        "fuerza": {
            "titulo": "Fuerza y Potencia",
            "icono": "🦵",
            "tag": "5STS / 30STS",
            "descripcion": "Prueba de levantarse de la silla (Sit-to-Stand) para cuantificar la potencia biomecánica de miembros inferiores.",
            "page": "frontend/views/fuerza_sts.py"
        },
        "alcance": {
            "titulo": "Límites de Alcance",
            "icono": "📐",
            "tag": "MDRT",
            "descripcion": "Test de alcance funcional multidireccional (MDRT) para medir los márgenes cinemáticos de estabilidad.",
            "page": "frontend/views/alcance_mdrt.py"
        }
    }

    col_list, col_view = st.columns([1.1, 1.9], gap="medium")

    with col_list:
        for key, data in MODULOS.items():
            is_selected = (st.session_state.active_mod == key)
            btn_type = "primary" if is_selected else "secondary"
            label = f"{data['icono']}  {data['titulo']}"
            
            if st.button(label, key=f"select_{key}", type=btn_type, use_container_width=True):
                st.session_state.active_mod = key
                st.rerun()

    mod_activo = MODULOS[st.session_state.active_mod]

    with col_view:
        with st.container(border=True):
            st.markdown(f"""
                <div style="margin-bottom: 12px;">
                    <h2 style="margin:0; font-size: 1.4rem; color: #0f172a;">{mod_activo['icono']} {mod_activo['titulo']}</h2>
                    <span style="background-color: #e0f2fe; color: #0369a1; padding: 3px 8px; border-radius: 6px; font-size: 0.75rem; font-weight: 700; display: inline-block; margin-top: 6px;">
                        PROTOCOLOS: {mod_activo['tag']}
                    </span>
                </div>
            """, unsafe_allow_html=True)
            
            if st.button(f"Visualizar Pruebas de {mod_activo['titulo']} ➔", type="primary", use_container_width=True):
                st.switch_page(mod_activo["page"])

    if es_medico_o_clinico:
        st.markdown("<br>", unsafe_allow_html=True)
        st.subheader("Evaluaciones Clínicas y Cuestionarios")
        st.caption("Seleccione una evaluación estandarizada para registrar los resultados del paciente activo:")

        CUESTIONARIOS = [
            {
                "id": "view_nyha",
                "titulo": "Clasificación NYHA",
                "sub": "Capacidad funcional & marcha 6MWT",
                "icono": "🫀",
                "color": "#ef4444"
            },
            {
                "id": "view_mlhfq",
                "titulo": "Cuestionario MLHFQ",
                "sub": "Calidad de vida en IC (Minnesota)",
                "icono": "📝",
                "color": "#3b82f6"
            },
            {
                "id": "view_kccq",
                "titulo": "Cuestionario KCCQ-12",
                "sub": "Estado de salud (Kansas City)",
                "icono": "📊",
                "color": "#8b5cf6"
            }
        ]

        col1, col2, col3 = st.columns(3, gap="medium")
        cols = [col1, col2, col3]

        for idx, q in enumerate(CUESTIONARIOS):
            with cols[idx]:
                with st.container(border=True):
                    st.markdown(f"""
                        <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 12px;">
                            <span style="font-size: 1.8rem; background: {q['color']}15; padding: 6px 10px; border-radius: 8px;">{q['icono']}</span>
                            <div>
                                <h4 style="margin: 0; font-size: 1.05rem; font-weight: 700; color: #1e293b;">{q['titulo']}</h4>
                                <p style="margin: 2px 0 0 0; font-size: 0.78rem; color: #64748b;">{q['sub']}</p>
                            </div>
                        </div>
                    """, unsafe_allow_html=True)
                    
                    if st.button("Completar Evaluación ➔", key=f"btn_q_{q['id']}", use_container_width=True, type="primary"):
                        st.session_state.vista_actual = q["id"]
                        st.rerun()