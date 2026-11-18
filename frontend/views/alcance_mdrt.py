import pandas as pd
import numpy as np
import plotly.graph_objects as go
import streamlit as st
from pathlib import Path
import backend.biomarcadores as eb

BASE_DIR = Path(__file__).resolve().parent.parent.parent
css_path = Path(__file__).parent.parent / "assets" / "css" / "pruebas.css"

if css_path.exists():
    with open(css_path, "r", encoding="utf-8") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

st.title("📐 Límites de Alcance Dinámico (MDRT)")


with st.expander("**Información Clínica y Biomecánica: Prueba MDRT**", expanded=False):
    st.markdown("""
    **Objetivo y Fundamento**
    
    El test de límites de alcance multidireccional (*Multi-Directional Reach Test*, MDRT) cuantifica la capacidad del paciente para desplazar su Centro de Masas (CoM) hacia los límites de la Base de Sustentación (BoS) en las cuatro direcciones del plano horizontal (Anterior, Posterior, Izquierda, Derecha).

    **Métricas de Referencia y Relevancia Clínica**
    * **Área del Polígono de Alcance ($m^2$):** Superficie total delimitada por las excursiones máximas. Refleja el margen dinámico de estabilidad postural.
    * **Asimetría Mediolateral (%):** Desequilibrio entre el alcance hacia la derecha e izquierda. Un sesgo $>15\\%$ incrementa el riesgo de caídas laterales.
    * **Ratio Anterior/Posterior:** Proporción entre el desplazamiento anteroposterior. Un ratio alterado indica rigidez o compensación del tronco.
    * **Utilidad:** Evaluación directa de la reserva de equilibrio estático-dinámico en pacientes con ICFEp con fragilidad o desacondicionamiento neuromuscular.
    """)

paciente_id = st.session_state.get("paciente_seleccionado")

df_resumen = eb.obtener_resumen_paciente(paciente_id)

if df_resumen.empty:
    st.info(f"El paciente `{paciente_id}` no tiene registros biomecánicos.")
    st.stop()

df_mdrt = df_resumen[df_resumen["Tipo_prueba"].str.contains("MDRT", case=False, na=False)].copy()

if df_mdrt.empty:
    st.info(f"El paciente `{paciente_id}` no tiene pruebas de MDRT registradas válidas.")
    if st.button("Volver a inicio", type="secondary"):
        st.switch_page("frontend/views/dashboard.py")
    st.stop()

evaluaciones = {}

for _, row in df_mdrt.iterrows():
    id_p = row["PK_ID_prueba"]
    estado_sesion = str(row.get("Estado_Sesion", "control")).strip().lower()
    fecha_prueba = row.get("Fecha", "S/F")
    
    res = eb.recambiar_y_calcular_prueba_desde_cinematica(id_p)
    
    if not res:
        res = {
            "calidad_dato": row.get("Calidad_Dato", "Excelente"),
            "notes": row.get("Notas_Clinicas", "Sin observaciones registradas."),
            "derivadas": row.get("Derivadas_Dict", {}),
        }

    derivadas = res.get("derivadas", {})
    mdrt_data = derivadas.get("mdrt") or derivadas.get("transicion_postural") or {}
    
    if mdrt_data:
        mdrt_data["fecha"] = fecha_prueba
        mdrt_data["id_prueba"] = id_p
        mdrt_data["calidad"] = res.get("calidad_dato", row.get("Calidad_Dato", "Excelente"))
        mdrt_data["notas"] = res.get("notes", row.get("Notas_Clinicas", "Sin observaciones registradas."))
        
        evaluaciones[estado_sesion] = mdrt_data

if not evaluaciones:
    st.info("No se pudieron extraer derivadas cinemáticas válidas para las pruebas MDRT de este paciente.")
    st.stop()

def get_val(data_dict, key, default=0.0):
    return data_dict.get(key, default)

