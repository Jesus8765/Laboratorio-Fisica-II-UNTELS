"""
ui.py  -  Interfaz del simulador (prototipo v1), hecha con Streamlit.

Ejecutar desde la carpeta del proyecto:   streamlit run ui.py
La interfaz solo llama a run_simulation(params) y a las funciones de graficos.py;
no contiene física.
"""
import io

import numpy as np
import pandas as pd
import streamlit as st

import experimentos as ex
import graficos as gr
import physics as ph
import validacion as va
from simulation import CAMPOS_CSV, fila_resultado, guardar_csv, run_simulation
import csv

st.set_page_config(page_title="Viga deformable paramétrica", layout="wide")
st.title("Laboratorio de Elasticidad y Materiales")
st.subheader("Módulo: viga deformable paramétrica")
st.caption("Influencia de la geometría en la deformación de vigas elásticas (Euler-Bernoulli, "
           "régimen lineal elástico).")

# ----------------------------------------------------------------------------
# Panel de parámetros
# ----------------------------------------------------------------------------
with st.sidebar:
    st.header("Panel de parámetros")
    apoyo_txt = st.selectbox("Tipo de apoyo", ["Voladizo", "Viga simplemente apoyada"])
    apoyo = "cantilever" if apoyo_txt == "Voladizo" else "simply_supported"

    material = st.selectbox("Material", list(ph.MATERIALES) + ["Personalizado"])
    if material == "Personalizado":
        E = st.number_input("Módulo de elasticidad E (GPa)", min_value=0.1, max_value=1000.0,
                            value=200.0, step=1.0) * 1e9
    else:
        E = ph.MATERIALES[material]
        st.caption(f"E = {E / 1e9:.0f} GPa (valor aproximado de referencia)")

    tipo_carga = st.selectbox("Tipo de carga", ["Puntual", "Uniforme sobre toda la viga"])
    uniforme = tipo_carga.startswith("Uniforme")
    if uniforme:
        w = st.number_input("Carga uniforme w (N/m)", min_value=1.0, max_value=100000.0, value=500.0, step=50.0)
        F = 1000.0
    else:
        F = st.number_input("Fuerza F (N)", min_value=1.0, max_value=100000.0, value=1000.0, step=50.0)
    L = st.number_input("Longitud L (m)", min_value=0.1, max_value=20.0, value=2.0, step=0.1)
    b_mm = st.number_input("Ancho b (mm)", min_value=1.0, max_value=1000.0, value=50.0, step=1.0)
    h_mm = st.number_input("Altura h (mm)", min_value=1.0, max_value=1000.0, value=100.0, step=1.0)

    if uniforme:
        pct = 100.0 if apoyo == "cantilever" else 50.0       # solo referencia; la carga cubre toda la viga
    elif apoyo == "cantilever":
        pct = st.slider("Posición de la carga a (% de L)", min_value=5.0, max_value=100.0,
                        value=100.0, step=5.0)
    else:
        pct = st.slider("Posición de la carga a (% de L)", min_value=5.0, max_value=95.0,
                        value=50.0, step=5.0)
    a = L * pct / 100.0

    usar_sy = st.checkbox("Verificar esfuerzo de fluencia", value=False)
    sigma_y = None
    if usar_sy:
        sigma_y = st.number_input("σy (MPa)", min_value=1.0, max_value=2000.0, value=250.0, step=10.0) * 1e6

    incluir_cortante = st.checkbox("Incluir deformación por cortante (tipo Timoshenko)", value=False)
    nu, kappa = 0.30, 5.0 / 6.0
    if incluir_cortante:
        nu = st.number_input("Coeficiente de Poisson ν", min_value=0.01, max_value=0.49, value=0.30, step=0.01)
        k_txt = st.selectbox("Factor de corte κ", ["5/6 (habitual)", "2/3 (solución exacta)"])
        kappa = 5.0 / 6.0 if k_txt.startswith("5/6") else 2.0 / 3.0

    st.divider()
    fraccion = st.slider("Fracción de carga aplicada (%)", min_value=0.0, max_value=100.0,
                         value=100.0, step=5.0) / 100.0
    boton_guardar = st.button("Guardar corrida en corridas.csv")

