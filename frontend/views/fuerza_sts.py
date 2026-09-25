import streamlit as st
import plotly.graph_objects as go
import backend.biomarcadores as eb
from pathlib import Path

css_path = Path(__file__).parent.parent / "assets" / "css" / "pruebas.css"
with open(css_path, "r", encoding="utf-8") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

st.title("Fuerza y Potencia Muscular (STS)")

col_sts1, col_sts2 = st.columns(2)

with col_sts1:
    with st.expander("**Información Clínica y Biomecánica: Prueba 5STS**", expanded=False):
        st.markdown("""
        **Objetivo y Fundamento**

        La prueba de 5 repeticiones de sentarse y levantarse de la silla (5STS) evalúa la **potencia muscular en las extremidades inferiores** y la capacidad de generación de potencia funcional de miembros inferiores requerida para realizar tareas cotidianas de transferencia.
        
        **Métricas de Referencia y Relevancia Clínica**
        * **Tiempo Total (s):** Refleja la eficacia neuromuscular. Ejecutar la prueba en **$\le 11.19{ s}$** indica una capacidad funcional óptima, mientras que tiempos **$> 13.7{ s}$** sugieren debilidad proximal, sarcopenia temprana o mayor riesgo de caídas.
        * **Calificación SPPB (0 a 4 Puntos):** Escala estandarizada de rendimiento físico según el tiempo alcanzado.
        * **Utilidad:** En este tipo de pacientes, donde la fatiga central o disnea pueden limitar pruebas de marcha continuas, el 5STS aísla la función neuromuscular periférica sin generar una sobrecarga hemodinámica masiva.
        """)

with col_sts2:
    with st.expander("**Información Clínica y Biomecánica: Prueba 30STS**", expanded=False):
        st.markdown("""
        **Objetivo y Fundamento**

        El test de levantarse de la silla durante 30 segundos (30STS) evalúa la **resistencia muscular funcional (endurance)** de los miembros inferiores y la tolerancia a la fatiga periférica.
        
        **Métricas de Referencia y Relevancia Clínica en ICFEp**
        * **Número de Repeticiones:** Refleja la reserva funcional sostenida. En pacientes añosos o cardiópatas, valores **< 8 - 12 repeticiones** sugieren fragilidad o limitación funcional periférica relevante.
        * **Potencia Media (W/kg):** Estima la carga mecánica acumulada durante el periodo establecido.
        * **Utilidad:** La intolerancia al esfuerzo suele derivarse tanto de limitaciones cardiovasculares como de miopatía esquelética periférica; el 30STS ayuda a cuantificar específicamente el componente muscular de la disnea y la fatiga.
        """)

paciente_id = st.session_state.get("paciente_seleccionado")


df_resumen = eb.obtener_resumen_paciente(paciente_id)
df_sub = df_resumen[df_resumen['Tipo_prueba'].str.contains('STS|5STS|30STS', case=False, na=False)]

if df_sub.empty:
    st.info("No hay pruebas de Sit-to-Stand registradas para este paciente.")
    st.stop()

tipos_pruebas = sorted(df_sub['Tipo_prueba'].unique().tolist())

tabs = st.tabs([f"📋 {tipo}" for tipo in tipos_pruebas])

