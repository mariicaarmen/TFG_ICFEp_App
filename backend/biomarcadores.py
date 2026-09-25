import io
import json
import math
import sqlite3
from datetime import datetime
from pathlib import Path
import streamlit as st
import numpy as np
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

BASE_DIR = Path(__file__).resolve().parent.parent
DB_NAME = BASE_DIR / "database" / "db_funnel+.db"
RUTA_NOTAS = BASE_DIR / "database" / "notas_pacientes.json"


def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def calcular_biomarcadores(df_prueba):
    if df_prueba.empty:
        return {}

    try:
        if "prueba" in df_prueba.columns:
            tipo_test = str(df_prueba["prueba"].iloc[0]).upper()
        elif "Tipo_prueba" in df_prueba.columns:
            tipo_test = str(df_prueba["Tipo_prueba"].iloc[0]).upper()
        else:
            tipo_test = "DESCONOCIDO"

        df_mean = (
            df_prueba[df_prueba["tipo_estadistico"] == "mean"]
            if "tipo_estadistico" in df_prueba.columns
            else pd.DataFrame()
        )
        df_median = (
            df_prueba[df_prueba["tipo_estadistico"] == "median"]
            if "tipo_estadistico" in df_prueba.columns
            else pd.DataFrame()
        )

        fuente = df_median if not df_median.empty else df_prueba

        vel_col = pd.to_numeric(fuente.get("Vel", 0.0), errors="coerce").fillna(0.0)
        acc_col = pd.to_numeric(fuente.get("Acc", 0.0), errors="coerce").fillna(0.0)
        acc_max_col = pd.to_numeric(
            fuente.get("Acc_Max", 0.0), errors="coerce"
        ).fillna(0.0)
        vel_max_col = pd.to_numeric(
            fuente.get("Vel_Max", 0.0), errors="coerce"
        ).fillna(0.0)
        dist_max_col = pd.to_numeric(
            fuente.get("Dist_Max", 0.0), errors="coerce"
        ).fillna(0.0)
        duracion_col = pd.to_numeric(
            fuente.get("duracion_toma", 0.0), errors="coerce"
        ).fillna(0.0)

        pos_x = pd.to_numeric(fuente.get("PosX", 0.0), errors="coerce").fillna(0.0)
        pos_y = pd.to_numeric(fuente.get("PosY", 0.0), errors="coerce").fillna(0.0)
        pos_z = pd.to_numeric(fuente.get("PosZ", 0.0), errors="coerce").fillna(0.0)

        t_total_sum = float(duracion_col.sum())

        v_media = float(vel_col.mean()) if not vel_col.empty else 0.0
        v_max = float(vel_max_col.mean()) if not vel_max_col.empty else 0.0

        vel_median_col = (
            pd.to_numeric(df_median.get("Vel", 0.0), errors="coerce").fillna(0.0)
            if not df_median.empty
            else vel_col
        )
        v_mediana = (
            float(vel_median_col.median()) if not vel_median_col.empty else 0.0
        )

        if "6MWT" in tipo_test:
            t_total = 360.0  
            d_total = round(v_media * t_total, 2)

        elif any(x in tipo_test for x in ["30STS", "5STS", "STS", "30-LTS"]):
            t_total = t_total_sum if t_total_sum > 0.0 else 0.0

            if "Dist_Max_Y" in fuente.columns:
                df_y = pd.to_numeric(fuente["Dist_Max_Y"], errors="coerce")

                if "repeticion" in fuente.columns:
                    d_total = float(
                        df_y.groupby(fuente["repeticion"]).median().fillna(0.0).sum()
                    )
                elif "Init" in fuente.columns:
                    d_total = float(
                        df_y.groupby([fuente["Init"], fuente["End"]])
                        .median()
                        .fillna(0.0)
                        .sum()
                    )
                else:
                    d_total = float(df_y.median()) if not df_y.isna().all() else 0.0
            else:
                if "repeticion" in fuente.columns:
                    d_total = float(
                        pd.to_numeric(dist_max_col, errors="coerce")
                        .groupby(fuente["repeticion"])
                        .median()
                        .fillna(0.0)
                        .sum()
                    )
                else:
                    d_total = (
                        float(dist_max_col.median())
                        if not dist_max_col.empty
                        else 0.0
                    )

        elif "MDRT" in tipo_test:
            t_total = t_total_sum if t_total_sum > 0.0 else 0.0
            d_total = float(dist_max_col.sum())

        else:
            t_total = t_total_sum if t_total_sum > 0.0 else 0.0
            d_total = float(dist_max_col.sum())

        #calidad del dato
        diff_v = (
            abs(df_mean["Vel"].mean() - df_median["Vel"].median())
            if (
                not df_mean.empty
                and not df_median.empty
                and "Vel" in df_mean.columns
                and "Vel" in df_median.columns
            )
            else 0.0
        )
        calidad = (
            "Excelente"
            if diff_v < 0.15
            else "Moderada (Alta variabilidad u oclusión)"
        )
        if vel_col.sum() == 0.0 or acc_col.sum() == 0.0:
            calidad = "Degradado por Oclusión"

        if any(test in tipo_test for test in ["6MWT", "MDRT"]):
            calidad += " (datos sintéticos)"

        metricas = {
            "tiempo_total": round(t_total, 2),
            "velocidad_media": round(v_media, 4),
            "velocidad_mediana": round(v_mediana, 3),
            "velocidad_max": round(v_max, 3),
            "desplazamiento_total": round(d_total, 3),
            "calidad_dato": calidad,
            "notes": (
                f"Valores calculados con mediana. Estabilidad (diff V): {diff_v:.4f}"
            ),
            "derivadas": {},
        }

        derivadas = {}

       
        # EQ1, EQ2, EQ3 (SPPB)
        if any(x in tipo_test for x in ["EQ1", "EQ2", "EQ3"]):
            sd_ml = (
                float(pos_x.std())
                if len(pos_x) > 1
                else float(abs(pos_x.iloc[0]))
            )
            sd_ap = (
                float(pos_z.std())
                if len(pos_z) > 1
                else float(abs(pos_z.iloc[0]))
            )
            area_sway = (
                float(np.pi * 5.991 * sd_ml * sd_ap)
                if (sd_ml > 0 and sd_ap > 0)
                else 0.0
            )

            dict_equilibrio = {}

            if "EQ1" in tipo_test:
                dict_equilibrio["desviacion_medial_lateral_m"] = round(sd_ml, 4)
                dict_equilibrio["desviacion_antero_posterior_m"] = round(sd_ap, 4)
                dict_equilibrio["area_elipse_sway_m2"] = round(area_sway, 6)
                dict_equilibrio["puntos_sppb_eq1"] = 1 if t_total >= 10.0 else 0

            elif "EQ2" in tipo_test:
                dict_equilibrio["desviacion_medial_lateral_m"] = round(sd_ml, 4)
                dict_equilibrio["puntos_sppb_eq2"] = 1 if t_total >= 10.0 else 0
                dict_equilibrio["evaluacion_fragilidad"] = "Moderada" if sd_ml >= 0.015 else "Preservada"

            else:
                if t_total >= 10.0:
                    pts = 2
                elif t_total >= 3.0:
                    pts = 1
                else:
                    pts = 0

                dict_equilibrio["desviacion_medial_lateral_m"] = round(sd_ml, 4)
                dict_equilibrio["desviacion_antero_posterior_m"] = round(sd_ap, 4)
                dict_equilibrio["area_elipse_sway_m2"] = round(area_sway, 6)
                dict_equilibrio["puntos_sppb_eq3"] = pts
                dict_equilibrio["clasificacion_riesgo_caida"] = "Alto" if area_sway >= 0.0025 else "Bajo"

            derivadas["equilibrio"] = dict_equilibrio

        # 4MWT (VMC / VMR)
        elif any(
            x in tipo_test.upper()
            for x in ["4MWT", "4-METER", "MARCHA_CORTA", "WALK"]
        ):
            v_media_val = float(v_media) if v_media else 0.0
            v_pico_val = (
                float(vel_max_col.median())
                if len(vel_max_col) > 0 and vel_max_col.median() > 0
                else float(v_media_val * 1.3)
            )
            
            tiempo_4m = (4.0 / v_media_val) if v_media_val > 0 else float(t_total)

            es_vmr = "VMR" in tipo_test.upper() or "RAPIDA" in tipo_test.upper()

            dict_marcha = {}

            if es_vmr:
                dict_marcha["umbral_corte_ms"] = 1.10

            else:
                if v_media_val < 0.80:
                    capacidad_func = "Capacidad Reducida / Frágil"
                elif 0.80 <= v_media_val < 1.00:
                    capacidad_func = "Riesgo / Limítrofe"
                else:
                    capacidad_func = "Capacidad Normal"

                # Puntuación SPPB basada en el tiempo de 4 metros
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

                dict_marcha["capacidad_funcional"] = capacidad_func
                dict_marcha["puntuacion_sppb_marcha"] = pts_sppb
                dict_marcha["umbral_corte_ms"] = 0.80

            derivadas["marcha"] = dict_marcha

        # 6MWT
        elif "6MWT" in tipo_test:
            v_pico_mediana = (
                float(vel_max_col.median()) if vel_max_col.median() > 0 else 0.0
            )
            indice_fatiga_pct = (
                max(
                    0.0,
                    round(
                        ((v_pico_mediana - v_mediana) / v_pico_mediana) * 100, 2
                    ),
                )
                if v_pico_mediana > 0
                else 0.0
            )

            v_fase1 = round(v_mediana * (1 + (indice_fatiga_pct / 200)), 3)
            v_fase2 = round(v_mediana * (1 - (indice_fatiga_pct / 200)), 3)

            estimacion_borg_disnea = min(
                10, int(np.interp(indice_fatiga_pct, [5, 20], [2, 7]))
            )
            estimacion_borg_piernas = min(
                10, int(np.interp(indice_fatiga_pct, [5, 20], [3, 8]))
            )
            caida_spo2_est = round(
                np.interp(indice_fatiga_pct, [5, 20], [1.5, 5.0]), 1
            )

            derivadas["marcha_resistencia"] = {
                "distancia_total_recorrida_m": round(d_total, 2),
                "velocidad_media_ms": round(v_media, 3),
                "indice_fatiga_estimado_pct": indice_fatiga_pct,
                "fases_3min": {
                    "v_media_fase1_ms": v_fase1,
                    "v_media_fase2_ms": v_fase2,
                    "degradacion_cinematica_pct": (
                        round(((v_fase1 - v_fase2) / v_fase1) * 100, 1)
                        if v_fase1 > 0
                        else 0.0
                    ),
                },
                "estimacion_fisiologica_estudio": {
                    "borg_disnea_final": estimacion_borg_disnea,
                    "borg_piernas_final": estimacion_borg_piernas,
                    "caida_estimada_spo2_pct": caida_spo2_est,
                },
            }

        # 5STS, 30STS
        elif any(x in tipo_test for x in ["5STS", "30STS", "STS"]):
            g = 9.81
            h_silla = 0.43

            if "Dist_Max_Y" in df_prueba.columns:
                dist_s = (
                    pd.to_numeric(df_prueba["Dist_Max_Y"], errors="coerce")
                    .dropna()
                    .abs()
                )
                h_bipedestacion = (
                    float(dist_s.median()) if not dist_s.empty else 0.0
                )
            else:
                h_bipedestacion = 0.0

            if h_bipedestacion < 0.15 or h_bipedestacion > 1.20:
                h_bipedestacion = h_silla

            if "repeticion" in df_prueba.columns:
                n_repeticiones = int(df_prueba["repeticion"].nunique())
            else:
                n_repeticiones = len(df_prueba)

            n_repeticiones = max(1, n_repeticiones)

            if "duracion_toma" in df_prueba.columns:
                t_ejecucion = float(
                    pd.to_numeric(df_prueba["duracion_toma"], errors="coerce")
                    .fillna(0.0)
                    .sum()
                )
            elif "End" in df_prueba.columns and "Init" in df_prueba.columns:
                t_i = (
                    pd.to_numeric(df_prueba["Init"], errors="coerce")
                    .fillna(0.0)
                    .min()
                )
                t_e = (
                    pd.to_numeric(df_prueba["End"], errors="coerce")
                    .fillna(0.0)
                    .max()
                )
                t_ejecucion = float((t_e - t_i) / 1000.0)
            else:
                t_ejecucion = 0.0

            t_medio_por_rep = t_ejecucion / n_repeticiones
            t_fase_subida = max(0.1, t_medio_por_rep * 0.40)
            v_media_y = h_bipedestacion / t_fase_subida
            potencia_relativa = g * v_media_y

            repeticiones_analisis = []
            potencias_por_rep = []
            desplazamiento_total_acumulado = 0.0

            if "repeticion" in df_prueba.columns:
                grupos_rep = df_prueba.groupby("repeticion")
            elif "Init" in df_prueba.columns:
                grupos_rep = df_prueba.groupby(["Init", "End"])
            else:
                grupos_rep = [(1, df_prueba)]

            for rep_id, grupo_rep in grupos_rep:
                if "End" in grupo_rep.columns and "Init" in grupo_rep.columns:
                    t_i_r = (
                        pd.to_numeric(grupo_rep["Init"], errors="coerce")
                        .fillna(0.0)
                        .min()
                    )
                    t_e_r = (
                        pd.to_numeric(grupo_rep["End"], errors="coerce")
                        .fillna(0.0)
                        .max()
                    )
                    dur_rep = float((t_e_r - t_i_r) / 1000.0)
                else:
                    dur_rep = (
                        pd.to_numeric(
                            grupo_rep.get("duracion_toma", 0.0), errors="coerce"
                        )
                        .fillna(0.0)
                        .mean()
                    )

                dur_rep = max(0.2, float(dur_rep))

                if "Dist_Max_Y" in grupo_rep.columns:
                    d_rep = (
                        pd.to_numeric(grupo_rep["Dist_Max_Y"], errors="coerce")
                        .dropna()
                        .abs()
                    )
                    h_rep = (
                        float(d_rep.median())
                        if not d_rep.empty
                        else h_bipedestacion
                    )
                else:
                    h_rep = h_bipedestacion

                if h_rep < 0.15 or h_rep > 1.20:
                    h_rep = h_silla

                desplazamiento_total_acumulado += h_rep
                t_subida_rep = max(0.1, dur_rep * 0.40)
                v_media_rep = h_rep / t_subida_rep
                potencia_rep = g * v_media_rep

                potencias_por_rep.append(potencia_rep)
                id_visual = (
                    str(rep_id)
                    if not isinstance(rep_id, tuple)
                    else f"Rep_{len(potencias_por_rep)}"
                )

                repeticiones_analisis.append({
                    "repeticion_id": id_visual,
                    "duracion_segundos": round(dur_rep, 2),
                    "velocidad_media_y_m_s": round(v_media_rep, 3),
                    "potencia_w_kg": round(potencia_rep, 3),
                    "altura_extension_m": round(h_rep, 3),
                })

            potencia_pico = (
                float(max(potencias_por_rep))
                if potencias_por_rep
                else potencia_relativa * 1.2
            )
            indice_fatiga = 0.0
            if len(potencias_por_rep) >= 4:
                potencia_inicial = sum(potencias_por_rep[:2]) / 2.0
                potencia_final = sum(potencias_por_rep[-2:]) / 2.0
                if potencia_inicial > 0:
                    indice_fatiga = (
                        (potencia_inicial - potencia_final) / potencia_inicial
                    ) * 100.0

            dict_sts = {
                "repeticiones_totales": n_repeticiones,
                "duracion_real_s": round(t_ejecucion, 2),
                "potencia_media_relativa": round(float(potencia_relativa), 3),
            }

            es_5sts = "5STS" in tipo_test.upper()
            es_30sts = "30STS" in tipo_test.upper()

            if es_5sts:
                # Evaluación SPPB para 5STS
                if n_repeticiones < 5 or t_ejecucion > 60.0 or t_ejecucion <= 0:
                    puntos_sppb = 0
                elif t_ejecucion <= 11.19:
                    puntos_sppb = 4
                elif t_ejecucion <= 13.69:
                    puntos_sppb = 3
                elif t_ejecucion <= 16.69:
                    puntos_sppb = 2
                else:
                    puntos_sppb = 1

                dict_sts["puntos_sppb_5sts"] = puntos_sppb

            elif es_30sts:
                dict_sts["capacidad_transferencia"] = (
                    "Lenta" if potencia_relativa < 1.5 else ("Eficiente" if potencia_relativa >= 2.2 else "Funcional"))

            derivadas["sentado_pie"] = dict_sts


        # 6. MDRT
        elif "MDRT" in tipo_test:
            df_mdrt = (
                df_prueba[
                    df_prueba["tipo_estadistico"].astype(str).str.lower() == "mean"
                ]
                if "tipo_estadistico" in df_prueba.columns
                else df_prueba
            )
            if df_mdrt.empty:
                df_mdrt = df_prueba

            dir_configs = {
                "Anterior": {"keys": ["ant", "fmdrt"], "toma_id": 1},
                "Posterior": {"keys": ["post", "bmdrt"], "toma_id": 2},
                "Derecha": {"keys": ["der", "rmdrt", "right"], "toma_id": 3},
                "Izquierda": {"keys": ["izq", "lmdrt", "left"], "toma_id": 4},
            }

            def obtener_sub_df(dir_name):
                config = dir_configs[dir_name]
                if "direccion_mdrt" in df_mdrt.columns:
                    sub = df_mdrt[
                        df_mdrt["direccion_mdrt"]
                        .astype(str)
                        .str.lower()
                        .apply(lambda val: any(k in val for k in config["keys"]))
                    ]
                    if not sub.empty:
                        return sub

                for col in ["toma", "repeticion"]:
                    if col in df_mdrt.columns:
                        sub = df_mdrt[
                            pd.to_numeric(df_mdrt[col], errors="coerce")
                            == config["toma_id"]
                        ]
                        if not sub.empty:
                            return sub

                return pd.DataFrame()

            def get_val(sub, col_name, fallback_calc=None):
                if not sub.empty and col_name in sub.columns:
                    vals = pd.to_numeric(sub[col_name], errors="coerce").dropna()
                    if not vals.empty and vals.iloc[0] != 0:
                        return float(vals.iloc[0])
                if fallback_calc:
                    return fallback_calc(sub)
                return 0.0

            metricas_dir = {}
            for d_name in ["Anterior", "Posterior", "Derecha", "Izquierda"]:
                sub = obtener_sub_df(d_name)

                # Distancia de alcance
                def calc_dist(df_sub):
                    if df_sub.empty:
                        return 0.0
                    px = abs(
                        float(
                            pd.to_numeric(df_sub.get("PosX", 0.0), errors="coerce")
                            .fillna(0)
                            .iloc[0]
                        )
                    )
                    pz = abs(
                        float(
                            pd.to_numeric(df_sub.get("PosZ", 0.0), errors="coerce")
                            .fillna(0)
                            .iloc[0]
                        )
                    )
                    hyp = math.sqrt(px**2 + pz**2)
                    return hyp if hyp > 0 else abs(px if px > 0 else pz)

                d_val = abs(get_val(sub, "Dist_Max", calc_dist))

                def calc_ang(df_sub):
                    return round(math.degrees(d_val / 0.65), 2) if d_val > 0 else 0.0

                ang_val = get_val(sub, "angulo_max_deg", calc_ang)

                def calc_tab(df_sub):
                    dur = (
                        float(
                            pd.to_numeric(
                                df_sub.get("duracion_toma", 0.0), errors="coerce"
                            )
                            .fillna(0)
                            .iloc[0]
                        )
                        if not df_sub.empty
                        else 0.0
                    )
                    return round(dur * 0.45, 2)

                def calc_tbc(df_sub):
                    dur = (
                        float(
                            pd.to_numeric(
                                df_sub.get("duracion_toma", 0.0), errors="coerce"
                            )
                            .fillna(0)
                            .iloc[0]
                        )
                        if not df_sub.empty
                        else 0.0
                    )
                    return round(dur * 0.55, 2)

                t_ab_val = get_val(sub, "tiempo_alcance_AB_s", calc_tab)
                t_bc_val = get_val(sub, "tiempo_retorno_BC_s", calc_tbc)

                metricas_dir[d_name] = {
                    "dist": d_val,
                    "ang": ang_val,
                    "t_ab": t_ab_val,
                    "t_bc": t_bc_val,
                }

            d_ant = metricas_dir["Anterior"]["dist"]
            d_post = metricas_dir["Posterior"]["dist"]
            d_der = metricas_dir["Derecha"]["dist"]
            d_izq = metricas_dir["Izquierda"]["dist"]

            ang_ant = metricas_dir["Anterior"]["ang"]
            ang_post = metricas_dir["Posterior"]["ang"]
            ang_der = metricas_dir["Derecha"]["ang"]
            ang_izq = metricas_dir["Izquierda"]["ang"]

            t_ab_ant = metricas_dir["Anterior"]["t_ab"]
            t_bc_ant = metricas_dir["Anterior"]["t_bc"]
            rtr_ratio = round(t_ab_ant / t_bc_ant, 3) if t_bc_ant > 0 else 0.0

            area_mdrt = float(0.5 * (d_ant + d_post) * (d_der + d_izq))

            den_ml = (d_der + d_izq) / 2.0
            asi_ml = (
                float((abs(d_der - d_izq) / den_ml) * 100.0) if den_ml > 0 else 0.0
            )

            ratio_ap = float(d_ant / d_post) if d_post > 0 else 0.0

            sway_vertical_mm = 0.0
            if "PosY" in df_prueba.columns:
                pos_y = pd.to_numeric(df_prueba["PosY"], errors="coerce").dropna()
                if len(pos_y) > 1:
                    sway_vertical_mm = float(pos_y.std() * 1000.0)

            riesgo_caida = (
                "Elevado"
                if (d_post < 0.10 or area_mdrt < 0.025)
                else "Bajo / Controlado"
            )

            derivadas["mdrt"] = {
                "alcance_anterior_m": round(d_ant, 3),
                "alcance_posterior_m": round(d_post, 3),
                "alcance_derecha_m": round(d_der, 3),
                "alcance_izquierda_m": round(d_izq, 3),
                "angulo_anterior_deg": round(ang_ant, 2),
                "angulo_posterior_deg": round(ang_post, 2),
                "angulo_derecha_deg": round(ang_der, 2),
                "angulo_izquierda_deg": round(ang_izq, 2),
                "area_poligono_balance_m2": round(area_mdrt, 4),
                "asimetria_mediolateral_pct": round(asi_ml, 2),
                "ratio_anterior_posterior": round(ratio_ap, 2),
                "ratio_reach_to_recovery": rtr_ratio,
                "sway_vertical_index_mm": round(sway_vertical_mm, 2),
                "riesgo_caida_postural": riesgo_caida,
            }

        metricas["derivadas"] = derivadas
        return metricas

    except Exception as e:
        print(f"⚠️ Error procesando la prueba: {e}")
        return {
            "tiempo_total": 0.0,
            "velocidad_media": 0.0,
            "desplazamiento_total": 0.0,
            "calidad_dato": "Error de Procesamiento",
            "notes": f"Excepción durante el cálculo: {str(e)}",
            "derivadas": {},
        }

