import plotly.graph_objects as go
import streamlit as st
import backend.biomarcadores as eb
from pathlib import Path
import pandas as pd

css_path = Path(__file__).parent.parent / "assets" / "css" / "pruebas.css"
with open(css_path, "r", encoding="utf-8") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

def obtener_referencia_6mwt(edad: int, sexo: str) -> float:
    sexo = str(sexo).upper()
    if 20 <= edad <= 30: return 660.0 if sexo == 'M' else 600.0
    elif 31 <= edad <= 40: return 640.0 if sexo == 'M' else 580.0
    elif 41 <= edad <= 50: return 620.0 if sexo == 'M' else 560.0
    elif 51 <= edad <= 60: return 600.0 if sexo == 'M' else 540.0
    elif 61 <= edad <= 70: return 580.0 if sexo == 'M' else 520.0
    elif 71 <= edad <= 80: return 540.0 if sexo == 'M' else 490.0
    elif edad > 80: return 490.0 if sexo == 'M' else 445.0
    return 450.0 # Valor por defecto

st.title("Análisis de Marcha (4MWT y 6MWT)")
col_walk1, col_walk2 = st.columns(2)

with col_walk1:
  with st.expander(
      "**Información Clínica y Biomecánica: Prueba 4MWT**", expanded=False
  ):
    st.markdown("""
        **Objetivo y Fundamento**
        
        El test de marcha en 4 metros (4MWT) cuantifica la dinámica de marcha en trayectos cortos diferenciando dos ritmos de ejecución independientes para evaluar la fragilidad y la reserva biomecánica.
        
        **Métricas de Referencia y Relevancia Clínica**
        * **VMC (Velocidad de Marcha Cómoda):** Velocidad a paso habitual y espontáneo. Evalúa la calificación SPPB de 1 a 4 puntos según el tiempo alcanzado.
        * **VMR (Velocidad de Marcha Rápida):** Velocidad máxima alcanzable de forma segura. Se utiliza para evaluar la Reserva de Velocidad ($VMR - VMC$).
        * **Utilidad:** Sirve como un predictor rápido y sensible de morbilidad, capacidad funcional y mortalidad en pacientes con ICFEp.
        """)

with col_walk2:
  with st.expander(
      "**Información Clínica y Biomecánica: Prueba 6MWT**", expanded=False
  ):
    st.markdown("""
        **Objetivo y Fundamento**
        
        El test de marcha de 6 minutos (6MWT) evalúa la respuesta submáxima al esfuerzo prolongado, ofreciendo un reflejo global del estado funcional cardiovascular, respiratorio y muscular.
        
        **Métricas de Referencia y Relevancia Clínica**
        * **Distancia Total Recorrida (m):** Parámetro principal de capacidad aeróbica y pronóstico en insuficiencia cardíaca.
        * **Degradación Cinemática:** Comparativa del rendimiento cinemático entre la primera y segunda mitad de la prueba para detectar fatiga funcional.
        * **Escala de Borg y Percepción de Esfuerzo:** Cuantifica la severidad de la fatiga muscular y la disnea autoreportada pre y post-prueba.
        * **Utilidad:** Fundamental para el seguimiento a largo plazo y la valoración de la respuesta a programas de rehabilitación cardíaca.
        """)

paciente_id = st.session_state.get("paciente_seleccionado")


df_resumen = eb.obtener_resumen_paciente(paciente_id)

if df_resumen.empty:
  st.info(f"El paciente `{paciente_id}` no tiene registros biomecánicos.")
  st.stop()

df_marcha = df_resumen[
    df_resumen["Tipo_prueba"].str.contains(
        "4MWT|6MWT|MARCHA|WALK", case=False, na=False
    )
].copy()

if df_marcha.empty:
  st.info(
      f"El paciente `{paciente_id}` no tiene pruebas de marcha registradas."
  )
  st.stop()

tipos_prueba = df_marcha["Tipo_prueba"].unique().tolist()
tabs = st.tabs([f"📋 {tipo}" for tipo in tipos_prueba])

