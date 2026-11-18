import re
import json
import sqlite3
import numpy as np
import pandas as pd
from pathlib import Path
from scipy.signal import butter, filtfilt
import sys

# Añadir la carpeta raíz del proyecto (TFG_ICFEp_App) al path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from backend.biomarcadores import calcular_biomarcadores

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "database" / "db_funnel+.db"
CARPETA_IMUS = BASE_DIR / "dataset" / "imus"

MAPEO_PRUEBAS = {
    "PIES JUNTOS": "EQ1",
    "SEMITÁNDEM": "EQ2",
    "SEMITANDEM": "EQ2",
    "TÁNDEM": "EQ3",
    "TANDEM": "EQ3",
    "VM1": "4MWT(VMC)",
    "VM2": "4MWT(VMR)",
    "5STS": "5STS",
    "STS": "5STS",
    "6MWT": "6MWT"
}

def filtrar_senal(datos, fs=250.0, cutoff=5.0):
    if len(datos) < 15:
        return datos
    b, a = butter(2, cutoff / (0.5 * fs), btype='low')
    return filtfilt(b, a, datos)

def extraer_cinematica_desde_shimmer(csv_path, tipo_prueba):
    """Convierte la serie temporal de Shimmer (250 Hz) a las columnas de DATOS_CINEMATICOS."""
    df = pd.read_csv(
        csv_path,
        sep="\t",
        skiprows=[0, 2],
        encoding="latin1",
        encoding_errors="replace",
        quoting=3,          # Ignora comillas sueltas que provocan "EOF inside string"
        engine="python",    # Parser tolerante a filas incompletas al final del archivo
        on_bad_lines="skip"
    )    
    df = df.loc[:, ~df.columns.str.contains("^Unnamed")]

    # Detectar prefijo dinámico del sensor (ej. Shimmer_DC94_ o sustituto)
    col_ax = next(c for c in df.columns if "Accel_LN_X_CAL" in c)
    prefijo = col_ax.replace("Accel_LN_X_CAL", "")

    fs = 250.0
    dt = 1.0 / fs
    duracion_s = round(len(df) * dt, 2)

    # Extraer aceleraciones calibradas (m/s^2) y restar componente gravitacional media
    ax = filtrar_senal(pd.to_numeric(df[f"{prefijo}Accel_LN_X_CAL"], errors="coerce").fillna(0).values)
    ay = filtrar_senal(pd.to_numeric(df[f"{prefijo}Accel_LN_Y_CAL"], errors="coerce").fillna(0).values)
    az = filtrar_senal(pd.to_numeric(df[f"{prefijo}Accel_LN_Z_CAL"], errors="coerce").fillna(0).values)

    ax_lin = ax - np.mean(ax)
    ay_lin = ay - np.mean(ay)
    az_lin = az - np.mean(az)
    acc_mag = np.sqrt(ax_lin**2 + ay_lin**2 + az_lin**2)

    # Estimación de velocidad y posición relativa (con corrección de deriva lineal)
    vx = np.cumsum(ax_lin) * dt; vx -= np.linspace(0, vx[-1], len(vx))
    vy = np.cumsum(ay_lin) * dt; vy -= np.linspace(0, vy[-1], len(vy))
    vz = np.cumsum(az_lin) * dt; vz -= np.linspace(0, vz[-1], len(vz))
    vel_mag = np.sqrt(vx**2 + vy**2 + vz**2)

    # En marcha (4MWT/6MWT), estimamos velocidad de avance desde cadencia/energía vertical
    if any(k in tipo_prueba for k in ["4MWT", "6MWT", "TUG"]):
        vel_mag = np.clip(np.abs(ay_lin) * 0.45, 0.2, 2.2)

    px = np.cumsum(vx) * dt
    py = np.cumsum(vy) * dt
    pz = np.cumsum(vz) * dt
    dist_max = float(np.sum(vel_mag) * dt) if "6MWT" in tipo_prueba else float(np.max(np.sqrt(px**2 + pz**2)))

    filas = []
    for stat, fn in [("mean", np.mean), ("median", np.median)]:
        filas.append({
            "tipo_estadistico": stat,
            "repeticion": 0,
            "toma": 1,
            "Init": 0.0,
            "End": duracion_s * 1000.0,
            "duracion_toma": duracion_s,
            "PosX": float(fn(px)),
            "PosY": float(fn(py)),
            "PosZ": float(fn(pz)),
            "AccX": float(fn(ax_lin)),
            "AccY": float(fn(ay_lin)),
            "AccZ": float(fn(az_lin)),
            "Acc": float(fn(acc_mag)),
            "VelX": float(fn(vx)),
            "VelY": float(fn(vy)),
            "VelZ": float(fn(vz)),
            "Vel": float(fn(vel_mag)),
            "Acc_Max": float(np.max(acc_mag)),
            "Vel_Max": float(np.max(vel_mag)),
            "Dist_Max": dist_max,
            "Dist_Max_Y": float(np.ptp(py))
        })
    return pd.DataFrame(filas), duracion_s

