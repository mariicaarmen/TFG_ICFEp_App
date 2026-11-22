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
    PageBreak,
    Paragraph,
    Image,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
import matplotlib
matplotlib.use("Agg") 
import matplotlib.pyplot as plt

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
            if t_total_sum > 30.0:
                t_total = round(t_total_sum, 2)
                d_total = round(float(dist_max_col.max()), 2)
                if t_total > 0 and d_total > 0:
                    v_media = d_total / t_total
                    v_referencia = v_media
            else:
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

        es_6mwt_sintetico = ('6MWT' in tipo_test) and (t_total_sum <= 30.0)
        if es_6mwt_sintetico or ('MDRT' in tipo_test):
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
            tiempo_6mwt = round(float(t_total), 2) if t_total and t_total > 0 else 360.0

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
                "tiempo_total_s": tiempo_6mwt,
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
                if t_ejecucion > 60.0 or t_ejecucion <= 0:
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


def obtener_sppb_global_sesion(df_resumen_paciente: pd.DataFrame, sesion: str = None) -> dict:
    """
    Calcula automáticamente la puntuación total SPPB (0-12) sumando:
    - Equilibrio (EQ1, EQ2, EQ3): 0 a 4 pts
    - Marcha (4MWT - VMC): 0 a 4 pts
    - Fuerza (5STS): 0 a 4 pts
    """
    if sesion and 'Estado_Sesion' in df_resumen_paciente.columns:
        df_ses = df_resumen_paciente[
            df_resumen_paciente['Estado_Sesion'].astype(str).str.strip().str.lower() == sesion.strip().lower()
        ]
    else:
        df_ses = df_resumen_paciente

    pts_eq1, pts_eq2, pts_eq3 = 0, 0, 0
    pts_marcha = 0
    pts_5sts = 0
    pruebas_encontradas = set()

    for _, row in df_ses.iterrows():
        tipo = str(row.get('Tipo_prueba', '')).upper()
        t_total = float(row.get('Tiempo_total', 0.0) or 0.0)
        derivadas = row.get('Derivadas_Dict', {})

        if "EQ1" in tipo:
            pts_eq1 = 1 if t_total >= 10.0 else 0
            pruebas_encontradas.add("EQ1")
        elif "EQ2" in tipo:
            pts_eq2 = 1 if t_total >= 10.0 else 0
            pruebas_encontradas.add("EQ2")
        elif "EQ3" in tipo:
            pts_eq3 = 2 if t_total >= 10.0 else (1 if t_total >= 3.0 else 0)
            pruebas_encontradas.add("EQ3")

        elif "4MWT" in tipo and "VMR" not in tipo and "RAPIDA" not in tipo:
            t_4m = float(derivadas.get("marcha", {}).get("tiempo_4m_s", t_total) or t_total)
            if t_4m <= 0 or t_4m > 60.0:
                pts_marcha = 0
            elif t_4m < 4.82:
                pts_marcha = 4
            elif t_4m <= 6.20:
                pts_marcha = 3
            elif t_4m <= 8.70:
                pts_marcha = 2
            else:
                pts_marcha = 1
            pruebas_encontradas.add("4MWT")

        elif "5STS" in tipo:
            sp = derivadas.get("sentado_pie", {})
            total_reps = int(sp.get("repeticiones_totales", 0))
            duracion_real = float(sp.get("duracion_real_s", 0.0))
            duracion_val = sp.get('duracion_real_s')
            duracion_real_5sts = float(duracion_val) / 2.0 if duracion_val is not None else 0.0

            if duracion_real_5sts > 60.0 or duracion_real <= 0:
                pts_5sts = 0
            elif duracion_real_5sts <= 11.19:
                pts_5sts = 4
            elif duracion_real_5sts <= 13.69:
                pts_5sts = 3
            elif duracion_real_5sts <= 16.69:
                pts_5sts = 2
            else:  # 16.70 a 60.0s
                pts_5sts = 1
                
            pruebas_encontradas.add("5STS")

    pts_eq_total = pts_eq1 + pts_eq2 + pts_eq3
    total = pts_eq_total + pts_marcha + pts_5sts

    return {
        "puntuacion_total": total,
        "desglose": {
            "equilibrio": pts_eq_total,
            "marcha_4mwt": pts_marcha,
            "fuerza_5sts": pts_5sts
        },
        "pruebas_registradas": sorted(list(pruebas_encontradas)),
        "bateria_completa": {"EQ1", "EQ2", "EQ3", "4MWT", "5STS"}.issubset(pruebas_encontradas)
    }


def obtener_parametros_normalizacion_sppb() -> tuple:
    """
    Calcula la media y desviación estándar de los pacientes en BD para 
    estandarizar a media 0 y DE 1. Si hay < 5 pacientes, usa norma clínica (7.5, 2.25).
    """
    try:
        df_pac = obtener_lista_pacientes()
        puntuaciones = []
        for pid in df_pac['PK_ID_paciente'].unique():
            df_res = obtener_resumen_paciente(pid)
            if not df_res.empty:
                sppb = obtener_sppb_global_sesion(df_res)
                if sppb["pruebas_registradas"]:
                    puntuaciones.append(sppb["puntuacion_total"])
        
        if len(puntuaciones) >= 5 and np.std(puntuaciones, ddof=1) > 0:
            return float(np.mean(puntuaciones)), float(np.std(puntuaciones, ddof=1))
    except Exception:
        pass
    
    return 7.5, 2.25


