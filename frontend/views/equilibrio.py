import sys
from pathlib import Path
import numpy as np
import plotly.graph_objects as go
import streamlit as st
import backend.biomarcadores as eb

css_path = Path(__file__).parent.parent / "assets" / "css" / "pruebas.css"
with open(css_path, "r", encoding="utf-8") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)
sys.path.append(str(Path(__file__).resolve().parent.parent))

if "derivadas_calculadas" not in st.session_state:
    st.session_state.derivadas_calculadas = {}

st.title("Control Postural y Oscilación del Centro de Masa (Sway)")

col_eq1, col_eq2, col_eq3 = st.columns(3)

with col_eq1:
    with st.expander(" **Información clínica y Biomecánica: Prueba EQ1**", expanded=False):
        st.markdown("""
        **Objetivo y Fundamento**  
        
        Evalúa el control postural basal en bipedestación estática con base de sustentación estándar (pies juntos).
        
        **Métricas de Referencia y Relevancia Clínica**
        * **Puntuación SPPB:** 1 Pt si mantiene $\ge 10{ s}$; 0 Pts si $< 10{ s}$.
        * **Área Sway (< 0.0008 m²):** Control fino integrado por vías propioceptivas y vestibulares.
        * **Utilidad:** Detecta déficit postural global o inestabilidad primaria.
        """)

with col_eq2:
    with st.expander("**Información clínica y Biomecánica: Prueba EQ2**", expanded=False):
        st.markdown("""
        **Objetivo y Fundamento**  
        
        Posición semitándem (talón tocando el dedo gordo del otro pie), reduciendo la base mediolateral.
        
        **Métricas de Referencia y Relevancia Clínica**
        * **Puntuación SPPB:** 1 Pt si mantiene $\ge 10\t{ s}$; 0 Pts si $< 10\t{ s}$.
        * **Desviación ML:** Aumenta la demanda sobre los abductores de cadera.
        * **Utilidad:** Detecta fragilidad moderada y asimetrías de carga antes de progresar a tándem completo.
        """)

with col_eq3:
    with st.expander("**Información clínica y Biomecánica: Prueba EQ3**", expanded=False):
        st.markdown("""
        **Objetivo y Fundamento**  
        
        Posición tándem completo (un pie detrás del otro en línea recta).
        
        **Métricas de Referencia y Relevancia Clínica**
        * **Puntuación SPPB:** 
          * **2 Pts:** $10.0$ a $15.0{ s}$
          * **1 Pt:** $3.0$ a $9.99{ s}$
          * **0 Pts:** $< 3.0{ s}$
        * **Área Sway (> 0.0025 m²):** Alto riesgo de caída y fallo en la estrategia de tobillo/cadera.
        * **Utilidad:** Indicador directo de riesgo de caídas en la batería SPPB.
        """)


paciente_id = st.session_state.get("paciente_seleccionado")


df_resumen = eb.obtener_resumen_paciente(paciente_id)

if df_resumen.empty:
    st.info(f"El paciente `{paciente_id}` no tiene registros biomecánicos.")
    st.stop()

df_pruebas = df_resumen[
    df_resumen['Tipo_prueba'].str.contains('EQ1|EQ2|EQ3|SPPB|EQUILIBRIO|SWAY', case=False, na=False)
].copy()

if df_pruebas.empty:
    st.info(f"El paciente `{paciente_id}` no tiene pruebas de Equilibrio/Sway registradas.")
    st.stop()

tipos_prueba = df_pruebas['Tipo_prueba'].unique().tolist()
tabs = st.tabs([f"📋 {tipo}" for tipo in tipos_prueba])