for tab, tipo_prueba in zip(tabs, tipos_prueba):
  with tab:
    df_sub = df_marcha[df_marcha["Tipo_prueba"] == tipo_prueba]

    for _, row in df_sub.iterrows():
      id_p = row["PK_ID_prueba"]
      sesion = row.get("Estado_Sesion", "Control")
      fecha = row.get("Fecha", "S/F")

      res = eb.recambiar_y_calcular_prueba_desde_cinematica(id_p)
      if not res:
        res = {
            "tiempo_total": row.get("Tiempo_total", 0.0),
            "velocidad_media": row.get("Velocidad_media", 0.0),
            "desplazamiento_total": row.get("Desplazamiento", 0.0),
            "calidad_dato": row.get("Calidad_Dato", "Excelente"),
            "notes": "Métricas cargadas de la base de datos.",
            "derivadas": row.get("Derivadas_Dict", {}),
        }

      derivadas = res.get("derivadas", {})
      es_6mwt = (
          "6MWT" in tipo_prueba.upper()
          or "MARCHA_RESISTENCIA" in derivadas
          or "RESISTENCIA" in tipo_prueba.upper()
      )

      with st.expander(f"Sesión: **{sesion}**", expanded=True):

        st.markdown(
            f"<p style='color: #888888; font-size: 0.9em; margin-bottom:"
            f" 15px;'>Fecha: {fecha} | ID: <span style='color:"
            f" #27ae60;'>{id_p}</span></p>",
            unsafe_allow_html=True,
        )

        calidad_texto = res.get("calidad_dato", "Excelente")
        notas_texto = res.get("notes", "Sin observaciones.")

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
                        <div style="background-color: {bg_calidad}; padding: 16px; border-radius: 8px; min-height: 110px;">
                            <h5 style="color: {color_calidad}; margin-top: 0; margin-bottom: 8px; font-weight: bold;">Calidad del Dato:</h5>
                            <p style="color: {color_calidad}; font-size: 0.9em; font-weight: 500; margin: 0;">{calidad_texto}</p>
                        </div>
                        """,
              unsafe_allow_html=True,
          )
        with c_box2:
          st.markdown(
              f"""
                        <div style="background-color: #fefde8; padding: 16px; border-radius: 8px; min-height: 110px;">
                            <h5 style="color: #7d6608; margin-top: 0; margin-bottom: 8px; font-weight: bold;">Notas Clínicas:</h5>
                            <p style="color: #7d6608; font-size: 0.9em; font-weight: 500; margin: 0;">{notas_texto}</p>
                        </div>
                        """,
              unsafe_allow_html=True,
          )

        st.markdown("---")

        if es_6mwt:
          c1, c2 = st.columns(2)
          c1.metric(
              "Tiempo Total", f"{res.get('tiempo_total', 0.0):.2f} s"
          )
          c2.metric(
              "Velocidad Media", f"{res.get('velocidad_media', 0.0):.3f} m/s"
          )
        else:
          c1, c2, c3 = st.columns(3)
          c1.metric(
              "Tiempo Total", f"{res.get('tiempo_total', 0.0):.2f} s"
          )
          c2.metric(
              "Velocidad Media", f"{res.get('velocidad_media', 0.0):.3f} m/s"
          )
          c3.metric(
              "Desplazamiento Total",
              f"{res.get('desplazamiento_total', 0.0):.2f} m",
          )

        if "4MWT" in tipo_prueba.upper() or (
            "marcha" in derivadas and not "marcha_resistencia" in derivadas
        ):
          m = derivadas.get("marcha", {})

          es_vmr = (
              "VMR" in tipo_prueba.upper() or "RAPIDA" in tipo_prueba.upper()
          )
          v_med = float(
              m.get("velocidad_media_ms", res.get("velocidad_media", 0.0))
          )
          tiempo_4m = float(
              res.get('tiempo_total', 0.0)
          )

          reserva_v = None
          v_vmc = 0.0

          if es_vmr:
            df_vmc = df_marcha[
                df_marcha["Tipo_prueba"].str.contains(
                    "VMC|COMODA", case=False, na=False
                )
            ]
            if not df_vmc.empty:
              df_vmc_mismasesion = df_vmc[
                  df_vmc["Estado_Sesion"].str.strip().str.lower()
                  == str(sesion).strip().lower()
              ]
              row_vmc = (
                  df_vmc_mismasesion.iloc[0]
                  if not df_vmc_mismasesion.empty
                  else df_vmc.iloc[0]
              )

              res_vmc = eb.recambiar_y_calcular_prueba_desde_cinematica(
                  row_vmc["PK_ID_prueba"]
              )
              if res_vmc:
                v_vmc = float(
                    res_vmc.get("derivadas", {})
                    .get("marcha", {})
                    .get(
                        "velocidad_media_ms",
                        res_vmc.get("velocidad_media", 0.0),
                    )
                )
              else:
                v_vmc = float(row_vmc.get("Velocidad_media", 0.0))

            if v_vmc > 0 and v_med > 0:
              reserva_v = v_med - v_vmc

          if es_vmr:
            corte_fragil = 1.10
            corte_normal = 1.30
            label_corte = "Corte VMR (1.10 m/s)"

            if reserva_v is not None:
              if reserva_v < 0.10:
                estado_funcional = "Reserva Agotada / Muy Severa"
              elif reserva_v < 0.20:
                estado_funcional = "Reserva Limitada"
              else:
                estado_funcional = "Capacidad Adaptativa Normal"
            else:
              estado_funcional = (
                  "Capacidad Reducida"
                  if v_med < corte_fragil
                  else "Capacidad Preservada"
              )
          else:
            corte_fragil = 0.80
            corte_normal = 1.00
            label_corte = "Corte VMC (0.80 m/s)"

            if v_med < corte_fragil:
              estado_funcional = "Capacidad Reducida / Frágil"
            elif corte_fragil <= v_med < corte_normal:
              estado_funcional = "Riesgo / Limítrofe"
            else:
              estado_funcional = "Capacidad Normal"

          c1, c2 = st.columns(2)

          if es_vmr:
            if reserva_v is not None:
              c1.metric(
                  label="Reserva de Velocidad", value=f"{reserva_v:.2f} m/s"
              )
            else:
              c1.metric(
                  label="Reserva de Velocidad",
                  value="Sin prueba gemela",
                  delta=f"Requiere VMC ({sesion}) registrada",
              )
          else:
            if tiempo_4m <= 0 or tiempo_4m > 60.0:
              pts_sppb = 0
            elif tiempo_4m < 4.82:
              pts_sppb = 4
            elif tiempo_4m <= 6.20:
              pts_sppb = 3
            elif tiempo_4m <= 8.70:
              pts_sppb = 2
            else:
              pts_sppb = 1

            c1.metric(label="Calificación SPPB", value=f"{pts_sppb} / 4 Pts")

          c2.metric(
              label="Estado Funcional",
              value=estado_funcional,
              delta=f"{v_med - corte_fragil:+.2f} m/s vs. {label_corte}",
              delta_color="normal",
              delta_arrow = "off"
          )

          if es_vmr:
            st.markdown("---")
            if reserva_v is not None:
              fig_reserva = go.Figure(
                  go.Waterfall(
                      name="Reserva",
                      orientation="v",
                      measure=["absolute", "relative", "total"],
                      x=["VMC (Basal)", "Reserva (Δ)", "VMR (Pico)"],
                      textposition="outside",
                      text=[
                          f"{v_vmc:.2f} m/s",
                          f"{reserva_v:+.2f} m/s",
                          f"{v_med:.2f} m/s",
                      ],
                      y=[v_vmc, reserva_v, v_med],
                      connector={
                          "line": {"color": "#7f8c8d", "width": 2, "dash": "dot"}
                      },
                      decreasing={"marker": {"color": "#e74c3c"}},
                      increasing={
                          "marker": {
                              "color": (
                                  "#27ae60" if reserva_v >= 0.20 else "#e67e22"
                              )
                          }
                      },
                      totals={"marker": {"color": "#74bae9"}},
                  )
              )

              fig_reserva.add_hline(
                  y=v_vmc + 0.20,
                  line_dash="dash",
                  line_color="#c0392b",
                  line_width=2,
                  annotation_text="Umbral Mínimo Adaptativo (+0.20 m/s)",
                  annotation_position="bottom right",
              )

              fig_reserva.update_layout(
                  title=(
                      "<b>Desglose Estructural de la Capacidad de Marcha</b>"
                  ),
                  yaxis=dict(
                      title="Velocidad (m/s)", range=[0, max(2.0, v_med + 0.3)]
                  ),
                  height=350,
                  margin=dict(l=20, r=20, t=50, b=20),
                  paper_bgcolor="rgba(0,0,0,0)",
                  plot_bgcolor="rgba(0,0,0,0)",
              )
              st.plotly_chart(
                  fig_reserva,
                  use_container_width=True,
                  key=f"fig_reserva_{id_p}",
              )
            else:
              st.warning(
                  "⚠️ No se encontró una prueba VMC previa para calcular la"
                  " Reserva de Velocidad."
              )

        elif es_6mwt:
          mr = derivadas.get("marcha_resistencia", {})
          fases = mr.get("fases_3min", {})
          fisiol = mr.get("estimacion_fisiologica_estudio", {})

          distancia = mr.get(
              "distancia_total_recorrida_m",
              res.get("desplazamiento_total", 0.0),
          )
          st.session_state[f"distancia_6mwt_{paciente_id}"] = float(distancia)
          
          v_med = mr.get("velocidad_media_ms", res.get("velocidad_media", 0.5))
          v_pico = mr.get("velocidad_pico_ms", v_med * 1.3)
          fatiga_pct = fases.get("degradacion_cinematica_pct", 0.0)

          edad_paciente = int(df_resumen["Edad"].iloc[0]) if "Edad" in df_resumen.columns else 65
          sexo_paciente = str(df_resumen["Sexo"].iloc[0]) if "Sexo" in df_resumen.columns else "M"
          
          dist_esperada = obtener_referencia_6mwt(edad_paciente, sexo_paciente)
          diferencia = distancia - dist_esperada
          
          clase_nyha = eb.obtener_clase_nyha(distancia)

          c1, c2, c3, c4, c5 = st.columns(5)
          c1.metric(
              "Distancia Total",
              f"{distancia:.1f} m",
              delta=f"{diferencia:.1f} m vs. Sano ({dist_esperada:.0f} m)",
              delta_color="normal",
              delta_arrow="off"
          )
          c2.metric("Clase NYHA", clase_nyha)
          c3.metric("Índice de Fatiga", f"{fatiga_pct:.1f}%")
          c4.metric(
              "Borg Disnea (Est.)",
              f"{fisiol.get('borg_disnea_final', 'N/A')} / 10",
          )
          c5.metric(
              "Caída SpO₂ (Est.)",
              f"-{fisiol.get('caida_estimada_spo2_pct', 0.0)}%",
          )

          st.markdown("---")
          col_g1, col_g2 = st.columns([1.5, 1])

          with col_g1:
            v_f1 = fases.get("v_media_fase1_ms", v_med)
            v_f2 = fases.get("v_media_fase2_ms", v_med)

            fig_fatiga = go.Figure()
            fig_fatiga.add_trace(
                go.Bar(
                    x=[
                        "Velocidad Pico",
                        "Fase 1 (0-3 min)",
                        "Fase 2 (3-6 min)",
                        "Media Global",
                    ],
                    y=[v_pico, v_f1, v_f2, v_med],
                    marker_color=["#e74c3c", "#3498db", "#e67e22", "#7f8c8d"],
                    text=[
                        f"{v_pico:.2f} m/s",
                        f"{v_f1:.2f} m/s",
                        f"{v_f2:.2f} m/s",
                        f"{v_med:.2f} m/s",
                    ],
                    textposition="auto",
                    name="Cinemática Paciente",
                )
            )

            fig_fatiga.add_hrect(
                y0=1.20,
                y1=1.50,
                fillcolor="green",
                opacity=0.12,
                line_width=0,
                annotation_text="Rango Normal Sano (1.20 - 1.50 m/s)",
                annotation_position="top left",
            )
            fig_fatiga.add_hrect(
                y0=0.75,
                y1=1.05,
                fillcolor="orange",
                opacity=0.1,
                line_width=0,
                annotation_text="Ventana Funcional Habitual ICFEp",
                annotation_position="bottom left",
            )

            fig_fatiga.update_layout(
                title="Análisis Cinemático Bi-Fásico",
                yaxis_title="Velocidad de Marcha (m/s)",
                yaxis=dict(range=[0, max(1.6, v_pico * 1.2)]),
                height=380,
                showlegend=False,
            )
            st.plotly_chart(
                fig_fatiga,
                use_container_width=True,
                key=f"fig_fatiga_{id_p}",
            )

          with col_g2:

            borg_val_raw = fisiol.get("borg_piernas_final", None)
            try:
              borg_val = (
                  int(round(float(borg_val_raw)))
                  if borg_val_raw is not None
                  else None
              )
            except (ValueError, TypeError):
              borg_val = None

            if borg_val is None:
              badge_html = (
                  "<span style='background-color: #7f8c8d; color: white;"
                  " padding: 3px 8px; border-radius: 5px; font-weight:"
                  " bold;'>N/A</span>"
              )
            elif borg_val in [0, 1, 2]:
              desc = (
                  "Reposo total"
                  if borg_val == 0
                  else ("Esfuerzo muy suave" if borg_val == 1 else "Suave")
              )
              badge_html = (
                  f"<span style='background-color: #8bc34a; color: white;"
                  " padding: 3px 8px; border-radius: 5px; font-weight:"
                  f" bold;'>{borg_val}/10 - {desc}</span>"
              )
            elif borg_val in [3, 4]:
              desc = (
                  "Esfuerzo moderado" if borg_val == 3 else "Un poco duro"
              )
              badge_html = (
                  f"<span style='background-color: #fdd835; color: black;"
                  " padding: 3px 8px; border-radius: 5px; font-weight:"
                  f" bold;'>{borg_val}/10 - {desc}</span>"
              )
            elif borg_val in [5, 6]:
              badge_html = (
                  f"<span style='background-color: #fb8c00; color: white;"
                  " padding: 3px 8px; border-radius: 5px; font-weight:"
                  f" bold;'>{borg_val}/10 - Duro</span>"
              )
            elif borg_val in [7, 8, 9]:
              badge_html = (
                  f"<span style='background-color: #f4511e; color: white;"
                  " padding: 3px 8px; border-radius: 4px; font-weight:"
                  f" bold;'>{borg_val}/10 - Muy duro</span>"
              )
            else:
              badge_html = (
                  "<span style='background-color: #b71c1c; color: white;"
                  " padding: 3px 8px; border-radius: 5px; font-weight:"
                  " bold;'>10/10 - Esfuerzo máximo</span>"
              )

            st.markdown(
                f"• **Fatiga Muscular Piernas (Borg):** {badge_html}",
                unsafe_allow_html=True,
            )

            deg_val = fases.get("degradacion_cinematica_pct", 0.0)
            if deg_val > 15.0:
              badge_deg = (
                  "<span style='background-color: #e74c3c; color: white;"
                  " padding: 2px 8px; border-radius: 4px; font-weight:"
                  f" bold;'>ELEVADA</span>"
              )
            elif deg_val > 8.0:
              badge_deg = (
                  "<span style='background-color: #f39c12; color: white;"
                  " padding: 2px 8px; border-radius: 4px; font-weight:"
                  f" bold;'>MODERADA</span>"
              )
            else:
              badge_deg = (
                  "<span style='background-color: #2ecc71; color: white;"
                  " padding: 2px 8px; border-radius: 4px; font-weight:"
                  f" bold;'>BAJA / ESTABLE</span>"
              )

            st.markdown(
                f"<span style='display: inline-block;'>• <b>Degradación de Velocidad:</b> {badge_deg}</span>",
                help="Fase 1 (0-3 min) ➔ Fase 2 (3-6 min): Muestra la pérdida o ganancia de velocidad entre la primera y la segunda mitad de la prueba al evaluar el índice de fatiga.",
                unsafe_allow_html=True
            )

            if fatiga_pct > 15.0:
              st.error(
                  "**Alerta:** Degradación cinemática elevada durante los"
                  " últimos 3 minutos. Sugiere baja tolerancia al esfuerzo."
              )
            elif fatiga_pct > 8.0:
              st.warning(
                  "**Aviso:** Pérdida moderada de velocidad por fatiga"
                  " neuromuscular/respiratoria."
              )
            else:
              st.success(
                  "**Ritmo Estable:** Mantención homogénea de la velocidad"
                  " durante los 6 minutos."
              )

    es_tab_vmc = "VMC" in tipo_prueba.upper() or (
        "4MWT" in tipo_prueba.upper() and "VMR" not in tipo_prueba.upper()
    )

    if es_tab_vmc:
      v_control = None
      v_exp = None
      t_control = None
      t_exp = None

      for _, r_m in df_sub.iterrows():
        id_p = r_m["PK_ID_prueba"]
        s_tipo = str(r_m.get("Estado_Sesion", "")).strip().lower()

        # 1. Asegurar el cálculo desde la cinemática si aún no está en sesión
        res_p = st.session_state.derivadas_calculadas.get(id_p)
        if not res_p:
          res_p = eb.recambiar_y_calcular_prueba_desde_cinematica(id_p) or {}
          st.session_state.derivadas_calculadas[id_p] = res_p

        der_temp = res_p.get("derivadas", {})
        raw_v = der_temp.get("marcha", {}).get("velocidad_media_ms")
        if raw_v is None:
          raw_v = res_p.get("velocidad_media", r_m.get("Velocidad_media"))
        v_val = float(raw_v) if raw_v is not None and pd.notna(raw_v) else 0.0

        raw_t = der_temp.get("marcha", {}).get("tiempo_4m_s")
        t_val = (
            float(raw_t)
            if raw_t is not None and pd.notna(raw_t)
            else (4.0 / v_val if v_val > 0 else 0.0)
        )

        if "control" in s_tipo or "pre" in s_tipo or "t0" in s_tipo:
          v_control = v_val
          t_control = t_val
        elif "experimental" in s_tipo or "post" in s_tipo or "t1" in s_tipo:
          v_exp = v_val
          t_exp = t_val

      if v_control is not None and v_exp is not None:
        st.markdown("---")
        with st.expander(
            "**Evolución y Comparativa de Velocidad Media (Control vs"
            " Experimental)**",
            expanded=False,
        ):
          fig_ev = go.Figure()

          x_cats = ["Control", "Experimental"]

          x_vals = []
          y_vals = []
          if v_control is not None:
            x_vals.append(x_cats[0])
            y_vals.append(v_control)
          if v_exp is not None:
            x_vals.append(x_cats[1])
            y_vals.append(v_exp)

          max_y = max(y_vals) + 0.35 if y_vals else 1.5
          fig_ev.add_hrect(
              y0=1.00,
              y1=max_y,
              fillcolor="#2ecc71",
              opacity=0.08,
              line_width=0,
              annotation_text="Capacidad Normal (≥1.00 m/s)",
              annotation_position="top left",
          )
          fig_ev.add_hrect(
              y0=0.80,
              y1=1.00,
              fillcolor="#f39c12",
              opacity=0.10,
              line_width=0,
              annotation_text="Riesgo / Limítrofe (0.80 - 1.00 m/s)",
              annotation_position="top left",
          )
          fig_ev.add_hrect(
              y0=0.00,
              y1=0.80,
              fillcolor="#e74c3c",
              opacity=0.08,
              line_width=0,
              annotation_text="Frágil / Capacidad Reducida (<0.80 m/s)",
              annotation_position="bottom left",
          )

          color_linea = "#27ae60"

          if len(y_vals) == 2:
            color_linea = "#27ae60" if y_vals[1] >= y_vals[0] else "#c0392b"
            fig_ev.add_trace(
                go.Scatter(
                    x=x_vals,
                    y=y_vals,
                    mode="lines",
                    line=dict(color=color_linea, width=4, dash="solid"),
                    showlegend=False,
                    hoverinfo="skip",
                )
            )

          fig_ev.add_trace(
              go.Scatter(
                  x=x_vals,
                  y=y_vals,
                  mode="markers+text",
                  marker=dict(
                      size=18,
                      color=color_linea,
                      line=dict(width=3, color="white"),
                  ),
                  text=[f"<b>{v:.3f} m/s</b>" for v in y_vals],
                  textposition="top center",
                  textfont=dict(size=13, color="#2c3e50"),
                  name="Velocidad VMC",
              )
          )

          fig_ev.add_hline(
              y=0.80,
              line_dash="dot",
              line_color="#c0392b",
              line_width=2,
              annotation_text="Umbral Fragilidad (0.80 m/s)",
              annotation_position="bottom right",
          )

          fig_ev.update_layout(
              yaxis_title="Velocidad Media (m/s)",
              yaxis=dict(range=[0, max_y], gridcolor="#f0f2f6"),
              xaxis=dict(showgrid=False),
              height=380,
              margin=dict(l=20, r=20, t=50, b=30),
              showlegend=False,
              paper_bgcolor="rgba(0,0,0,0)",
              plot_bgcolor="rgba(0,0,0,0)",
          )

          st.plotly_chart(
              fig_ev,
              use_container_width=True,
              key=f"fig_comp_vmc_full_{tipo_prueba}",
          )

      else:
        st.info(
            "No hay suficientes registros para generar la comparativa de"
            " velocidad."
      )

col_volver, col_titulo = st.columns([1, 4])

with col_volver:
    if st.button("Volver a inicio", key="btn_back_mlhfq", type="secondary"):
        st.switch_page("frontend/views/dashboard.py") 