def clasificar_sppb_semiautomatico(
    puntuacion_total: int,
    mu_referencia: float = 7.5,
    sigma_referencia: float = 2.25,
    override_categoria: str | None = None
) -> dict:
    puntuacion_total = max(0, min(12, int(puntuacion_total)))
    sigma_segura = max(float(sigma_referencia), 1.8)
    z_real = (float(puntuacion_total) - float(mu_referencia)) / sigma_segura
    z_acotado = float(np.clip(z_real, -2.15, 2.15))

    if z_real < -1.5:
        categoria_auto = "Nivel 1: Fragilidad Severa"
    elif z_real < -0.5:
        categoria_auto = "Nivel 2: Fragilidad Moderada"
    elif z_real <= 0.5:
        categoria_auto = "Nivel 3: Rendimiento Normativo / Promedio"
    elif z_real <= 1.5:
        categoria_auto = "Nivel 4: Capacidad Funcional Buena"
    else:
        categoria_auto = "Nivel 5: Rendimiento Óptimo / Robusto"

    if override_categoria and override_categoria != "Automático (Según Z-Score)":
        categoria_limpia = override_categoria.replace(" [Validado por Clínico]", "").strip()
        categoria = f"{categoria_limpia} [Validado por Clínico]"
        es_manual = True
    else:
        categoria_limpia = categoria_auto
        categoria = categoria_auto
        es_manual = False

    if "Nivel 1" in categoria_limpia or "Severa" in categoria_limpia:
        nivel_de = "Muy por debajo de la media (< -1.5 DE)"
        color_hex = "#dc2626"  
    elif "Nivel 2" in categoria_limpia or "Moderada" in categoria_limpia:
        nivel_de = "Por debajo de la media (-1.5 a -0.5 DE)"
        color_hex = "#ea580c"  
    elif "Nivel 3" in categoria_limpia or "Normativo" in categoria_limpia or "Promedio" in categoria_limpia:
        nivel_de = "Entorno normativo (-0.5 a +0.5 DE)"
        color_hex = "#d97706" 
    elif "Nivel 4" in categoria_limpia or "Buena" in categoria_limpia:
        nivel_de = "Por encima de la media (+0.5 a +1.5 DE)"
        color_hex = "#16a34a"  
    else:
        nivel_de = "Muy por encima de la media (> +1.5 DE)"
        color_hex = "#15803d"  

    return {
        "puntuacion_total": puntuacion_total,
        "z_score": round(z_real, 2),
        "z_acotado": round(z_acotado, 2),
        "mu_usada": round(float(mu_referencia), 2),
        "sigma_usada": round(sigma_segura, 2),
        "nivel_de": nivel_de,
        "categoria_clinica": categoria,
        "categoria_manual": categoria_limpia if es_manual else None,
        "categoria_z_score": categoria_auto,
        "color_hex": color_hex,
        "validacion_manual": es_manual
    }

def _obtener_color_semaforo(nivel: str) -> tuple:
    """
    Devuelve (fondo_hex, borde_hex, texto_hex, etiqueta_pildora) para celda llamativa,
    soportando tanto los 5 niveles SPPB como los 3 estados semáforo de biomarcadores.
    """
    n = str(nivel).upper()
    if n in ["ROJO", "NIVEL_1", "NIVEL 1"]:
        return "#FEE2E2", "#DC2626", "#991B1B", "Fragilidad Severa" if "NIVEL" in n else "Limitación"
    elif n in ["NARANJA", "NIVEL_2", "NIVEL 2"]:
        return "#FFEDD5", "#EA580C", "#9A3412", "Fragilidad Moderada"
    elif n in ["AMARILLO", "NIVEL_3", "NIVEL 3"]:
        return "#FEF3C7", "#D97706", "#92400E", "Normativo / Medio" if "NIVEL" in n else "Precaución"
    elif n in ["VERDE_CLARO", "NIVEL_4", "NIVEL 4"]:
        return "#DCFCE7", "#16A34A", "#166534", "Capacidad Buena"
    else:  
        return "#D1FAE5", "#15803D", "#065F46", "Óptimo / Robusto" if "NIVEL" in n else "Óptimo"