params = dict(support=apoyo, F=F, a=a, L=L, b=b_mm / 1000.0, h=h_mm / 1000.0, E=E, sigma_y=sigma_y,
              shear=incluir_cortante, nu=nu, kappa=kappa)
if uniforme:
    params.update(load="uniform", w=w)

# ----------------------------------------------------------------------------
# Cálculo
# ----------------------------------------------------------------------------
try:
    r = run_simulation(params)
except ValueError as error:
    st.error(f"Parámetros no válidos: {error}")
    st.stop()

if boton_guardar:
    fila = guardar_csv(r, "corridas.csv")
    st.sidebar.success(f"Corrida {fila['id_corrida']} guardada.")

# Métricas principales
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Flecha máxima δmax", f"{r['delta_max'] * 1e3:.3f} mm")
c2.metric("Rigidez k = F/δmax", f"{r['k'] / 1e3:.1f} kN/m")
c3.metric("Esfuerzo máx. σmax", f"{r['sigma_max'] / 1e6:.2f} MPa")
c4.metric("Esbeltez L/h", f"{r['L_over_h']:.1f}")
c5.metric("Error numérico", f"{r['error_pct']:.4f} %")

if r["factor_lateral"] is not None:
    st.caption(f"Estabilidad lateral (estimación): la carga crítica es {r['factor_lateral']:.1f} veces la carga aplicada.")
if incluir_cortante:
    st.info(f"La deformación por cortante aumenta la flecha máxima en {r['aumento_cortante_pct']:.2f} %.")
for aviso in r["warnings"]:
    st.warning(aviso)

# ----------------------------------------------------------------------------
# Pestañas
# ----------------------------------------------------------------------------
t_def, t_carga, t_mom, t_sens, t_sup, t_val = st.tabs(
    ["Deformada", "Carga–deflexión", "Momento flector", "Sensibilidad (barrido rápido)",
     "Superficie b–h y área constante", "Validación"])

with t_def:
    st.pyplot(gr.fig_deformada(r, fraccion_carga=fraccion))
    st.caption(f"Se muestra la deformada al {fraccion * 100:.0f} % de la carga. "
               "La deflexión está ampliada para poder verse; los valores numéricos son reales.")

with t_carga:
    st.pyplot(gr.fig_carga_deflexion(params))
    formula_u = "½·∫ w·δ dx" if uniforme else "½·F·δ(a)"
    st.write(f"Energía de deformación U = {formula_u} = **{r['U']:.4f} J**")

with t_mom:
    st.pyplot(gr.fig_momento(r))

with t_sens:
    st.write("Flecha máxima al multiplicar **una** variable por 0,5 o por 2, manteniendo las demás "
             "constantes (la posición relativa de la carga se conserva).")
    base = r["delta_max"]
    filas = []
    for nombre, clave in [("Carga w" if uniforme else "Fuerza F", "w" if uniforme else "F"),
                          ("Longitud L", "L"), ("Ancho b", "b"), ("Altura h", "h"), ("Módulo E", "E")]:
        fila = {"Variable": nombre}
        for factor in (0.5, 2.0):
            q = dict(params)
            q[clave] = params[clave] * factor
            q["a"] = q["L"] * pct / 100.0
            q["sigma_y"] = None
            d = run_simulation(q)["delta_max"]
            fila[f"× {factor:g}: δmax (mm)"] = round(d * 1e3, 4)
            fila[f"× {factor:g}: δ/δ0"] = round(d / base, 3)
        filas.append(fila)
    st.dataframe(pd.DataFrame(filas), hide_index=True)
    st.info("El barrido conjunto de b y h y la comparación a área constante están en la pestaña siguiente.")