for tab, tipo_prueba in zip(tabs, tipos_pruebas):
    with tab:
        df_especifica = df_sub[df_sub['Tipo_prueba'] == tipo_prueba]
        
        for _, row in df_especifica.iterrows():
            id_prueba = row['PK_ID_prueba']
            estado = row.get('Estado_Sesion', 'Control')
            fecha = row.get('Fecha', 'S/F')
            
            if id_prueba not in st.session_state.derivadas_calculadas:
                with st.spinner(f"Calculando biomarcadores para {tipo_prueba}..."):
                    st.session_state.derivadas_calculadas[id_prueba] = eb.recambiar_y_calcular_prueba_desde_cinematica(id_prueba)

            res = st.session_state.derivadas_calculadas.get(id_prueba)
            
            if res:
                derivadas = res.get("derivadas", {})
                sp = derivadas.get("sentado_pie", {})

                potencia_media = float(sp.get('potencia_media_relativa', 0.0))
                total_reps = int(sp.get('repeticiones_totales', 0))
                duracion_real = float(sp.get('duracion_real_s', 0.0))
                duracion_val = sp.get('duracion_real_s')
                duracion_real_5sts = float(duracion_val) / 2.0 if duracion_val is not None else 0.0

                raw_dvt = res.get('desplazamiento_total', 0.0)
                if isinstance(raw_dvt, (tuple, list)):
                    raw_dvt = raw_dvt[0] if len(raw_dvt) > 0 else 0.0
                dvt = float(raw_dvt) if raw_dvt else 0.0

                with st.expander(f"Sesión: **{estado}**", expanded=True):

                    st.markdown(
                        f"<p style='color: #888888; font-size: 0.9em; margin-bottom: 15px;'>"
                        f"Fecha: {fecha} | ID: <span style='color: #27ae60;'>{id_prueba}</span></p>",
                        unsafe_allow_html=True
                    )
                    
                    calidad_texto = res.get('calidad_dato', 'Excelente')
                    notas_texto = res.get('notes', 'Sin observaciones.')
    
                    bg_calidad = "#e8f4f8" if "Excelente" in calidad_texto else "#fef9e7"
                    color_calidad = "#1b4f72" if "Excelente" in calidad_texto else "#7d6608"
    
                    c_box1, c_box2 = st.columns([1, 2])
                    with c_box1:
                        st.markdown(
                            f"""
                            <div style="background-color: {bg_calidad}; padding: 16px; border-radius: 8px; min-height: 110px;">
                                <h5 style="color: {color_calidad}; margin-top: 0; margin-bottom: 8px; font-weight: bold;">Calidad del Dato:</h5>
                                <p style="color: {color_calidad}; font-size: 0.9em; font-weight: 500; margin: 0;">{calidad_texto}</p>
                            </div>
                            """,
                            unsafe_allow_html=True
                        )
                    with c_box2:
                        st.markdown(
                            f"""
                            <div style="background-color: #fefde8; padding: 16px; border-radius: 8px; min-height: 110px;">
                                <h5 style="color: #7d6608; margin-top: 0; margin-bottom: 8px; font-weight: bold;">Notas Clínicas:</h5>
                                <p style="color: #7d6608; font-size: 0.9em; font-weight: 500; margin: 0;">{notas_texto}</p>
                            </div>
                            """,
                            unsafe_allow_html=True
                        )
    
                    st.markdown("---")
                    
                    es_5sts = "5STS" in tipo_prueba.upper()

                    if es_5sts:
                        if total_reps < 5 or duracion_real_5sts > 60.0 or duracion_real <= 0:
                            puntos_sppb = 0
                        elif duracion_real_5sts <= 11.19:
                            puntos_sppb = 4
                        elif duracion_real_5sts <= 13.69:
                            puntos_sppb = 3
                        elif duracion_real_5sts <= 16.69:
                            puntos_sppb = 2
                        else:  # 16.70 a 60.0s
                            puntos_sppb = 1

                        val_sppb = f"{puntos_sppb} / 4 Pts"

                        col1, col2, col3, col4 = st.columns(4)
                        
                        col1.metric("Tiempo Total", f"{duracion_real_5sts:.2f} s" if es_5sts else f"{duracion_real:.2f} s")
                        col2.metric("Repeticiones Totales", f"{total_reps} reps")
                        col3.metric("Potencia Media", f"{potencia_media:.2f} W/kg", delta=f"{potencia_media - 2.20:.2f} W/kg vs. Sano", delta_arrow = "off")
                        col4.metric("Calificación SPPB", val_sppb)
                    else:
                        capacidad_transf = sp.get('capacidad_transferencia', "Lenta" if potencia_media < 1.5 else "Funcional" if potencia_media < 2.2 else "Eficiente")
                        
                        col1, col2, col3 = st.columns(3)
                        
                        col1.metric("Repeticiones Totales", f"{total_reps} reps")
                        col2.metric("Potencia Media", f"{potencia_media:.2f} W/kg", delta=f"{potencia_media - 2.20:.2f} W/kg vs. Sano", delta_arrow = "off")
                        col3.metric("Capacidad Transferencia", capacidad_transf)

                    fig_potencia = go.Figure(go.Bar(
                        x=["Paciente Eval."], y=[potencia_media],
                        marker_color='#27ae60' if potencia_media >= 1.50 else '#d35400',
                        text=[f"{potencia_media:.2f} W/kg"], textposition='auto'
                    ))
                    fig_potencia.add_hrect(y0=0.0, y1=1.50, fillcolor="red", opacity=0.10, annotation_text="Riesgo Fragilidad (<1.5 W/kg)", annotation_font_color = "black")
                    fig_potencia.add_hrect(y0=2.20, y1=3.80, fillcolor="green", opacity=0.12, annotation_text="Rango Normal (>2.2 W/kg)", annotation_font_color = "black")
                    fig_potencia.update_layout(title=f"Potencia Muscular Media - {tipo_prueba}", yaxis_title="Potencia Relativa (W/kg)", height=340)
                    
                    st.plotly_chart(fig_potencia, use_container_width=True)


        if "30STS" in tipo_prueba.upper():
            df_comp = df_especifica.copy()
            df_comp['Estado_Sesion'] = df_comp['Estado_Sesion'].str.capitalize()
            
            orden_sesiones = {'Control': 1, 'Experimental': 2}
            df_comp['Orden'] = df_comp['Estado_Sesion'].map(orden_sesiones)
            df_comp = df_comp.dropna(subset=['Orden']).sort_values('Orden')

            sesiones_ordenadas = []
            potencias_ordenadas = []

            for _, row in df_comp.iterrows():
                id_p = row['PK_ID_prueba']
                est = row['Estado_Sesion']
                
                res_p = st.session_state.derivadas_calculadas.get(id_p)
                if res_p:
                    pot_val = float(res_p.get("derivadas", {}).get("sentado_pie", {}).get('potencia_media_relativa', 0.0))
                    sesiones_ordenadas.append(est)
                    potencias_ordenadas.append(pot_val)

            if len(potencias_ordenadas) > 1:                
                with st.expander("**Comparativa de Potencia Muscular (Control vs. Experimental)**", expanded=False):
                    p_ctrl = potencias_ordenadas[0]
                    p_exp = potencias_ordenadas[1]
                    diff = p_exp - p_ctrl
                    pct = (diff / p_ctrl * 100) if p_ctrl > 0 else 0.0

                    color_linea = "#27ae60" if diff >= 0 else "#e74c3c"
                    
                    fig_slope = go.Figure()

                    fig_slope.add_hrect(y0=0.0, y1=1.50, fillcolor="#e74c3c", opacity=0.08, line_width=0, 
                                        annotation_text="Riesgo Fragilidad (<1.5 W/kg)", annotation_position="bottom left")
                    fig_slope.add_hrect(y0=1.50, y1=2.20, fillcolor="#f39c12", opacity=0.08, line_width=0,
                                        annotation_text="Zona Intermedia (1.5-2.2 W/kg)", annotation_position="top left")
                    fig_slope.add_hrect(y0=2.20, y1=max(max(potencias_ordenadas)*1.2, 3.5), fillcolor="#2ecc71", opacity=0.08, line_width=0,
                                        annotation_text="Rango Normal (>2.2 W/kg)", annotation_position="top left")

                    fig_slope.add_trace(go.Scatter(
                        x=sesiones_ordenadas,
                        y=potencias_ordenadas,
                        mode='lines+markers+text',
                        line=dict(color=color_linea, width=4),
                        marker=dict(size=14, color=color_linea, symbol="circle"),
                        text=[f"<b>{p_ctrl:.2f} W/kg</b>", f"<b>{p_exp:.2f} W/kg</b>"],
                        textposition=["top center", "top center"],
                        hoverinfo="text",
                        hovertext=[f"Control: {p_ctrl:.2f} W/kg", f"Experimental: {p_exp:.2f} W/kg"]
                    ))

                    fig_slope.add_annotation(
                        x=0.5,
                        y=(p_ctrl + p_exp) / 2,
                        xref="x domain",
                        yref="y",
                        text=f"<b>{diff:+.2f} W/kg ({pct:+.1f}%)</b>",
                        showarrow=True,
                        arrowhead=2,
                        arrowsize=1.2,
                        arrowcolor=color_linea,
                        ax=0,
                        ay=-30,
                        bgcolor="#ffffff",
                        bordercolor=color_linea,
                        borderwidth=2,
                        borderpad=6,
                        font=dict(size=13, color=color_linea)
                    )

                    fig_slope.update_layout(
                        xaxis_title=None,
                        yaxis_title="Potencia Relativa (W/kg)",
                        height=360,
                        paper_bgcolor="rgba(0,0,0,0)",
                        plot_bgcolor="rgba(0,0,0,0)",
                        xaxis=dict(showgrid=False, tickfont=dict(size=14, color="#2c3e50")),
                        yaxis=dict(showgrid=True, gridcolor="#f0f2f6", zeroline=False),
                        showlegend=False,
                        margin=dict(l=30, r=30, t=40, b=30)
                    )

                    st.plotly_chart(fig_slope, use_container_width=True, key=f"slope_30sts_{tipo_prueba}")

col_volver, col_titulo = st.columns([1, 4])

with col_volver:
    if st.button("Volver a inicio", key="btn_back_mlhfq", type="secondary"):
        st.switch_page("frontend/views/dashboard.py")                