def _generar_imagen_grafica_sppb_z(resultados_sesiones: list) -> io.BytesIO:
    """
    Genera una imagen PNG en memoria de la curva normal estandarizada (μ=0, σ=1,
    rango -2 a +2 DE) con los 5 niveles (4 cortes: -1.5, -0.5, +0.5, +1.5 DE)
    y la posición del paciente.
    """
    x = np.linspace(-2.5, 2.5, 300)
    y = (1 / np.sqrt(2 * np.pi)) * np.exp(-0.5 * x**2)

    fig, ax = plt.subplots(figsize=(6.8, 2.4), dpi=300)

    ax.axvspan(-2.5, -1.5, color="#FEE2E2", alpha=0.90, label="N1: Frag. Severa (< -1.5 DE)")
    ax.axvspan(-1.5, -0.5, color="#FFEDD5", alpha=0.90, label="N2: Frag. Moderada (-1.5 a -0.5 DE)")
    ax.axvspan(-0.5,  0.5, color="#FEF3C7", alpha=0.90, label="N3: Normativo (-0.5 a +0.5 DE)")
    ax.axvspan( 0.5,  1.5, color="#DCFCE7", alpha=0.90, label="N4: Funcional Buena (+0.5 a +1.5 DE)")
    ax.axvspan( 1.5,  2.5, color="#BBF7D0", alpha=0.90, label="N5: Óptimo (> +1.5 DE)")

    ax.plot(x, y, color="#1E293B", linewidth=1.7)
    cortes = [-1.5, -0.5, 0.5, 1.5]
    colores_corte = ["#DC2626", "#EA580C", "#16A34A", "#15803D"]
    for c, col_c in zip(cortes, colores_corte):
        ax.axvline(c, color=col_c, linestyle="--", linewidth=1.0, alpha=0.75)
        ax.text(c, 0.46, f"{c:+.1f}", ha="center", va="bottom", fontsize=6.8, color="#475569", fontweight="bold")

    ax.axvline(0.0, color="#64748B", linestyle=":", linewidth=0.9, alpha=0.65)

    marcadores = ["o", "s", "^", "D"]
    colores_pt = ["#0F172A", "#2563EB", "#7C3AED", "#0D9488"]

    for idx, res in enumerate(resultados_sesiones):
        z_acotado = res["z_acotado"]
        y_pt = (1 / np.sqrt(2 * np.pi)) * np.exp(-0.5 * z_acotado**2)
        mk = marcadores[idx % len(marcadores)]
        c_pt = colores_pt[idx % len(colores_pt)]

        ax.scatter([z_acotado], [y_pt], color=c_pt, s=75, zorder=5, marker=mk, edgecolors="white", linewidth=1.2)
        offset_y = 12 if idx % 2 == 0 else -18
        ax.annotate(
            f"{res['sesion']}: {res['puntuacion_total']}/12 pts\n(Z = {res['z_score']:+.2f} DE)",
            xy=(z_acotado, y_pt),
            xytext=(0, offset_y),
            textcoords="offset points",
            ha="center",
            fontsize=7.5,
            fontweight="bold",
            color="#0F172A",
            bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor=c_pt, alpha=0.94),
        )

    ax.set_xlim(-2.3, 2.3)
    ax.set_ylim(0, 0.54)
    ax.set_xticks([-2, -1.5, -1, -0.5, 0, 0.5, 1, 1.5, 2])
    ax.set_xlabel("Desviación Estándar", fontsize=8.5, fontweight="bold", color="#1E293B")
    ax.set_title("Ubicación Global SPPB en Desviaciones Estándar", fontsize=9.5, fontweight="bold", color="#0F172A", pad=10)
    ax.get_yaxis().set_visible(False)
    for spine in ["top", "right", "left"]:
        ax.spines[spine].set_visible(False)
    ax.tick_params(axis="x", labelsize=8)

    plt.tight_layout()
    img_buf = io.BytesIO()
    plt.savefig(img_buf, format="png", dpi=300)
    plt.close(fig)
    img_buf.seek(0)
    return img_buf