def generar_grafico_radar(data_dict, titulo, color_hex, fill_rgba):
    ejes = ["Anterior (m)", "Derecha (m)", "Posterior (m)", "Izquierda (m)", "Anterior (m)"]
    r_sano = [0.32, 0.22, 0.18, 0.22, 0.32]
    r_paciente = [
        get_val(data_dict, "alcance_anterior_m"),
        get_val(data_dict, "alcance_derecha_m"),
        get_val(data_dict, "alcance_posterior_m"),
        get_val(data_dict, "alcance_izquierda_m"),
        get_val(data_dict, "alcance_anterior_m"),
    ]

    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(
        r=r_sano, theta=ejes, fill="toself",
        fillcolor="rgba(46, 204, 113, 0.10)",
        line=dict(color="#2ecc71", width=2, dash="dash"),
        name="Referencia Sana"
    ))
    fig.add_trace(go.Scatterpolar(
        r=r_paciente, theta=ejes, fill="toself",
        fillcolor=fill_rgba,
        line=dict(color=color_hex, width=2.5),
        name=titulo
    ))
    max_r = max(max(r_paciente), 0.35) + 0.05
    fig.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0, max_r], ticksuffix=" m")),
        title=f"<b>{titulo}</b>",
        height=380,
        margin=dict(l=30, r=30, t=40, b=30),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig

sesiones_disponibles = list(evaluaciones.keys())

data_control = evaluaciones.get("control", {})
data_exp = evaluaciones.get("experimental", {})