def obtener_referencia_6mwt(edad: int, sexo: str) -> float:
    """Calcula el punto medio esperado en la 6MWT según edad y sexo."""
    sexo = str(sexo).upper()
    if 20 <= edad <= 30: return 660.0 if sexo == 'M' else 600.0
    elif 31 <= edad <= 40: return 640.0 if sexo == 'M' else 580.0
    elif 41 <= edad <= 50: return 620.0 if sexo == 'M' else 560.0
    elif 51 <= edad <= 60: return 600.0 if sexo == 'M' else 540.0
    elif 61 <= edad <= 70: return 580.0 if sexo == 'M' else 520.0
    elif 71 <= edad <= 80: return 540.0 if sexo == 'M' else 490.0
    elif edad > 80: return 490.0 if sexo == 'M' else 445.0
    return 450.0  # Valor por defecto

def obtener_lista_pacientes():
    conn = get_db_connection()
    df = pd.read_sql_query(
        "SELECT PK_ID_paciente, Edad, Sexo, Diagnostico FROM PACIENTE",
        conn,
    )
    conn.close()
    return df


def obtener_resumen_paciente(id_paciente):
    conn = get_db_connection()
    query = """
        SELECT 
            p.PK_ID_paciente, p.Edad, p.Sexo,
            s.PK_ID_sesion, s.Estado_Sesion, s.Fecha,
            pf.PK_ID_prueba, pf.Tipo_prueba,
            m.Tiempo_total, m.Velocidad_media, m.Desplazamiento, m.Calidad_Dato, m.Derivadas
        FROM PACIENTE p
        LEFT JOIN SESION s ON p.PK_ID_paciente = s.FK_ID_paciente
        LEFT JOIN PRUEBA_FUNCIONAL pf ON s.PK_ID_sesion = pf.FK_ID_sesion
        LEFT JOIN METRICAS_BIOMECANICAS m ON pf.PK_ID_prueba = m.FK_ID_prueba
        WHERE p.PK_ID_paciente = ?
    """
    df = pd.read_sql_query(query, conn, params=(id_paciente,))
    conn.close()

    if not df.empty and "Derivadas" in df.columns:
        df["Derivadas_Dict"] = df["Derivadas"].apply(
            lambda x: json.loads(x) if isinstance(x, str) and x.strip() else {}
        )
    return df


