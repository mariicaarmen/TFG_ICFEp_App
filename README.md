# Plataforma Web de Análisis Biomecánico para Pacientes con ICFEp

**Trabajo de Fin de Grado (TFG)** · Escuela Técnica Superior de Ingeniería Informática (ETSII)  
**Universidad de Málaga (UMA)**  
**Autora:** María del Carmen Ortiz Jiménez  

---

## Descripción General del Proyecto

Esta aplicación web clínica e interactiva ha sido diseñada y desarrollada para la ingesta, procesamiento cinemático, almacenamiento relacional e integración de biomarcadores funcionales en pacientes diagnosticados con **Insuficiencia Cardíaca con Fracción de Eyección Preservada (ICFEp)**, en el marco del proyecto de investigación **FUNNEL+**.

El sistema transforma series temporales tridimensionales procedentes de sensores de profundidad sin marcadores (**Microsoft Azure Kinect**) y sensores inerciales portátiles (**IMUs Shimmer**) en métricas biomecánicas objetivas y clínicamente interpretables, integrándolas con cuestionarios estandarizados de calidad de vida y generación automatizada de informes clínicos en PDF.

---

## Funcionalidades Principales

* **Control de Acceso y Roles Clínicos:** Autenticación protegida con gestión de estado de sesión (`st.session_state`) y diferenciación de perfiles (`medico`, `clinico`, `admin`).
* **Cuadro de Mando Ejecutivo (Dashboard) y SPPB Semiautomático:**
  * Selección de pacientes anonimizados (`PAC_XX`) con trazabilidad longitudinal (*Sesión Control T0* vs. *Sesión Experimental T1*).
  * Agregación automática de la batería **SPPB** (*Short Physical Performance Battery*) sobre 12 puntos, proyección de puntuación típica sobre curva normal interactiva y ratificación clínica.
* **Módulos Especializados de Evaluación Biomecánica:**
  * **Marcha (`4MWT` y `6MWT`):** Cálculo de Velocidad de Marcha Cómoda (VMC), Velocidad Máxima Rápida (VMR), Reserva de Velocidad, puntos de corte EWGSOP2 y análisis bifásico de fatiga aeróbica en 6 minutos.
  * **Control Postural (`EQ1`, `EQ2`, `EQ3`):** Proyección del centro de masas (*SpineBase*), cálculo del Área de la Elipse de Oscilación (*Sway*) al 95 % de confianza, excursión mediolateral/anteroposterior y estimación de *Jerk*.
  * **Fuerza y Potencia Neuromuscular (`5STS` y `30STS`):** Contaje de repeticiones, potencia media relativa normalizada, trabajo mecánico por repetición e índices de fatiga intra-prueba.
  * **Límites de Estabilidad Dinámica (`MDRT`):** Diagramas polares (*Radar*) en cuatro direcciones, cálculo de área de estabilidad, ángulo máximo de inclinación del tronco y desglose bifásico de alcance y retorno.
* **Escalas Clínicas Digitalizadas y Anotaciones:** Formularios interactivos persistentes para **NYHA**, **MLHFQ** (*Minnesota*) y **KCCQ-12** (*Kansas City*), junto con historial cronológico de notas clínicas.
* **Exportación de Informes Clínicos en PDF:** Generación programática mediante ReportLab y Matplotlib de dictámenes ejecutivos con codificación visual tipo semáforo clínico.

---

## Arquitectura y Estructura del Repositorio

El proyecto sigue una arquitectura modular desacoplada en tres capas (**Presentación**, **Lógica de Negocio** y **Persistencia**):

```text
TFG_ICFEp_App/
├── app.py                      # Orquestador principal, control de sesión y enrutamiento
├── requirements.txt            # Dependencias externas de Python
├── backend/
│   ├── biomarcadores.py        # Motor de cálculo cinemático, persistencia SQLite y PDF
│   └── ingesta_imus.py         # Preprocesamiento e ingesta normalizada de sensores Shimmer
├── frontend/
│   ├── assets/                 # Hojas de estilo CSS e identidad visual
│   └── views/                  # Vistas modulares (login, dashboard, pruebas y escalas)
├── database/
│   └── db_funnel+.db           # Base de datos relacional SQLite (cohortes anonimizadas)
└── script/
    └── analisis_exploratorio.py # Scripts auxiliares de depuración y modelado
```
---
## Instalación y Ejecución Local

Clonar el repositorio:
```bash
   git clone https://github.com/mariicaarmen/TFG_ICFEp_App.git
   cd TFG_ICFEp_App
   ```
Crear entorno virtual e instalar dependencias:
```bash
   python -m venv venv
   source venv/bin/activate        # En Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```
Ejecutar la aplicación web:
```bash
   streamlit run app.py
   ```
---
## Credenciales de Demostración (Entorno de Evaluación)
Para acceder a la plataforma desplegada o en ejecución local con fines de revisión académica:

Usuarios permitidos: medico, clinico o admin

Contraseña: icfep2026

**Aviso Legal:** Esta aplicación es un prototipo académico desarrollado exclusivamente con fines educativos y de investigación en el marco de un Trabajo de Fin de Grado (TFG) de la Universidad de Málaga. No constituye un dispositivo médico certificado ni una herramienta de diagnóstico clínico oficial.