for estado_key in sesiones_disponibles:
    data_sesion = evaluaciones[estado_key]
    nombre_sesion = estado_key.capitalize()
    id_p = data_sesion.get("id_prueba", "N/A")
    fecha = data_sesion.get("fecha", "S/F")

    with st.expander(f"Sesión: **{nombre_sesion}**", expanded=True):
        
        st.markdown(
            f"<p style='color: #888888; font-size: 0.9em; margin-bottom: 15px;'>"
            f"Fecha: {fecha} | ID: <span style='color: #27ae60;'>{id_p}</span></p>",
            unsafe_allow_html=True,
        )

        calidad_texto = data_sesion.get("calidad", "Excelente")
        notas_texto = data_sesion.get("notas", "Sin observaciones registradas.")

        bg_calidad = (
            "#e8f4f8" if "Excelente" in calidad_texto else "#fef9e7"
        )
        color_calidad = (
            "#1b4f72" if "Excelente" in calidad_texto else "#7d6608"
        )

        c_box1, c_box2 = st.columns([1, 2])
        with c_box1:
            st.markdown(
                f"""
                <div style="background-color: {bg_calidad}; padding: 16px; border-radius: 8px; min-height: 110px; display: flex; flex-direction: column; justify-content: space-between;">
                    <h5 style="color: {color_calidad}; margin-top: 0; margin-bottom: 8px; font-weight: bold;">Calidad del Dato:</h5>
                    <p style="color: {color_calidad}; font-size: 0.9em; font-weight: 500; margin: 0;">{calidad_texto}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with c_box2:
            st.markdown(
                f"""
                <div style="background-color: #fefde8; padding: 16px; border-radius: 8px; min-height: 110px; display: flex; flex-direction: column; justify-content: space-between;">
                    <h5 style="color: #7d6608; margin-top: 0; margin-bottom: 8px; font-weight: bold;">Notas Clínicas:</h5>
                    <p style="color: #7d6608; font-size: 0.9em; font-weight: 500; margin: 0;">{notas_texto}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown("---")

        area_val = get_val(data_sesion, "area_poligono_balance_m2")
        asi_val = get_val(data_sesion, "asimetria_mediolateral_pct")
        rap_val = get_val(data_sesion, "ratio_anterior_posterior")
        
        m1, m2, m3 = st.columns(3)

        if estado_key == "experimental" and data_control:
            area_ctrl = get_val(data_control, "area_poligono_balance_m2")
            asi_ctrl = get_val(data_control, "asimetria_mediolateral_pct")
            rap_ctrl = get_val(data_control, "ratio_anterior_posterior")

            m1.metric("Área Polígono", f"{area_val:.4f} m²")
            m2.metric("Asimetría ML", f"{asi_val:.1f}%")
            m3.metric("Ratio A/P", f"{rap_val:.2f}")
        else:
            m1.metric("Área Polígono", f"{area_val:.4f} m²")
            m2.metric("Asimetría ML", f"{asi_val:.1f}%")
            m3.metric("Ratio A/P", f"{rap_val:.2f}")

        st.markdown("---")

        col_diag, col_plot = st.columns([1, 1.5])

        with col_diag:
            st.markdown("**Diagnóstico Funcional Postural**")
            riesgo = data_sesion.get("riesgo_caida_postural", "Bajo")
            
            if "Alto" in riesgo:
                st.error(f"**Riesgo de Caída:** {riesgo}")
            elif "Moderado" in riesgo or "Medio" in riesgo:
                st.warning(f"**Riesgo de Caída:** {riesgo}")
            else:
                st.success(f"**Riesgo de Caída:** {riesgo}")

            st.info(f"**Reach-to-Recovery Ratio:** {get_val(data_sesion, 'ratio_reach_to_recovery'):.2f}")
            
        with col_plot:
            color_hex = "#3498db" if estado_key == "experimental" else "#e74c3c"
            fill_rgba = "rgba(52, 152, 219, 0.25)" if estado_key == "experimental" else "rgba(231, 76, 60, 0.25)"
            
            fig_mdrt = generar_grafico_radar(
                data_sesion, f"Polígono MDRT - {nombre_sesion}", color_hex, fill_rgba
            )
            st.plotly_chart(fig_mdrt, use_container_width=True, key=f"fig_mdrt_{estado_key}")


if data_control and data_exp:
    st.markdown("---")
    with st.expander("**Evolución y Comparativa de Polígono de Alcance (Control vs Experimental)**", expanded=False):
        ejes = ["Anterior (m)", "Derecha (m)", "Posterior (m)", "Izquierda (m)", "Anterior (m)"]
        r_sano = [0.32, 0.22, 0.18, 0.22, 0.32]
        
        r_ctrl = [
            get_val(data_control, "alcance_anterior_m"),
            get_val(data_control, "alcance_derecha_m"),
            get_val(data_control, "alcance_posterior_m"),
            get_val(data_control, "alcance_izquierda_m"),
            get_val(data_control, "alcance_anterior_m"),
        ]
        r_exp = [
            get_val(data_exp, "alcance_anterior_m"),
            get_val(data_exp, "alcance_derecha_m"),
            get_val(data_exp, "alcance_posterior_m"),
            get_val(data_exp, "alcance_izquierda_m"),
            get_val(data_exp, "alcance_anterior_m"),
        ]

        fig_comp = go.Figure()
        fig_comp.add_trace(go.Scatterpolar(
            r=r_sano, theta=ejes, fill="toself",
            fillcolor="rgba(46, 204, 113, 0.08)",
            line=dict(color="#2ecc71", width=2, dash="dash"),
            name="Referencia Sana"
        ))
        fig_comp.add_trace(go.Scatterpolar(
            r=r_ctrl, theta=ejes, fill="toself",
            fillcolor="rgba(231, 76, 60, 0.20)",
            line=dict(color="#e74c3c", width=2),
            name="Sesión Control"
        ))
        fig_comp.add_trace(go.Scatterpolar(
            r=r_exp, theta=ejes, fill="toself",
            fillcolor="rgba(52, 152, 219, 0.20)",
            line=dict(color="#3498db", width=2.5),
            name="Sesión Experimental"
        ))

        max_r_comp = max(max(r_ctrl), max(r_exp), 0.35) + 0.05
        fig_comp.update_layout(
            polar=dict(radialaxis=dict(visible=True, range=[0, max_r_comp], ticksuffix=" m")),
            title="<b>Superposición de Límites de Alcances Dinámicos</b>",
            height=420,
            margin=dict(l=30, r=30, t=50, b=30),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )

        st.plotly_chart(fig_comp, use_container_width=True, key="fig_mdrt_comparativa_global")

col_volver, col_titulo = st.columns([1, 4])

with col_volver:
    if st.button("Volver a inicio", key="btn_back_mdrt", type="secondary"):
        st.switch_page("frontend/views/dashboard.py")