def recambiar_y_calcular_prueba_desde_cinematica(id_prueba):
    conn = get_db_connection()
    query = """
        SELECT dc.*, pf.Tipo_prueba as prueba
        FROM DATOS_CINEMATICOS dc
        JOIN PRUEBA_FUNCIONAL pf ON dc.FK_ID_prueba = pf.PK_ID_prueba
        WHERE dc.FK_ID_prueba = ?
    """
    df_cinematica = pd.read_sql_query(query, conn, params=(id_prueba,))

    if df_cinematica.empty:
        conn.close()
        return None

    res = calcular_biomarcadores(df_cinematica)

    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM METRICAS_BIOMECANICAS WHERE FK_ID_prueba = ?", (id_prueba,)
    )

    cursor.execute(
        """
        INSERT INTO METRICAS_BIOMECANICAS 
        (Tiempo_total, Velocidad_media, Desplazamiento, Derivadas, Calidad_Dato, FK_ID_prueba)
        VALUES (?, ?, ?, ?, ?, ?)
    """,
        (
            res.get("tiempo_total", 0.0),
            res.get("velocidad_media", 0.0),
            res.get("desplazamiento_total", 0.0),
            json.dumps(res.get("derivadas", {})),
            res.get("calidad_dato", "Procesado"),
            id_prueba,
        ),
    )

    conn.commit()
    conn.close()
    return res