for tab, tipo_prueba in zip(tabs, tipos_prueba):
    with tab:
        df_sub = df_pruebas[df_pruebas['Tipo_prueba'] == tipo_prueba]

        for _, row in df_sub.iterrows():
            id_p = row['PK_ID_prueba']
            sesion = row.get('Estado_Sesion', 'Control')
            fecha = row.get('Fecha', 'S/F')

            res = eb.recambiar_y_calcular_prueba_desde_cinematica(id_p)
            if not res:
                res = {
                    "tiempo_total": row.get("Tiempo_total", 0.0),
                    "calidad_dato": row.get("Calidad_Dato", "Excelente"),
                    "notes": "Métricas cargadas directamente desde BD.",
                    "derivadas": row.get("Derivadas_Dict", {})
                }

            derivadas = res.get("derivadas", {})
            eq = derivadas.get("equilibrio", {})
            
            tiempo_ejecucion = res.get("tiempo_total", row.get("Tiempo_total", 0.0))

            with st.expander(f"Sesión: **{sesion}**", expanded=True):
                
                st.markdown(
                    f"<p style='color: #888888; font-size: 0.9em; margin-bottom: 15px;'>"
                    f"Fecha: {fecha} | ID Prueba: <span style='color: #27ae60;'>{id_p}</span></p>",
                    unsafe_allow_html=True
                )

                calidad_texto = res.get('calidad_dato', 'Excelente')
                notas_texto = res.get('notes', 'Sin observaciones.')
                bg_cal = "#e8f4f8" if "Excelente" in calidad_texto else "#fef9e7"
                col_cal = "#1b4f72" if "Excelente" in calidad_texto else "#7d6608"

                c_b1, c_b2 = st.columns([1, 2])
                with c_b1:
                    st.markdown(
                        f"""<div style="background-color: {bg_cal}; padding: 14px; border-radius: 8px;">
                            <h5 style="color: {col_cal}; margin: 0 0 5px 0;">Calidad del Dato:</h5>
                            <p style="color: {col_cal}; margin: 0; font-size: 0.9em;">{calidad_texto}</p>
                        </div>""", unsafe_allow_html=True
                    )
                with c_b2:
                    st.markdown(
                        f"""<div style="background-color: #fefde8; padding: 14px; border-radius: 8px;">
                            <h5 style="color: #7d6608; margin: 0 0 5px 0;">Notas Clínicas:</h5>
                            <p style="color: #7d6608; margin: 0; font-size: 0.9em;">{notas_texto}</p>
                        </div>""", unsafe_allow_html=True
                    )

                st.markdown("---")

                tipo_upper = str(tipo_prueba).upper()

                if "EQ1" in tipo_upper:
                    pts_eq1 = 1 if tiempo_ejecucion >= 10.0 else 0
                    
                    if tiempo_ejecucion >= 10.0:
                        delta_tiempo = "Meta Alcanzada (10 s)"
                        delta_color_t = "normal"
                    else:
                        diferencia = 10.0 - tiempo_ejecucion
                        delta_tiempo = f"-{diferencia:.2f} s vs Meta"
                        delta_color_t = "inverse"

                    col_a, col_b, col_c = st.columns(3)
                    col_a.metric("Tiempo de Ejecución", f"{tiempo_ejecucion:.2f} s", delta=delta_tiempo, delta_color=delta_color_t, delta_arrow="off")
                    col_b.metric("Área Sway (m²)", f"{eq.get('area_elipse_sway_m2', 0.0):.6f}")
                    col_c.metric("Puntuación SPPB", f"{pts_eq1} / 1 Pt")

                    sd_ml = eq.get("desviacion_medial_lateral_m", 0.0)
                    sd_ap = eq.get("desviacion_antero_posterior_m", 0.0)

                    t = np.linspace(0, 2 * np.pi, 100)
                    ellipse_x = sd_ml * np.cos(t) * 2.447
                    ellipse_z = sd_ap * np.sin(t) * 2.447

                    ellipse_sano_x = 0.012 * np.cos(t) * 2.447
                    ellipse_sano_z = 0.014 * np.sin(t) * 2.447

                    fig_sway = go.Figure()
                    fig_sway.add_trace(go.Scatter(
                        x=ellipse_sano_x, y=ellipse_sano_z, mode='lines',
                        name='Rango Normal Sano (<0.0008 m²)',
                        line=dict(color='green', width=2, dash='dot'),
                        fill='toself', fillcolor='rgba(46, 204, 113, 0.2)'
                    ))
                    fig_sway.add_trace(go.Scatter(
                        x=ellipse_x, y=ellipse_z, mode='lines',
                        name='Paciente (EQ1 - Pies Juntos)',
                        line=dict(color='crimson', width=2.5),
                        fill='toself', fillcolor='rgba(231, 76, 60, 0.2)'
                    ))

                    fig_sway.update_layout(
                        title="EQ1: Diagrama de Sway Postural (Pies Juntos)",
                        xaxis_title="Desplazamiento Mediolateral (X) [m]",
                        yaxis_title="Desplazamiento Anteroposterior (Z) [m]",
                        xaxis=dict(range=[-0.12, 0.12]),
                        yaxis=dict(range=[-0.12, 0.12]),
                        height=420,
                        showlegend=True
                    )
                    st.plotly_chart(fig_sway, use_container_width=True, key=f"sway_plot_eq1_{id_p}")

                elif "EQ2" in tipo_upper:
                    pts_eq2 = 1 if tiempo_ejecucion >= 10.0 else 0
                    desv_ml = eq.get("desviacion_medial_lateral_m", 0.0)
                    
                    if desv_ml >= 0.015:
                        eval_fragilidad = "Moderada"
                        delta_color_ml = "inverse"
                        delta_text = "Desviación Elevada (≥ 0.015 m)"
                    else:
                        eval_fragilidad = "Preservada"
                        delta_color_ml = "normal"
                        delta_text = "Normal (< 0.015 m)"

                    if tiempo_ejecucion >=10:
                        delta_color_tiempo = "normal"
                    else:
                        delta_color_tiempo = "inverse"

                    col_a, col_b, col_c, col_d = st.columns(4)
                    col_a.metric("Tiempo de Ejecución", f"{tiempo_ejecucion:.2f} s", delta="Meta Alcanzada (10 s)" if tiempo_ejecucion >= 10 else "Incompleto", delta_color = delta_color_tiempo, delta_arrow="off")
                    col_b.metric("Desviación Mediolateral", f"{desv_ml:.4f} m", delta=delta_text, delta_color=delta_color_ml, delta_arrow="off")
                    col_c.metric("Evaluación de Fragilidad", eval_fragilidad)
                    col_d.metric("Puntuación SPPB", f"{pts_eq2} / 1 Pt")

                elif "EQ3" in tipo_upper:
                    if tiempo_ejecucion >= 10.0:
                        pts_eq3 = 2
                    elif tiempo_ejecucion >= 3.0:
                        pts_eq3 = 1
                    else:
                        pts_eq3 = 0

                    area_sway = eq.get('area_elipse_sway_m2', 0.0)

                    col_a, col_b, col_c, col_d = st.columns(4)
                    col_a.metric("Tiempo de Ejecución", f"{tiempo_ejecucion:.2f} s", delta="Meta Alcanzada (10 s)" if tiempo_ejecucion >= 10 else "Incompleto", delta_color = delta_color_tiempo, delta_arrow="off")
                    col_b.metric("Área Sway (m²)", f"{area_sway:.6f}", delta="Normal < 0.0025 m²" if area_sway < 0.0025 else "-Riesgo", delta_color="normal", delta_arrow="off")
                    col_c.metric("Riesgo Caída", "Bajo" if area_sway < 0.0025 else "Alto")
                    col_d.metric("Puntuación SPPB", f"{pts_eq3} / 2 Pts")

                else:
                    col_a, col_b, col_c, col_d = st.columns(4)
                    col_a.metric("Tiempo de Ejecución", f"{tiempo_ejecucion:.2f} s")
                    col_b.metric("Área Sway (m²)", f"{eq.get('area_elipse_sway_m2', 0.0):.6f}")
                    col_c.metric("Desv. Medial-Lateral", f"{eq.get('desviacion_medial_lateral_m', 0.0):.4f} m")
                    col_d.metric("Riesgo Caída", eq.get('clasificacion_riesgo_caida', 'N/A'))

col_volver, col_titulo = st.columns([1, 4])

with col_volver:
    if st.button("Volver a inicio", key="btn_back_mlhfq", type="secondary"):
        st.switch_page("frontend/views/dashboard.py")                