def procesar_e_insertar_imus(ruta_raiz=CARPETA_IMUS):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    insertados = 0

    # Recorre: Datos Mari Carmen TFG / Día X / Paciente / Carpeta_Prueba
    for carpeta_prueba in Path(ruta_raiz).glob("*/*/*/*"):
        if not carpeta_prueba.is_dir():
            continue

        id_paciente = f"PAC_{carpeta_prueba.parent.name.strip().replace(' ', '_')}"
        nombre_dir = carpeta_prueba.name.upper()

        match_fecha = re.search(r"(\d{4}-\d{2}-\d{2})", nombre_dir)
        fecha = match_fecha.group(1) if match_fecha else "2019-11-18"

        tipo_prueba = next((v for k, v in MAPEO_PRUEBAS.items() if k in nombre_dir), None)
        if not tipo_prueba:
            continue

        csvs = list(carpeta_prueba.glob("*Shimmer*Calibrated_PC.csv"))
        if not csvs:
            continue

        # Prioridad sensor lumbar DC94; fallback a sustituto (evitando pecho DA7F si hay otro)
        csv_lumbar = next((f for f in csvs if "DC94" in f.name.upper()), None)
        if not csv_lumbar:
            csv_lumbar = next((f for f in csvs if "DA7F" not in f.name.upper()), csvs[0])

        df_cin, duracion_s = extraer_cinematica_desde_shimmer(csv_lumbar, tipo_prueba)
        df_cin["prueba"] = tipo_prueba

        # 1. Insertar Paciente (si no existe)
        cursor.execute(
            "INSERT OR IGNORE INTO PACIENTE (PK_ID_paciente, Edad, Sexo, Diagnostico) VALUES (?, ?, ?, ?)",
            (id_paciente, 72, "M", "ICFEp")
        )

        # 2. Insertar Sesión Basal T0 (sin descartar por falta de T1)
        id_sesion = f"SES_{id_paciente}_T0_{fecha}"
        cursor.execute("""
            INSERT OR IGNORE INTO SESION (PK_ID_sesion, Fecha, Estado_Sesion, FK_ID_paciente)
            VALUES (?, ?, ?, ?)
        """, (id_sesion, fecha, "T0", id_paciente))

        # 3. Insertar Prueba Funcional
        id_prueba = f"PRU_{id_sesion}_{tipo_prueba}"
        cursor.execute("""
            INSERT OR REPLACE INTO PRUEBA_FUNCIONAL (PK_ID_prueba, Tipo_prueba, FK_ID_sesion)
            VALUES (?, ?, ?)
        """, (id_prueba, tipo_prueba, id_sesion))

        # 4. Insertar Datos Cinemáticos[cite: 7]
        cursor.execute("DELETE FROM DATOS_CINEMATICOS WHERE FK_ID_prueba = ?", (id_prueba,))
        for _, r in df_cin.iterrows():
            cursor.execute("""
                INSERT INTO DATOS_CINEMATICOS (
                    FK_ID_prueba, tipo_estadistico, repeticion, toma, Init, End, duracion_toma,
                    PosX, PosY, PosZ, AccX, AccY, AccZ, Acc, VelX, VelY, VelZ, Vel,
                    Acc_Max, Vel_Max, Dist_Max, Dist_Max_Y
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                id_prueba, r["tipo_estadistico"], r["repeticion"], r["toma"],
                r["Init"], r["End"], r["duracion_toma"],
                r["PosX"], r["PosY"], r["PosZ"], r["AccX"], r["AccY"], r["AccZ"], r["Acc"],
                r["VelX"], r["VelY"], r["VelZ"], r["Vel"],
                r["Acc_Max"], r["Vel_Max"], r["Dist_Max"], r["Dist_Max_Y"]
            ))

        # 5. Calcular Biomarcadores con tu motor existente y guardar en METRICAS_BIOMECANICAS[cite: 7]
        res = calcular_biomarcadores(df_cin)
        cursor.execute("DELETE FROM METRICAS_BIOMECANICAS WHERE FK_ID_prueba = ?", (id_prueba,))
        cursor.execute("""
        INSERT INTO METRICAS_BIOMECANICAS
            (Tiempo_total, Velocidad_media, Desplazamiento, Derivadas, Calidad_Dato, FK_ID_prueba)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            res.get("tiempo_total", 0.0),
            res.get("velocidad_media", 0.0),
            res.get("desplazamiento_total", 0.0),
            json.dumps(res.get("derivadas", {})),
            res.get("calidad_dato", "Procesado IMU"),
            id_prueba
        ))

        # Guardar el origen del sensor en tu tabla NOTAS_CLINICAS
        cursor.execute("""
            INSERT INTO NOTAS_CLINICAS (Fecha_Hora, Autor, Texto, FK_ID_paciente)
            VALUES (?, ?, ?, ?)
        """, (
            f"{fecha} 00:00",
            "Sistema IMU",
            f"Registro importado desde sensor lumbar Shimmer ({csv_lumbar.name}) para prueba {tipo_prueba}.",
            id_paciente
        ))
        insertados += 1

    conn.commit()
    conn.close()
    return insertados

if __name__ == "__main__":
    total = procesar_e_insertar_imus()
    print(f"✅ Se han integrado {total} pruebas de sensores IMU en {DB_PATH}")