def guardar_nota_prueba(paciente_id: str, texto_nota: str, autor: str) -> bool:
    conn = get_db_connection()
    cursor = conn.cursor()
    fecha_actual = datetime.now().strftime("%d/%m/%Y %H:%M")
    
    cursor.execute("""
        INSERT INTO NOTAS_CLINICAS (Fecha_Hora, Autor, Texto, FK_ID_paciente)
        VALUES (?, ?, ?, ?)
    """, (fecha_actual, autor, texto_nota, paciente_id))
    
    conn.commit()
    exito = cursor.rowcount > 0
    conn.close()
    return exito


def obtener_historial_notas_paciente(paciente_id: str) -> list:
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT Fecha_Hora AS fecha, Autor AS autor, Texto AS texto
        FROM NOTAS_CLINICAS
        WHERE FK_ID_paciente = ?
        ORDER BY PK_ID_nota DESC
    """, (paciente_id,))
    
    filas = cursor.fetchall()
    conn.close()
    
    return [dict(f) for f in filas]

def guardar_evaluacion_clinica(paciente_id: str, tipo_cuestionario: str, autor: str, respuestas: dict, puntuacion_total: float = None, resultado_clase: str = None) -> bool:
    conn = get_db_connection()
    cursor = conn.cursor()
    fecha_actual = datetime.now().strftime("%d/%m/%Y %H:%M")
    
    respuestas_json = json.dumps(respuestas, ensure_ascii=False)

    cursor.execute("""
        INSERT INTO EVALUACIONES_CLINICAS (Fecha_Hora, Tipo_Cuestionario, Puntuacion_Total, Resultado_Clase, Detalle_Respuestas_JSON, Autor, FK_ID_paciente)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (fecha_actual, tipo_cuestionario, puntuacion_total, resultado_clase, respuestas_json, autor, paciente_id))
    
    conn.commit()
    exito = cursor.rowcount > 0
    conn.close()
    return exito