with t_sup:
    st.write("Superficie de respuesta δmax(b, h) con la fuerza, la longitud, el material y la posición "
             "de la carga actuales, y búsqueda de la configuración de menor deformación a área constante.")
    col1, col2 = st.columns(2)
    with col1:
        b_min, b_max = st.slider("Rango de b (mm)", min_value=10.0, max_value=500.0, value=(20.0, 200.0), step=5.0)
    with col2:
        h_min, h_max = st.slider("Rango de h (mm)", min_value=10.0, max_value=600.0, value=(20.0, 300.0), step=5.0)
    n_ejes = st.slider("Puntos por eje", min_value=10, max_value=40, value=20, step=1)
    base = dict(F=F, L=L, b=b_mm / 1000.0, h=h_mm / 1000.0, E=E)
    a_frac = pct / 100.0
    extra = dict(shear=incluir_cortante, nu=nu, kappa=kappa)
    if uniforme:
        extra.update(load="uniform", w=w)
    b_vals = np.linspace(b_min, b_max, n_ejes) / 1000.0
    h_vals = np.linspace(h_min, h_max, n_ejes) / 1000.0
    Z = ex.superficie_bh(apoyo, a_frac, base, b_vals, h_vals, **extra)
    A0 = base["b"] * base["h"]
    st.pyplot(gr.fig_superficie(b_vals, h_vals, Z, A0=A0, punto=(base["b"], base["h"])))
    st.caption("Las zonas con δmax/L > 0,05 quedan fuera de la hipótesis de pequeñas deformaciones.")

    st.subheader("Área de sección constante")
    c3, c4 = st.columns(2)
    with c3:
        r_max = st.number_input("Relación máxima h/b permitida", min_value=1.0, max_value=10.0, value=3.0, step=0.5)
    with c4:
        lh_min = st.number_input("Esbeltez mínima L/h (0 = sin límite)", min_value=0.0, max_value=100.0, value=0.0, step=1.0)
    opt = ex.optimo_area_constante(apoyo, a_frac, base, A0, r_max, lh_min=lh_min or None, **extra)
    if opt is None:
        st.warning("Las restricciones no dejan ninguna configuración posible con esta área.")
    else:
        actual = run_simulation({**params, "sigma_y": None})["delta_max"]
        st.table(pd.DataFrame({
            "Configuración": ["Actual", f"Óptima con h/b ≤ {r_max:g}"],
            "b (mm)": [f"{b_mm:.1f}", f"{opt['b'] * 1e3:.1f}"],
            "h (mm)": [f"{h_mm:.1f}", f"{opt['h'] * 1e3:.1f}"],
            "δmax (mm)": [f"{actual * 1e3:.4f}", f"{opt['delta'] * 1e3:.4f}"],
        }))
        st.success(f"Con la misma área ({A0 * 1e6:.0f} mm²), la flecha cambia en "
                   f"{(opt['delta'] / actual - 1) * 100:+.1f} %. Restricción activa: {opt['activa']}.")

with t_val:
    st.write("Comparación entre la solución analítica y la integración numérica de la ecuación "
             "de la curva elástica.")
    st.pyplot(gr.fig_comparacion(r))
    d_cerrada = ph.flecha_maxima_cerrada(apoyo, F, a, L, E, ph.momento_inercia(b_mm / 1000.0, h_mm / 1000.0))
    st.table(pd.DataFrame({
        "Comprobación": ["δmax por fórmula cerrada (mm)", "δmax del simulador (mm)",
                         "Error numérico (%)"],
        "Valor": [f"{d_cerrada * 1e3:.6f}", f"{r['delta_max'] * 1e3:.6f}", f"{r['error_pct']:.6f}"],
    }))
    st.caption("Criterio de aceptación propuesto: error numérico menor que 1 %.")

    st.subheader("Caso de la literatura: Lazarević et al. (2024)")
    filas_lit, _ = va.caso_lazarevic()
    st.table(pd.DataFrame({
        "Modelo": [f[0] for f in filas_lit],
        "Simulador (mm)": [f"{f[1] * 1e3:.4f}" for f in filas_lit],
        "Artículo (mm)": [f"{f[2] * 1e3:.3f}" for f in filas_lit],
        "Diferencia (%)": [f"{f[3]:.3f}" for f in filas_lit],
    }))
    st.pyplot(gr.fig_cortante_esbeltez())

# ----------------------------------------------------------------------------
# Descarga de la corrida actual
# ----------------------------------------------------------------------------
buf = io.StringIO()
escritor = csv.DictWriter(buf, fieldnames=CAMPOS_CSV)
escritor.writeheader()
escritor.writerow(fila_resultado(r))
st.download_button("Descargar esta corrida (CSV)", data=buf.getvalue().encode("utf-8"),
                   file_name="corrida.csv", mime="text/csv")