def generar_pdf_paciente_narrativo(
    info_paciente: dict,
    df_resumen: pd.DataFrame,
    notas_paciente: list,
) -> bytes:
    """
    Genera el informe clínico ejecutivo tipo SEMÁFORO (Rojo, Amarillo, Verde)
    comparando Control vs Experimental en la misma fila, numerando 30STS1, 30STS2...
    y excluyendo el área sway en EQ2.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=32,
        bottomMargin=32,
    )

    story = []
    styles = getSampleStyleSheet()

    style_titulo = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontSize=16,
        leading=20,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=2,
    )
    style_subtitulo = ParagraphStyle(
        "DocSubTitle",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#475569"),
        spaceAfter=8,
    )
    style_seccion = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=11,
        leading=14,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=12,
        spaceAfter=6,
        fontName="Helvetica-Bold",
    )
    style_cuerpo = ParagraphStyle(
        "BodyCompact",
        parent=styles["Normal"],
        fontSize=8.3,
        leading=11,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=3,
    )
    style_celda_centrada = ParagraphStyle(
        "CellCenter",
        parent=style_cuerpo,
        alignment=1,  
    )
    style_nota_soporte = ParagraphStyle(
        "SupportDisclaimer",
        parent=styles["Normal"],
        fontSize=7.8,
        leading=10,
        textColor=colors.HexColor("#475569"),
        fontName="Helvetica-Oblique",
    )

    p_id = info_paciente.get("PK_ID_paciente", "N/A")
    p_nombre = info_paciente.get("Nombre", "No registrado")
    p_edad = info_paciente.get("Edad", "N/A")
    p_sexo = info_paciente.get("Sexo", "N/A")
    p_diag = info_paciente.get("Diagnostico", "Sin diagnóstico")

    banner = Table(
        [
            [
                Paragraph(
                    "<font color='white' size='14'><b>FICHA DE EVALUACIÓN FUNCIONAL DEL PACIENTE</b></font><br/>"
                    f"<font color='#CBD5E1' size='8.5'>Estudio FUNNEL+ · Soporte a la Decisión Clínica · Emisión: {datetime.now().strftime('%d/%m/%Y %H:%M')}</font>",
                    style_cuerpo,
                )
            ]
        ],
        colWidths=[540],
    )
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#0F172A")),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    story.append(banner)
    story.append(Spacer(1, 6))

    tabla_paciente = Table(
        [
            [
                Paragraph(f"<b>PACIENTE:</b> {p_nombre} ({p_id})", style_cuerpo),
                Paragraph(f"<b>EDAD / SEXO:</b> {p_edad} años · {p_sexo}", style_cuerpo),
                Paragraph(f"<b>DIAGNÓSTICO:</b> {p_diag}", style_cuerpo),
            ]
        ],
        colWidths=[215, 140, 185],
    )
    tabla_paciente.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
                ("BOX", (0, 0), (-1, -1), 1.0, colors.HexColor("#94A3B8")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(tabla_paciente)

    story.append(Paragraph("1. Evaluación Global SPPB y Tipificación Estadística (Z-Score)", style_seccion))

    resultados_sppb_sesiones = []
    etiqueta_referencia_pdf = "Normativa Clínica (μ = 7.50, σ = 2.25)"

    if not df_resumen.empty:
        sesiones_unicas = (
            df_resumen["Estado_Sesion"].dropna().unique().tolist()
            if "Estado_Sesion" in df_resumen.columns else [None]
        )

        norma_ui = "Normativa"
        session_state_ui = {}
        try:
            import streamlit as st_ui
            session_state_ui = st_ui.session_state
            norma_ui = session_state_ui.get(f"persist_sppb_norma_{p_id}", "Normativa")
        except Exception:
            pass

        if "Cohorte" in str(norma_ui):
            mu_ref, sigma_ref = obtener_parametros_normalizacion_sppb()
            etiqueta_referencia_pdf = f"Cohorte Propia Base de Datos (μ = {mu_ref:.2f}, σ = {sigma_ref:.2f})"
        else:
            mu_ref, sigma_ref = 7.5, 2.25
            etiqueta_referencia_pdf = "Normativa Clínica Estándar (μ = 7.50, σ = 2.25)"

        for ses in sesiones_unicas:
            sppb_datos = obtener_sppb_global_sesion(df_resumen, ses)
            if not sppb_datos["pruebas_registradas"]:
                continue

            ses_key = str(ses).strip() if ses else "General"
            decision_ses = session_state_ui.get(f"persist_sppb_dec_{p_id}_{ses_key}")

            override_txt = (
                decision_ses
                if decision_ses and decision_ses != "Automático (Según Z-Score)"
                else None
            )

            clasif = clasificar_sppb_semiautomatico(
                puntuacion_total=sppb_datos["puntuacion_total"],
                mu_referencia=mu_ref,
                sigma_referencia=sigma_ref,
                override_categoria=override_txt,
            )
            resultados_sppb_sesiones.append(
                {
                    "sesion": ses_key,
                    **sppb_datos,
                    **clasif,
                }
            )

    if resultados_sppb_sesiones:
        story.append(
            Paragraph(
                f"<b>Marco de Referencia Estadística Aplicado:</b> {etiqueta_referencia_pdf}",
                style_cuerpo,
            )
        )
        story.append(Spacer(1, 3))

        filas_sppb = [
            [
                Paragraph("<font color='white'><b>SESIÓN</b></font>", style_cuerpo),
                Paragraph("<font color='white'><b>SPPB TOTAL</b></font>", style_celda_centrada),
                Paragraph("<font color='white'><b>DESGLOSE (EQ / 4M / 5STS)</b></font>", style_celda_centrada),
                Paragraph("<font color='white'><b>Z-SCORE</b></font>", style_celda_centrada),
                Paragraph("<font color='white'><b>RIESGO GLOBAL</b></font>", style_celda_centrada),
            ]
        ]
        estilos_sppb = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
            ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ]

        origen_corto = "Cohorte BD" if "Cohorte" in etiqueta_referencia_pdf else "Norm. Clínica"

        for r_idx, item in enumerate(resultados_sppb_sesiones, start=1):
            z_v = item["z_score"]
            cat_mostrada = item["categoria_clinica"]

            if "Nivel 1" in cat_mostrada or "Severa" in cat_mostrada:
                sem_clave = "NIVEL_1"
            elif "Nivel 2" in cat_mostrada or "Moderada" in cat_mostrada:
                sem_clave = "NIVEL_2"
            elif "Nivel 3" in cat_mostrada or "Normativo" in cat_mostrada or "Promedio" in cat_mostrada:
                sem_clave = "NIVEL_3"
            elif "Nivel 4" in cat_mostrada or "Buena" in cat_mostrada:
                sem_clave = "NIVEL_4"
            else:
                sem_clave = "NIVEL_5"

            bg_h, brd_h, txt_h, lbl_s = _obtener_color_semaforo(sem_clave)
            desg = item["desglose"]

            if item.get("validacion_manual"):
                celda_riesgo_html = (
                    f"<font color='{txt_h}'><b>{item['categoria_manual']}</b></font><br/>"
                    f"<font size='6.8' color='#475569'><i>(Modificado por médico/clínico · Z-Score: {item['categoria_z_score']})</i></font>"
                )
            else:
                celda_riesgo_html = f"<font color='{txt_h}'><b>{lbl_s}</b></font>"

            filas_sppb.append(
                [
                    Paragraph(f"<b>{item['sesion']}</b>", style_cuerpo),
                    Paragraph(f"<b>{item['puntuacion_total']} / 12 pts</b>", style_celda_centrada),
                    Paragraph(f"Eq: {desg['equilibrio']}/4 · 4M: {desg['marcha_4mwt']}/4 · 5STS: {desg['fuerza_5sts']}/4", style_celda_centrada),
                    Paragraph(f"<b>{z_v:+.2f} DE</b><br/><font size='6.5' color='#475569'>({origen_corto})</font>", style_celda_centrada),
                    Paragraph(celda_riesgo_html, style_celda_centrada),
                ]
            )
            estilos_sppb.append(("BACKGROUND", (4, r_idx), (4, r_idx), colors.HexColor(bg_h)))
            estilos_sppb.append(("LINEBEFORE", (4, r_idx), (4, r_idx), 3.0, colors.HexColor(brd_h)))

        t_sppb = Table(filas_sppb, colWidths=[72, 72, 143, 68, 185])
        t_sppb.setStyle(TableStyle(estilos_sppb))
        story.append(t_sppb)

        for item in resultados_sppb_sesiones:
            if item.get("validacion_manual"):
                story.append(Spacer(1, 4))
                story.append(
                    Paragraph(
                        f"<b>Validación Clínica ({item['sesion']}):</b> La estratificación funcional ha sido modificada a "
                        f"<b>{item['categoria_manual']}</b> por el médico/clínico (según el cálculo estadístico Z-Score "
                        f"[{item['z_score']:+.2f} DE · {origen_corto}], le correspondería <b>{item['categoria_z_score']}</b>).",
                        style_cuerpo,
                    )
                )

        story.append(Spacer(1, 6))

        img_buf = _generar_imagen_grafica_sppb_z(resultados_sppb_sesiones)
        grafica_pdf = Image(img_buf, width=520, height=168)
        story.append(grafica_pdf)
    else:
        story.append(Paragraph("No hay suficientes pruebas SPPB registradas para calcular la puntuación global.", style_cuerpo))

   
    story.append(Paragraph("2. Comparativa por Prueba (Control vs. Experimental)", style_seccion))

    vmc_velocidades = {}
    if not df_resumen.empty:
        for _, r in df_resumen.iterrows():
            tipo = str(r.get("Tipo_prueba", "")).upper()
            ses = str(r.get("Estado_Sesion", "Control")).strip()
            if "4MWT" in tipo and ("VMC" in tipo or "COMODA" in tipo or "CÓMODA" in tipo):
                vmc_velocidades[ses] = float(r.get("Velocidad_media", 0.0) or 0.0)

    pruebas_comparativas = {}
    orden_pruebas_lista = []
    contadores_30sts_por_sesion = {}

    if not df_resumen.empty:
        for _, r in df_resumen.iterrows():
            tipo_p = str(r.get("Tipo_prueba", "Prueba")).upper().strip()
            sesion_raw = str(r.get("Estado_Sesion", "Control")).strip()
            # Normalizar etiqueta de sesión a Control / Experimental
            sesion_key = "Experimental" if "EXP" in sesion_raw.upper() or "T1" in sesion_raw.upper() else "Control"

            vel_p = float(r.get("Velocidad_media", 0.0) or 0.0)
            tiempo_p = float(r.get("Tiempo_total", 0.0) or 0.0)
            despl_p = float(r.get("Desplazamiento", 0.0) or 0.0)

            derivadas = r.get("Derivadas_Dict", {})
            if not derivadas and isinstance(r.get("Derivadas"), dict):
                derivadas = r.get("Derivadas")
            elif not derivadas and isinstance(r.get("Derivadas"), str) and r.get("Derivadas").strip():
                try:
                    derivadas = json.loads(r.get("Derivadas"))
                except Exception:
                    derivadas = {}

            clave_grupo = tipo_p
            nombre_mostrar = tipo_p
            dato_clave = "-"
            color_sem = "VERDE"

            if "30STS" in tipo_p or ("STS" in tipo_p and "5STS" not in tipo_p):
                # Si en BD ya viene con número (ej. 30STS1, 30STS2), respetarlo; si no, numerar correlativamente
                import re
                match_num = re.search(r"30STS\s*(\d+)", tipo_p)
                if match_num:
                    num_30 = int(match_num.group(1))
                else:
                    contadores_30sts_por_sesion[sesion_key] = contadores_30sts_por_sesion.get(sesion_key, 0) + 1
                    num_30 = contadores_30sts_por_sesion[sesion_key]

                clave_grupo = f"30STS_{num_30}"
                nombre_mostrar = f"Potencia 30STS{num_30}"

                sp = derivadas.get("derivadas", {}).get("sentado_pie", {}) if "derivadas" in derivadas else derivadas.get("sentado_pie", {})
                reps = int(sp.get("repeticiones_totales", 0) or 0)
                pot = float(sp.get("potencia_media_relativa", 0.0) or 0.0)
                dato_clave = f"{pot:.2f} W/kg · {reps} reps"
                color_sem = "VERDE" if pot >= 2.20 else ("AMARILLO" if pot >= 1.50 else "ROJO")

            elif "5STS" in tipo_p:
                clave_grupo = "5STS"
                nombre_mostrar = "Fuerza 5STS"
                sp = derivadas.get("derivadas", {}).get("sentado_pie", {}) if "derivadas" in derivadas else derivadas.get("sentado_pie", {})
                reps = int(sp.get("repeticiones_totales", 5) or 5)
                dur_real = float(sp.get("duracion_real_s", tiempo_p) or tiempo_p)
                t_5 = dur_real / 2.0

                dato_clave = f"{t_5:.2f} s ({reps} reps)"
                color_sem = "VERDE" if t_5 <= 11.19 else ("AMARILLO" if t_5 <= 16.69 else "ROJO")

            elif "4MWT" in tipo_p and ("VMC" in tipo_p or "COMODA" in tipo_p or "CÓMODA" in tipo_p):
                clave_grupo = "4MWT_VMC"
                nombre_mostrar = "Marcha 4MWT (Cómoda)"
                m = derivadas.get("marcha", {})
                v_med = float(m.get("velocidad_media_ms", vel_p))
                dato_clave = f"{v_med:.2f} m/s"
                color_sem = "VERDE" if v_med >= 1.0 else ("AMARILLO" if v_med >= 0.8 else "ROJO")

            elif "4MWT" in tipo_p and ("VMR" in tipo_p or "RAPIDA" in tipo_p or "RÁPIDA" in tipo_p):
                clave_grupo = "4MWT_VMR"
                nombre_mostrar = "Marcha 4MWT (Rápida)"
                m = derivadas.get("marcha", {})
                v_med = float(m.get("velocidad_media_ms", vel_p))
                v_base = vmc_velocidades.get(sesion_raw, 0.0)
                res_v = (v_med - v_base) if v_base > 0 else 0.0
                dato_clave = f"{v_med:.2f} m/s (Δ {res_v:+.2f})" if v_base > 0 else f"{v_med:.2f} m/s"
                color_sem = "VERDE" if res_v >= 0.20 else ("AMARILLO" if res_v >= 0.10 else "ROJO")

            elif "6MWT" in tipo_p:
                clave_grupo = "6MWT"
                nombre_mostrar = "Resistencia 6MWT"
                mr = derivadas.get("marcha_resistencia", {})
                dist = float(mr.get("distancia_total_recorrida_m", despl_p))
                fatiga = float(mr.get("fases_3min", {}).get("degradacion_cinematica_pct", 0.0))
                dato_clave = f"{dist:.0f} m · Fatiga {fatiga:.1f}%"
                color_sem = "ROJO" if (dist < 300 or fatiga > 15.0) else ("AMARILLO" if (dist < 400 or fatiga > 8.0) else "VERDE")

            elif "EQ1" in tipo_p:
                clave_grupo = "EQ1"
                nombre_mostrar = "Equilibrio EQ1 (Pies Juntos)"
                eq = derivadas.get("equilibrio", {})
                sway = float(eq.get("area_elipse_sway_m2", 0.0) or 0.0)
                dato_clave = f"{tiempo_p:.1f} s · Sway {sway:.4f} m²"
                color_sem = "VERDE" if tiempo_p >= 10.0 else "ROJO"

            elif "EQ2" in tipo_p:
                clave_grupo = "EQ2"
                nombre_mostrar = "Equilibrio EQ2 (Semitándem)"
                eq = derivadas.get("equilibrio", {})
                sd_ml = float(eq.get("desviacion_medial_lateral_m", 0.0) or 0.0)
                dato_clave = f"{tiempo_p:.1f} s · Desv. ML {sd_ml:.4f} m"
                if tiempo_p < 10.0:
                    color_sem = "ROJO"
                elif sd_ml >= 0.015:
                    color_sem = "AMARILLO"
                else:
                    color_sem = "VERDE"

            elif "EQ3" in tipo_p:
                clave_grupo = "EQ3"
                nombre_mostrar = "Equilibrio EQ3 (Tándem)"
                eq = derivadas.get("equilibrio", {})
                sway = float(eq.get("area_elipse_sway_m2", 0.0) or 0.0)
                dato_clave = f"{tiempo_p:.1f} s · Sway {sway:.4f} m²"
                color_sem = "VERDE" if tiempo_p >= 10.0 else ("AMARILLO" if tiempo_p >= 3.0 else "ROJO")

            elif "MDRT" in tipo_p:
                clave_grupo = "MDRT"
                nombre_mostrar = "Alcance MDRT"
                md = derivadas.get("mdrt", {})
                area_p = float(md.get("area_poligono_balance_m2", 0.0) or 0.0)
                asim = float(md.get("asimetria_mediolateral_pct", 0.0) or 0.0)
                dato_clave = f"Área {area_p:.3f} m² · Asim {asim:.1f}%"
                color_sem = "ROJO" if asim > 20.0 else ("AMARILLO" if asim > 10.0 else "VERDE")

            else:
                dato_clave = f"{tiempo_p:.1f} s · {vel_p:.2f} m/s"
                color_sem = "AMARILLO"

            if clave_grupo not in pruebas_comparativas:
                pruebas_comparativas[clave_grupo] = {
                    "nombre": nombre_mostrar,
                    "Control": None,
                    "Experimental": None,
                }
                orden_pruebas_lista.append(clave_grupo)

            pruebas_comparativas[clave_grupo][sesion_key] = (dato_clave, color_sem)

    if orden_pruebas_lista:
        filas_comp = [
            [
                Paragraph("<font color='white'><b>PRUEBA BIOMECÁNICA</b></font>", style_cuerpo),
                Paragraph("<font color='white'><b>SESIÓN CONTROL (T0)</b></font>", style_celda_centrada),
                "",
                Paragraph("<font color='white'><b>SESIÓN EXPERIMENTAL (T1)</b></font>", style_celda_centrada),
                "",
            ],
            [
                Paragraph("<font color='#E2E8F0'><b>Dominio / Test</b></font>", style_cuerpo),
                Paragraph("<font color='#E2E8F0'><b>Métrica</b></font>", style_celda_centrada),
                Paragraph("<font color='#E2E8F0'><b>Riesgo</b></font>", style_celda_centrada),
                Paragraph("<font color='#E2E8F0'><b>Métrica</b></font>", style_celda_centrada),
                Paragraph("<font color='#E2E8F0'><b>Riesgo</b></font>", style_celda_centrada),
            ],
        ]

        estilos_comp = [
            ("BACKGROUND", (0, 0), (0, 1), colors.HexColor("#0F172A")),
            ("BACKGROUND", (1, 0), (2, 0), colors.HexColor("#1E3A8A")),
            ("BACKGROUND", (3, 0), (4, 0), colors.HexColor("#0F766E")),
            ("BACKGROUND", (1, 1), (2, 1), colors.HexColor("#1E40AF")),
            ("BACKGROUND", (3, 1), (4, 1), colors.HexColor("#115E59")),
            ("SPAN", (0, 0), (0, 1)),
            ("SPAN", (1, 0), (2, 0)),
            ("SPAN", (3, 0), (4, 0)),
            ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
            ("LINEAFTER", (2, 0), (2, -1), 1.5, colors.HexColor("#64748B")),  
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ]

        for idx_fila, clave in enumerate(orden_pruebas_lista, start=2):
            item = pruebas_comparativas[clave]
            bg_fila_base = colors.white if idx_fila % 2 == 0 else colors.HexColor("#F8FAFC")
            estilos_comp.append(("BACKGROUND", (0, idx_fila), (0, idx_fila), bg_fila_base))

            # Celda Control
            if item["Control"]:
                d_ctrl, c_ctrl = item["Control"]
                bg_c, brd_c, txt_c, lbl_c = _obtener_color_semaforo(c_ctrl)
                celda_dato_c = Paragraph(d_ctrl, style_celda_centrada)
                celda_sem_c = Paragraph(f"<font color='{txt_c}'><b>{lbl_c}</b></font>", style_celda_centrada)
                estilos_comp.append(("BACKGROUND", (1, idx_fila), (1, idx_fila), bg_fila_base))
                estilos_comp.append(("BACKGROUND", (2, idx_fila), (2, idx_fila), colors.HexColor(bg_c)))
                estilos_comp.append(("LINEBEFORE", (2, idx_fila), (2, idx_fila), 2.5, colors.HexColor(brd_c)))
            else:
                celda_dato_c = Paragraph("<font color='#94A3B8'>Sin registro</font>", style_celda_centrada)
                celda_sem_c = Paragraph("<font color='#94A3B8'>—</font>", style_celda_centrada)
                estilos_comp.append(("BACKGROUND", (1, idx_fila), (2, idx_fila), bg_fila_base))

            # Celda Experimental
            if item["Experimental"]:
                d_exp, c_exp = item["Experimental"]
                bg_e, brd_e, txt_e, lbl_e = _obtener_color_semaforo(c_exp)
                celda_dato_e = Paragraph(d_exp, style_celda_centrada)
                celda_sem_e = Paragraph(f"<font color='{txt_e}'><b>{lbl_e}</b></font>", style_celda_centrada)
                estilos_comp.append(("BACKGROUND", (3, idx_fila), (3, idx_fila), bg_fila_base))
                estilos_comp.append(("BACKGROUND", (4, idx_fila), (4, idx_fila), colors.HexColor(bg_e)))
                estilos_comp.append(("LINEBEFORE", (4, idx_fila), (4, idx_fila), 2.5, colors.HexColor(brd_e)))
            else:
                celda_dato_e = Paragraph("<font color='#94A3B8'>Sin registro</font>", style_celda_centrada)
                celda_sem_e = Paragraph("<font color='#94A3B8'>—</font>", style_celda_centrada)
                estilos_comp.append(("BACKGROUND", (3, idx_fila), (4, idx_fila), bg_fila_base))

            filas_comp.append(
                [
                    Paragraph(f"<b>{item['nombre']}</b>", style_cuerpo),
                    celda_dato_c,
                    celda_sem_c,
                    celda_dato_e,
                    celda_sem_e,
                ]
            )

        # Ancho total: 126 + 102 + 105 + 102 + 105 = 540 pts
        tabla_comp = Table(filas_comp, colWidths=[126, 102, 105, 102, 105], repeatRows=2)
        tabla_comp.setStyle(TableStyle(estilos_comp))
        story.append(tabla_comp)
    else:
        story.append(Paragraph("Sin pruebas biomecánicas registradas.", style_cuerpo))

    story.append(Paragraph("3. Escalas Clínicas y Calidad de Vida", style_seccion))
    cuestionarios_completados = []
    id_pac = str(p_id).replace(".0", "").replace("PAC_", "").strip()

    if id_pac and id_pac != "N/A":
        try:
            with get_db_connection() as conn:
                query = """
                    SELECT Tipo_Cuestionario, Fecha_Hora, Puntuacion_Total, Resultado_Clase, Detalle_Respuestas_JSON
                    FROM EVALUACIONES_CLINICAS 
                    WHERE REPLACE(FK_ID_paciente, 'PAC_', '') = ? 
                       OR FK_ID_paciente = ? 
                       OR FK_ID_paciente = ?
                    ORDER BY Tipo_Cuestionario ASC, Fecha_Hora DESC, PK_ID_evaluacion DESC
                """
                df_evals = pd.read_sql_query(query, conn, params=(id_pac, id_pac, f"PAC_{id_pac}"))
                if not df_evals.empty:
                    cuestionarios_completados = df_evals.to_dict(orient="records")
        except Exception as err:
            print(f"[Aviso PDF] Error al consultar EVALUACIONES_CLINICAS: {err}")

    if cuestionarios_completados:
        filas_cuest = [
            [
                Paragraph("<font color='white'><b>ESCALA</b></font>", style_cuerpo),
                Paragraph("<font color='white'><b>FECHA</b></font>", style_celda_centrada),
                Paragraph("<font color='white'><b>PUNTUACIÓN</b></font>", style_celda_centrada),
                Paragraph("<font color='white'><b>CLASE / RESULTADO</b></font>", style_cuerpo),
            ]
        ]
        for ev in cuestionarios_completados:
            tipo_c = str(ev.get("Tipo_Cuestionario", "-")).strip()
            tipo_upper = tipo_c.upper()
            pts = ev.get("Puntuacion_Total")
            clase_raw = ev.get("Resultado_Clase")
            detalle_json = ev.get("Detalle_Respuestas_JSON")

            tiene_pts = pts is not None and str(pts).strip().lower() not in ["nan", "none", "null", ""]
            pts_str = f"{float(pts):.1f} pts" if tiene_pts else "Sin índice numérico"

            if "KCCQ" in tipo_upper:
                # Extraer respuestas de los 4 módulos desde Detalle_Respuestas_JSON
                resp = {}
                if isinstance(detalle_json, dict):
                    resp = detalle_json
                elif isinstance(detalle_json, str) and detalle_json.strip():
                    try:
                        resp = json.loads(detalle_json)
                    except Exception:
                        resp = {}

                if resp:
                    dom_fis = ", ".join(filter(None, [resp.get("k_1a"), resp.get("k_1b"), resp.get("k_1c")])) or "No registrado"
                    dom_sint = ", ".join(filter(None, [resp.get("k_2"), resp.get("k_3"), resp.get("k_4"), resp.get("k_5")])) or "No registrado"
                    dom_cv = ", ".join(filter(None, [resp.get("k_6"), resp.get("k_7")])) or "No registrado"
                    dom_soc = ", ".join(filter(None, [resp.get("k_8a"), resp.get("k_8b"), resp.get("k_8c")])) or "No registrado"

                    clase_str = (
                        f"<b>1. Limitación Física:</b> {dom_fis}<br/>"
                        f"<b>2. Frecuencia de Síntomas:</b> {dom_sint}<br/>"
                        f"<b>3. Calidad de Vida:</b> {dom_cv}<br/>"
                        f"<b>4. Interferencia Social:</b> {dom_soc}<br/>"
                        f"<i>* Clasificación clínica global por determinar por el personal médico.</i>"
                    )
                else:
                    clase_str = "<i>Resultados por determinar por el personal médico.</i>"

            else:
                # Resto de escalas (NYHA, MLHFQ, etc.)
                if clase_raw is not None and str(clase_raw).strip().lower() not in ["nan", "none", "null", ""]:
                    clase_str = str(clase_raw).strip()
                elif "MLHFQ" in tipo_upper and tiene_pts:
                    p_val = float(pts)
                    if p_val <= 24:
                        clase_str = "Buena calidad de vida (Impacto leve)"
                    elif p_val <= 45:
                        clase_str = "Calidad de vida moderada (Impacto intermedio)"
                    else:
                        clase_str = "Mala calidad de vida (Alto impacto sintomático)"
                else:
                    clase_str = "Evaluación registrada (Por determinar por el personal médico)"

            filas_cuest.append(
                [
                    Paragraph(f"<b>{tipo_c}</b>", style_cuerpo),
                    Paragraph(str(ev.get("Fecha_Hora", "-")), style_celda_centrada),
                    Paragraph(f"<b>{pts_str}</b>", style_celda_centrada),
                    Paragraph(clase_str, style_cuerpo),
                ]
            )

        t_cuest = Table(filas_cuest, colWidths=[95, 95, 95, 255], repeatRows=1)
        t_cuest.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#334155")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(t_cuest)
    else:
        story.append(Paragraph("No constan cuestionarios clínicos registrados.", style_cuerpo))
        
    story.append(Paragraph("4. Valoración y Notas del Profesional Clínico", style_seccion))
    if notas_paciente:
        for n in notas_paciente:
            fecha_n = n.get("fecha", "")
            autor_n = n.get("autor", "Clínico")
            texto_n = str(n.get("texto", n.get("Notas_Clinicas", ""))).strip()
            story.append(
                Paragraph(f"• <b>[{fecha_n} · {autor_n}]:</b> {texto_n}", style_cuerpo)
            )
    else:
        story.append(
            Paragraph("<i>Sin observaciones médicas registradas. Espacio reservado para valoración facultativa.</i>", style_cuerpo)
        )

    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#CBD5E1"), spaceAfter=5))
    story.append(
        Paragraph(
            "Nota de usabilidad clínica: Este informe sintetiza indicadores objetivos mediante código de colores "
            "(Verde: óptimo, Amarillo: vigilancia, Rojo: limitación) como herramienta de apoyo. La decisión diagnóstica "
            "y terapéutica corresponde exclusivamente al profesional sanitario.",
            style_nota_soporte,
        )
    )

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()