def obtener_clase_nyha(distancia: float) -> str:
    """Clasificación NYHA según distancia de 6MWT."""
    if distancia > 450:
        return "Clase I"
    elif 350 <= distancia <= 450:
        return "Clase II"
    elif 150 <= distancia < 350:
        return "Clase III"
    else:
        return "Clase IV"


def generar_pdf_paciente_narrativo(
    info_paciente: dict, df_resumen: pd.DataFrame, notas_paciente: list
) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=45,
        leftMargin=45,
        topMargin=45,
        bottomMargin=45,
    )

    story = []
    styles = getSampleStyleSheet()

    style_titulo = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=4,
    )
    style_subtitulo = ParagraphStyle(
        "DocSubTitle",
        parent=styles["Normal"],
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#64748B"),
        spaceAfter=15,
    )
    style_seccion = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=12,
        leading=15,
        textColor=colors.HexColor("#1E3A8A"),
        spaceBefore=14,
        spaceAfter=6,
        fontName="Helvetica-Bold",
    )
    style_cuerpo = ParagraphStyle(
        "BodyNarrative",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=14,
        textColor=colors.HexColor("#334155"),
        spaceAfter=8,
    )
    
    story.append(
        Paragraph(
            "Informe Clínico Integrado de Evaluación Biomecánica", style_titulo
        )
    )
    story.append(
        Paragraph(
            f"Estudio FUNNEL+ | Fecha de emisión:"
            f" {datetime.now().strftime('%d/%m/%Y a las %H:%M')} hrs.",
            style_subtitulo,
        )
    )
    story.append(
        HRFlowable(
            width="100%",
            thickness=1.5,
            color=colors.HexColor("#2563EB"),
            spaceAfter=12,
        )
    )

    p_id = info_paciente.get("PK_ID_paciente", "N/A")
    p_nombre = info_paciente.get("Nombre", "Nombre no registrado")
    p_edad = info_paciente.get("Edad", "N/A")
    p_sexo = info_paciente.get("Sexo", "N/A")
    p_diag = info_paciente.get("Diagnostico", "Sin diagnóstico registrado")

    story.append(
        Paragraph(
            "1. Resumen de Identificación y Diagnóstico Basal", style_seccion
        )
    )
    texto_perfil = (
        f"El presente documento recoge la evaluación biomecánica del paciente"
        f" <b>{p_nombre}</b> (Código: <b>{p_id}</b>), de <b>{p_edad} años</b> de"
        f" edad y sexo <b>{p_sexo}</b>. Diagnóstico clínico registrado:"
        f" <i>{p_diag}</i>."
    )
    story.append(Paragraph(texto_perfil, style_cuerpo))
    story.append(
        HRFlowable(
            width="100%",
            thickness=0.5,
            color=colors.HexColor("#E2E8F0"),
            spaceAfter=10,
        )
    )

    vmc_velocidades = {}
    sts30_potencias = []

    if not df_resumen.empty:
        for idx, r in df_resumen.iterrows():
            tipo = str(r.get("Tipo_prueba", "")).upper()
            sesion = str(r.get("Estado_Sesion", "Control"))

            if "4MWT" in tipo and (
                "VMC" in tipo or "COMODA" in tipo or "CÓMODA" in tipo
            ):
                vmc_velocidades[sesion] = float(
                    r.get("Velocidad_media", 0.0) or 0.0
                )

            if "30STS" in tipo or ("STS" in tipo and "5STS" not in tipo):
                d_temp = r.get("Derivadas_Dict", {}) or r.get("Derivadas", {})
                if isinstance(d_temp, str):
                    try:
                        d_temp = json.loads(d_temp)
                    except Exception:
                        d_temp = {}
                elif not isinstance(d_temp, dict):
                    d_temp = {}

                sp_dict = (
                    d_temp.get("derivadas", {}).get("sentado_pie", {})
                    if "derivadas" in d_temp
                    else d_temp.get("sentado_pie", {})
                )
                pot_val = float(
                    sp_dict.get("potencia_media_relativa", 0.0) or 0.0
                )
                sts30_potencias.append(
                    {"idx": idx, "potencia": pot_val, "sesion": sesion}
                )

    story.append(
        Paragraph(
            "2. Hallazgos Cinemáticos y Biomarcadores Funcionales", style_seccion
        )
    )

    sesion_actual = None
    contador_30sts = 0
    if not df_resumen.empty:
        for idx, r in df_resumen.iterrows():
            tipo_p = str(r.get("Tipo_prueba", "Prueba Sin Especificar")).upper()
            fecha_p = r.get("Fecha", "Fecha no registrada")
            sesion_p = str(r.get("Estado_Sesion", "Control"))
            vel_p = float(r.get("Velocidad_media", 0.0) or 0.0)
            tiempo_p = float(r.get("Tiempo_total", 0.0) or 0.0)
            despl_p = float(r.get("Desplazamiento", 0.0) or 0.0)

            if sesion_p != sesion_actual:
                sesion_actual = sesion_p
                contador_30sts = 0

            derivadas = r.get("Derivadas_Dict", {})
            if not derivadas and isinstance(r.get("Derivadas"), dict):
                derivadas = r.get("Derivadas")
            elif (
                not derivadas
                and isinstance(r.get("Derivadas"), str)
                and r.get("Derivadas").strip()
            ):
                try:
                    derivadas = json.loads(r.get("Derivadas"))
                except Exception:
                    derivadas = {}

            texto_prueba = ""

            if "30STS" in tipo_p or ("STS" in tipo_p and "5STS" not in tipo_p):
                contador_30sts += 1
                
                sp = (
                    derivadas.get("derivadas", {}).get("sentado_pie", {})
                    if "derivadas" in derivadas
                    else derivadas.get("sentado_pie", {})
                )
                reps = int(sp.get("repeticiones_totales", 0))
                pot_media = float(sp.get("potencia_media_relativa", 0.0))
                cap_transf = sp.get(
                    "capacidad_transferencia",
                    "Eficiente" if pot_media >= 1.5 else "Lenta",
                )

                texto_prueba = (
                    f"En la evaluación del test <b>30STS{contador_30sts}</b> efectuada durante"
                    f" la sesión <i>{sesion_p}</i> (con fecha {fecha_p}), el"
                    f" paciente completó un total de <b>{reps} repeticiones</b>,"
                    f" alcanzando una potencia media relativa de"
                    f" <b>{pot_media:.2f} W/kg</b>. Esta cifra refleja una"
                    f" capacidad de transferencia catalogada como"
                    f" <b>{cap_transf}</b>."
                )

            elif "5STS" in tipo_p:
                sp = (
                    derivadas.get("derivadas", {}).get("sentado_pie", {})
                    if "derivadas" in derivadas
                    else derivadas.get("sentado_pie", {})
                )
                reps = int(sp.get("repeticiones_totales", 5))
                t_total_5sts = float(sp.get("duracion_real_s", tiempo_p))
                pot_media = float(sp.get("potencia_media_relativa", 0.0))
                pts_sppb = (
                    4
                    if t_total_5sts <= 11.19
                    else (
                        3
                        if t_total_5sts <= 13.69
                        else (
                            2
                            if t_total_5sts <= 16.69
                            else 1 if t_total_5sts <= 60.0 else 0
                        )
                    )
                )

                texto_prueba = (
                    f"Durante la prueba <b>5STS</b> de la sesión"
                    f" <i>{sesion_p}</i> ({fecha_p}), el paciente ejecutó las"
                    f" <b>{reps} repeticiones</b> en un tiempo total de"
                    f" <b>{(t_total_5sts/2):.2f} segundos</b>, desarrollando una"
                    f" potencia media de <b>{pot_media:.2f} W/kg</b>. Dicho"
                    f" desempeño otorga una puntuación de <b>{pts_sppb} sobre"
                    " 4 puntos</b> en el dominio correspondiente de la batería"
                    " SPPB."
                )

            elif "EQ1" in tipo_p:
                eq = derivadas.get("equilibrio", {})
                area_sway = float(eq.get("area_elipse_sway_m2", 0.0) or 0.0)
                pts_sppb = 1 if tiempo_p >= 10.0 else 0

                texto_prueba = (
                    "En la prueba de equilibrio estático en posición de pies"
                    f" juntos <b>EQ1</b> (sesión <i>{sesion_p}</i>, fecha"
                    f" {fecha_p}), el paciente mantuvo la postura durante"
                    f" <b>{tiempo_p:.2f} segundos</b> con un área de elipse de"
                    f" sway de <b>{area_sway:.6f} m²</b>, obteniendo"
                    f" <b>{pts_sppb} sobre 1 punto</b> dentro de la valoración"
                    " SPPB."
                )

            elif "EQ2" in tipo_p:
                eq = derivadas.get("equilibrio", {})
                sd_ml = float(eq.get("desviacion_medial_lateral_m", 0.0) or 0.0)
                eval_frag = "Moderada" if sd_ml >= 0.015 else "Preservada"
                pts_sppb = 1 if tiempo_p >= 10.0 else 0

                texto_prueba = (
                    "Respecto a la prueba de equilibrio <b>EQ2</b> en posición"
                    f" semi-tándem (sesión <i>{sesion_p}</i> del {fecha_p}), se"
                    f" sostuvo la posición por <b>{tiempo_p:.2f} segundos</b>"
                    f" registrando una desviación mediolateral de <b>{sd_ml:.4f}"
                    " m</b>. El análisis categoriza la fragilidad en este plano"
                    f" como <b>{eval_frag}</b>, acreditando <b>{pts_sppb} sobre"
                    " 1 punto</b> en la escala SPPB."
                )

            elif "EQ3" in tipo_p:
                eq = derivadas.get("equilibrio", {})
                area_sway = float(eq.get("area_elipse_sway_m2", 0.0) or 0.0)
                riesgo_c = "Bajo" if area_sway < 0.0025 else "Alto"
                pts_sppb = (
                    2 if tiempo_p >= 10.0 else (1 if tiempo_p >= 3.0 else 0)
                )

                texto_prueba = (
                    "En la valoración de equilibrio tándem completo"
                    f" <b>EQ3</b> (sesión <i>{sesion_p}</i>, fecha {fecha_p}),"
                    " se registró un tiempo de permanencia de"
                    f" <b>{tiempo_p:.2f} segundos</b> y un área de sway de"
                    f" <b>{area_sway:.6f} m²</b>. Estos parámetros determinan"
                    f" un riesgo de caída estimado como <b>{riesgo_c}</b>,"
                    f" alcanzando <b>{pts_sppb} sobre 2 puntos</b> en SPPB."
                )

            elif "4MWT" in tipo_p and (
                "VMC" in tipo_p or "COMODA" in tipo_p or "CÓMODA" in tipo_p
            ):
                m = derivadas.get("marcha", {})
                v_med = float(m.get("velocidad_media_ms", vel_p))
                t_4m = float(m.get("tiempo_4m_s", tiempo_p))
                d_tot = float(
                    m.get(
                        "desplazamiento_total",
                        despl_p if despl_p > 0 else 0.0,
                    )
                )
                cap_func = m.get(
                    "capacidad_funcional",
                    (
                        "Capacidad Normal"
                        if v_med >= 1.0
                        else "Capacidad Reducida"
                    ),
                )
                pts_sppb = (
                    4
                    if t_4m < 4.82
                    else (
                        3
                        if t_4m <= 6.20
                        else (
                            2
                            if t_4m <= 8.70
                            else 1 if t_4m <= 60.0 else 0
                        )
                    )
                )

                texto_prueba = (
                    "Durante el test de marcha de 4 metros a velocidad habitual"
                    f" <b>4MWT (VMC)</b> (sesión <i>{sesion_p}</i>, fecha"
                    f" {fecha_p}), el paciente completó una distancia efectiva"
                    f" de <b>{d_tot:.2f} metros</b> en <b>{t_4m:.2f}"
                    " segundos</b>, lo que corresponde a una velocidad media"
                    f" de <b>{v_med:.3f} m/s</b>. Dicha marcha representa una"
                    f" <b>{cap_func}</b> y suma <b>{pts_sppb} sobre 4"
                    " puntos</b> en SPPB."
                )

            elif "4MWT" in tipo_p and (
                "VMR" in tipo_p or "RAPIDA" in tipo_p or "RÁPIDA" in tipo_p
            ):
                m = derivadas.get("marcha", {})
                v_med = float(m.get("velocidad_media_ms", vel_p))
                t_4m = float(m.get("tiempo_4m_s", tiempo_p))
                d_tot = float(
                    m.get(
                        "distancia_efectiva_m",
                        despl_p if despl_p > 0 else 4.0,
                    )
                )

                v_vmc_sesion = vmc_velocidades.get(sesion_p, 0.0)
                if v_vmc_sesion > 0:
                    reserva_v = v_med - v_vmc_sesion
                    reserva_str = (
                        f"de <b>{reserva_v:+.3f} m/s</b> con respecto a la"
                        " velocidad cómoda habitual"
                    )
                else:
                    reserva_str = (
                        "no calculable al no disponer del registro VMC en la"
                        " misma sesión"
                    )

                estado_func_vrm = (
                    "Excelente Reserva de Marcha"
                    if (v_med - v_vmc_sesion) >= 0.20
                    else "Reserva de Velocidad Limitada"
                )

                texto_prueba = (
                    "En la evaluación de marcha a velocidad rápida <b>4MWT"
                    f" (VMR)</b> (sesión <i>{sesion_p}</i>, fecha {fecha_p}),"
                    f" la cuál se realizó en"
                    f" <b>{t_4m:.2f} segundos</b>, se situó la velocidad media"
                    f" en <b>{v_med:.3f} m/s</b>. Además, se objetivó una reserva de"
                    f" velocidad marcha {reserva_str}, asociándose a una"
                    f" clasificación de <b>{estado_func_vrm}</b>."
                )

            elif "6MWT" in tipo_p:
                mr = derivadas.get("marcha_resistencia", {})
                fases = mr.get("fases_3min", {})
                est_fis = mr.get("estimacion_fisiologica_estudio", {})

                v_med = float(mr.get("velocidad_media_ms", vel_p))
                d_tot_6m = float(mr.get("distancia_total_recorrida_m", despl_p))
                ind_fragilidad = float(
                    fases.get("degradacion_cinematica_pct", 0.0)
                )

                borg_disnea = est_fis.get("borg_disnea_final", 3)
                caida_spo2 = est_fis.get("caida_estimada_spo2_pct", 2.0)

                texto_prueba = (
                    "En el test de marcha de 6 minutos <b>6MWT</b> (sesión"
                    f" <i>{sesion_p}</i>, realizada el {fecha_p}), el paciente"
                    f" acumuló una distancia total de <b>{d_tot_6m:.2f}"
                    f" metros</b> a una velocidad promedio de <b>{v_med:.3f}"
                    " m/s</b>. Se estimó un índice de fatiga del"
                    f" <b>{ind_fragilidad:.1f}%</b>, reportando un nivel de"
                    f" disnea final de <b>{borg_disnea}/10</b> en la Escala de"
                    " Borg y una desaturación estimada de SpO2 del"
                    f" <b>-{caida_spo2:.1f}%</b>."
                )

            elif "MDRT" in tipo_p:
                md = derivadas.get("mdrt", {})
                d_a = md.get("alcance_anterior_m", 0.0)
                d_p = md.get("alcance_posterior_m", 0.0)
                d_d = md.get("alcance_derecha_m", 0.0)
                d_i = md.get("alcance_izquierda_m", 0.0)
                area_pol = md.get("area_poligono_balance_m2", 0.0)
                asi_m = md.get("asimetria_mediolateral_pct", 0.0)
                riesgo_c = md.get("riesgo_caida_postural", "Desconocido")

                texto_prueba = (
                    "En la evaluación del límite de estabilidad multidireccional"
                    f" <b>MDRT</b> (sesión <i>{sesion_p}</i>, fecha {fecha_p}),"
                    " el paciente registró un área de polígono de balance de"
                    f" <b>{area_pol:.4f} m²</b> (Alcance Ant: <b>{d_a:.2f} m</b>,"
                    f" Post: <b>{d_p:.2f} m</b>, Der: <b>{d_d:.2f} m</b>, Izq:"
                    f" <b>{d_i:.2f} m</b>). Se observó una asimetría mediolateral"
                    f" del <b>{asi_m:.1f}%</b>, determinando un riesgo"
                    f" postural de caída catalogado como <b>{riesgo_c}</b>."
                )

            else:
                texto_prueba = (
                    f"En la valoración cinemática de <b>{tipo_p}</b> (sesión"
                    f" <i>{sesion_p}</i> del {fecha_p}), el paciente registró"
                    " un tiempo de ejecución de <b> {tiempo_p:.2f} segundos</b>,"
                    f" desplazándose <b>{despl_p:.2f} metros</b> a una"
                    f" velocidad media de <b>{vel_p:.3f} m/s</b>."
                )

            story.append(Paragraph(texto_prueba, style_cuerpo))
    else:
        story.append(
            Paragraph(
                "No se registran evaluaciones biomecánicas ejecutadas hasta la"
                " fecha.",
                style_cuerpo,
            )
        )

    story.append(
        HRFlowable(
            width="100%",
            thickness=0.5,
            color=colors.HexColor("#E2E8F0"),
            spaceAfter=10,
        )
    )

    story.append(
        Paragraph("3. Síntesis Clínica y Evaluación Transversal", style_seccion)
    )

    cuestionarios_completados = []

    id_paciente_eval = None

    if "st" in globals() and hasattr(st, "session_state"):
        id_paciente_eval = st.session_state.get("paciente_seleccionado")

    if not id_paciente_eval and "df_resumen" in locals() and df_resumen is not None and not df_resumen.empty:
        for columna_id in ["FK_ID_paciente", "PK_ID_paciente", "paciente_id"]:
            if columna_id in df_resumen.columns:
                id_paciente_eval = df_resumen[columna_id].iloc[0]
                break

    if id_paciente_eval is not None and str(id_paciente_eval).strip() != "":
        val_str = str(id_paciente_eval).replace(".0", "").replace("PAC_", "").strip()

        try:
            with get_db_connection() as conn:
                query = """
                    SELECT Tipo_Cuestionario, Fecha_Hora, Puntuacion_Total, Resultado_Clase 
                    FROM EVALUACIONES_CLINICAS 
                    WHERE REPLACE(FK_ID_paciente, 'PAC_', '') = ? 
                       OR FK_ID_paciente = ? 
                       OR FK_ID_paciente = ?
                    ORDER BY Tipo_Cuestionario ASC, Fecha_Hora ASC, PK_ID_evaluacion ASC
                """
                val_pac = f"PAC_{val_str}"
                
                df_evals = pd.read_sql_query(
                    query, conn, params=(val_str, val_str, val_pac)
                )
                
                if not df_evals.empty:
                    cuestionarios_completados = df_evals.to_dict(orient="records")
        except Exception as err:
            print(f"[Aviso PDF] Error al consultar EVALUACIONES_CLINICAS: {err}")

    total_p = len(df_resumen) if ("df_resumen" in locals() and df_resumen is not None and not df_resumen.empty) else 0
    parrafo_resumen = (
        f"A la fecha de emisión de este informe, el paciente registra un total de "
        f"<b>{total_p} prueba(s) biomecánica(s)</b> en la plataforma."
    )
    story.append(Paragraph(parrafo_resumen, style_cuerpo))
    story.append(Spacer(1, 8))

    if cuestionarios_completados:
        from collections import defaultdict
        
        evals_agrupadas = defaultdict(list)
        for eval_item in cuestionarios_completados:
            c_tipo = eval_item["Tipo_Cuestionario"] if isinstance(eval_item, dict) else eval_item[0]
            evals_agrupadas[c_tipo].append(eval_item)

        story.append(Paragraph("<b>Historial de Cuestionarios Clínicos:</b>", style_cuerpo))
        story.append(Spacer(1, 4))

        for tipo_cuestionario, lista_evals in evals_agrupadas.items():
            story.append(Paragraph(f"<b>• {tipo_cuestionario}</b>", style_cuerpo))
            
            lineas_sub_items = []
            for eval_item in lista_evals:
                c_fecha = eval_item["Fecha_Hora"] if isinstance(eval_item, dict) else eval_item[1]
                c_pts = eval_item["Puntuacion_Total"] if isinstance(eval_item, dict) else eval_item[2]
                c_clase = eval_item["Resultado_Clase"] if isinstance(eval_item, dict) else eval_item[3]

                detalles = []
                if c_pts is not None and str(c_pts).strip().lower() not in ["nan", "none", "null", ""]:
                    detalles.append(f"Puntuación: <b>{c_pts}</b>")
                if c_clase is not None and str(c_clase).strip().lower() not in ["nan", "none", "null", ""]:
                    detalles.append(f"Resultado/Clase: <i>{c_clase}</i>")

                txt_detalles = f" | {' - '.join(detalles)}" if detalles else ""
                
                lineas_sub_items.append(
                    f"&nbsp;&nbsp;&nbsp;&nbsp;– Fecha: <b>{c_fecha}</b>{txt_detalles}"
                )

            texto_grupo = "<br/>".join(lineas_sub_items)
            story.append(Paragraph(texto_grupo, style_cuerpo))
            story.append(Spacer(1, 4))

    else:
        story.append(
            Paragraph(
                "<i>No se constatan registros de cuestionarios clínicos "
                "(KCCQ-12, MLHFQ, NYHA) en la base de datos hasta la fecha.</i>",
                style_cuerpo,
            )
        )

    story.append(Spacer(1, 6))
    story.append(
        HRFlowable(
            width="100%",
            thickness=0.5,
            color=colors.HexColor("#E2E8F0"),
            spaceBefore=10,
            spaceAfter=15,
        )
    )
    story.append(
        Paragraph(
            "4. Historial Completo de Anotaciones y Observaciones Clínicas",
            style_seccion,
        )
    )
    if notas_paciente:
        parrafos_notas = []
        for n in notas_paciente:
            fecha_n = n.get("fecha", "Fecha no registrada")
            autor_n = n.get("autor", "Profesional Sanitario")
            texto_n = str(n.get("texto", "Sin detalle registrado")).strip()

            parrafo_nota = (
                f"Con fecha <b>{fecha_n}</b>, el evaluador <b>{autor_n}</b>"
                f" incorporó la siguiente observación clínica: <i>«{texto_n}»</i>"
            )
            parrafos_notas.append(parrafo_nota)

        texto_historial = "<br/><br/>".join(parrafos_notas)
        story.append(Paragraph(texto_historial, style_cuerpo))
    else:
        story.append(
            Paragraph(
                "No constan observaciones o anotaciones clínicas guardadas en"
                " el historial del paciente.",
                style_cuerpo,
            )
        )

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()