# -*- coding: utf-8 -*-
"""
==============================================================================
SIMULADOR DE LA ECUACIÓN DE CONTINUIDAD EN TUBERÍAS DE SECCIÓN VARIABLE
==============================================================================
Trabajo Aplicativo - Física II (CBR0306)
Facultad de Ingeniería de Sistemas Computacionales - UNTELS
Autor: [NOMBRE DEL ESTUDIANTE]

Instalación : pip install streamlit numpy matplotlib pandas
Ejecución   : streamlit run simulador_continuidad.py

MODELO FÍSICO (fluido ideal, incompresible, estacionario, irrotacional y
unidimensional; tubería circular horizontal):

  (1) Área circular ................ A = pi * D^2 / 4
  (2) Continuidad (caudal) ......... Q = A1*v1 = A2*v2 = cte
  (3) Flujo másico ................. mdot = rho * Q
  (4) Relación de diámetros ........ v2 = v1 * (D1/D2)^2
  (5) Bernoulli (horizontal) ....... P1 - P2 = 0.5*rho*(v2^2 - v1^2)
  (6) Reynolds ..................... Re = rho * v * D / mu
  (7) Pérdida de Borda-Carnot ...... dP_perd = 0.5*rho*(v1 - v2)^2
      (solo expansión brusca; el modelo ideal no la incluye)

Unidades: Sistema Internacional (m, m/s, m^3/s, kg/m^3, Pa). Solo en la
interfaz se muestran L/s y kPa por comodidad.
==============================================================================
"""

import math

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")                      # backend sin ventana (apto para web)
import matplotlib.pyplot as plt
import streamlit as st

# ----------------------------------------------------------------------------
# 1. DATOS DE FLUIDOS (valores típicos a 20 °C y 1 atm; son referenciales)
#    rho [kg/m^3], mu [Pa*s], pvap [Pa] (None = no aplica), c [m/s] vel. sonido
# ----------------------------------------------------------------------------
FLUIDOS = {
    "Agua":   {"rho": 1000.0, "mu": 1.002e-3, "pvap": 2339.0, "c": 1480.0},
    "Aceite": {"rho": 900.0,  "mu": 0.080,    "pvap": None,   "c": 1400.0},
    "Aire":   {"rho": 1.2,    "mu": 1.81e-5,  "pvap": None,   "c": 343.0},
}

RE_LAMINAR = 2300.0       # por debajo: flujo laminar en tuberías circulares
RE_TURBULENTO = 4000.0    # por encima: flujo turbulento (entre ambos: transición)


# ----------------------------------------------------------------------------
# 2. MODELO FÍSICO (funciones puras, sin interfaz: se pueden probar aparte)
# ----------------------------------------------------------------------------
def area_circular(D):
    """Ecuación (1): A = pi*D^2/4  [m^2], con D en metros."""
    return math.pi * D ** 2 / 4.0


def trapecio(y, x):
    """Regla del trapecio: integral de y(x) dx  (implementación propia para
    no depender de la versión de NumPy)."""
    return float(np.sum((y[1:] + y[:-1]) * np.diff(x)) / 2.0)


def caudal_por_integracion(D, v, N=1000):
    """Caudal NUMÉRICO por integración radial del campo de velocidad:
         Q = integral_0^R  v(r) * 2*pi*r  dr
    Con perfil uniforme v(r) = v (hipótesis unidimensional)."""
    r = np.linspace(0.0, D / 2.0, N + 1)
    return trapecio(2.0 * math.pi * r * v * np.ones_like(r), r)


def area_por_integracion(D, N=1000):
    """Área NUMÉRICA: integral_0^R 2*pi*r dr  (debe igualar pi*D^2/4)."""
    r = np.linspace(0.0, D / 2.0, N + 1)
    return trapecio(2.0 * math.pi * r, r)


def clasificar_regimen(Re):
    """Clasifica el régimen según el número de Reynolds."""
    if Re < RE_LAMINAR:
        return "Laminar"
    if Re <= RE_TURBULENTO:
        return "Crítico/transición"
    return "Turbulento"


def calcular_estado(D1, D2, v1, rho, mu, P1):
    """Resuelve el modelo analítico y devuelve un diccionario con resultados.
    Entradas en SI: D [m], v1 [m/s], rho [kg/m^3], mu [Pa*s], P1 [Pa]."""
    A1, A2 = area_circular(D1), area_circular(D2)   # ec. (1)
    Q = A1 * v1                                      # ec. (2): caudal
    v2 = Q / A2                                      # ec. (2)/(4): continuidad
    mdot = rho * Q                                   # ec. (3): flujo másico
    dP = 0.5 * rho * (v2 ** 2 - v1 ** 2)             # ec. (5): caída de presión
    P2 = P1 - dP                                     # presión de salida ideal
    Re1 = rho * v1 * D1 / mu                         # ec. (6)
    Re2 = rho * v2 * D2 / mu
    return {
        "D1": D1, "D2": D2, "beta": D2 / D1, "rho": rho, "mu": mu,
        "A1": A1, "A2": A2, "v1": v1, "v2": v2, "Q": Q, "mdot": mdot,
        "P1": P1, "P2": P2, "dP": dP, "Re1": Re1, "Re2": Re2,
        # conservación de masa: flujo másico de salida / flujo másico de entrada
        "conservacion": 100.0 * (rho * A2 * v2) / (rho * A1 * v1),
    }


def errores(analitico, numerico):
    """Errores absoluto, relativo y porcentual entre dos valores."""
    e_abs = abs(numerico - analitico)
    e_rel = e_abs / abs(analitico) if analitico != 0 else 0.0
    return e_abs, e_rel, 100.0 * e_rel


def validar(e, N=1000):
    """Validación numérica: contrasta la solución analítica con una calculada
    por integración radial. Devuelve (DataFrame, dQ, conservación %)."""
    A1n = area_por_integracion(e["D1"], N)
    A2n = area_por_integracion(e["D2"], N)
    Q1n = caudal_por_integracion(e["D1"], e["v1"], N)   # caudal numérico en 1
    v2n = Q1n / A2n                                      # continuidad numérica
    Q2n = caudal_por_integracion(e["D2"], v2n, N)        # caudal numérico en 2
    mdotn = e["rho"] * Q2n
    dPn = 0.5 * e["rho"] * (v2n ** 2 - e["v1"] ** 2)
    filas = [
        ("Área de entrada", "A1", "m²", e["A1"], A1n),
        ("Área de salida", "A2", "m²", e["A2"], A2n),
        ("Velocidad de salida", "v2", "m/s", e["v2"], v2n),
        ("Caudal volumétrico", "Q", "m³/s", e["Q"], Q2n),
        ("Flujo másico", "mdot", "kg/s", e["mdot"], mdotn),
        ("Caída de presión", "ΔP", "Pa", e["dP"], dPn),
    ]
    datos = []
    for nombre, simb, unidad, ana, num in filas:
        ea, er, ep = errores(ana, num)
        datos.append({"Magnitud": nombre, "Símbolo": simb, "Unidad": unidad,
                      "Analítico": f"{ana:.8e}", "Numérico": f"{num:.8e}",
                      "Error abs.": f"{ea:.3e}", "Error rel.": f"{er:.3e}",
                      "Error %": f"{ep:.3e}"})
    dQ = Q1n - Q2n                       # debe ser 0 (conservación de la masa)
    cons = 100.0 * Q2n / Q1n
    return pd.DataFrame(datos), dQ, cons


def curva_sensibilidad(D1, v1, beta_min=0.1, beta_max=1.5, M=300):
    """Curvas paramétricas en función de beta = D2/D1:
         v2(beta) = v1 / beta^2        (ec. 4)
         A2(beta) = pi*(beta*D1)^2/4   (ec. 1)"""
    beta = np.linspace(beta_min, beta_max, M)
    return beta, v1 / beta ** 2, np.pi * (beta * D1) ** 2 / 4.0


# ----------------------------------------------------------------------------
# 3. VISUALIZACIÓN (Matplotlib)
# ----------------------------------------------------------------------------
def figura_geometria(D1, D2, v1, v2, tipo):
    """Perfil longitudinal de la tubería con vectores de velocidad cuya
    longitud es PROPORCIONAL a la velocidad local."""
    rmax = max(D1, D2) / 2.0
    r1 = 0.5 * (D1 / 2.0) / rmax            # radio de dibujo (máx. = 0.5)
    r2 = 0.5 * (D2 / 2.0) / rmax
    if tipo.startswith("Gradual"):          # cono lineal entre x=1 y x=2
        xs = [0, 1, 2, 3]
        rs = [r1, r1, r2, r2]
    else:                                   # escalón brusco en x=1.5
        xs = [0, 1.5, 1.5, 3]
        rs = [r1, r1, r2, r2]

    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.fill_between(xs, rs, [-r for r in rs], color="#9ecae1", alpha=0.55)
    ax.plot(xs, rs, "k", lw=2)
    ax.plot(xs, [-r for r in rs], "k", lw=2)

    vmax = max(v1, v2)
    largo = lambda v: 0.7 * v / vmax        # longitud proporcional a v

    def flechas(x0, rp, v, color):
        for f in (-0.5, 0.0, 0.5):          # tres líneas de corriente
            ax.annotate("", xy=(x0 + largo(v), f * rp), xytext=(x0, f * rp),
                        arrowprops=dict(arrowstyle="-|>", color=color, lw=2))

    flechas(0.15, r1, v1, "#08519c")
    flechas(2.15 if tipo.startswith("Gradual") else 2.0, r2, v2, "#cb181d")
    if tipo.startswith("Gradual"):          # sección intermedia (D local)
        Dm = (D1 + D2) / 2.0
        vm = v1 * (D1 / Dm) ** 2
        flechas(1.15, 0.5 * (Dm / 2.0) / rmax, vm, "#6a51a3")
    ax.text(0.5, r1 + 0.12, f"D₁ = {D1:.3f} m\nv₁ = {v1:.3f} m/s", ha="center")
    ax.text(2.5, r2 + 0.12, f"D₂ = {D2:.3f} m\nv₂ = {v2:.3f} m/s", ha="center")
    ax.set_xlim(-0.1, 3.1)
    ax.set_ylim(-0.85, 0.95)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("Perfil longitudinal (longitud de flecha ∝ velocidad)")
    fig.tight_layout()
    return fig


def figura_sensibilidad(D1, v1, beta_actual, v2_actual, A2_actual, log_v):
    """v2 y A2 en función de beta = D2/D1, con el punto de operación."""
    beta, v2, A2 = curva_sensibilidad(D1, v1)
    fig, ax1 = plt.subplots(figsize=(8, 4))
    ax1.plot(beta, v2, color="#cb181d", lw=2, label="v₂ (m/s)")
    ax1.plot([beta_actual], [v2_actual], "o", color="#cb181d", ms=9)
    ax1.set_xlabel("Relación de diámetros β = D₂ / D₁")
    ax1.set_ylabel("Velocidad de salida v₂ (m/s)", color="#cb181d")
    if log_v:
        ax1.set_yscale("log")
    ax2 = ax1.twinx()
    ax2.plot(beta, A2, color="#08519c", lw=2, ls="--", label="A₂ (m²)")
    ax2.plot([beta_actual], [A2_actual], "s", color="#08519c", ms=8)
    ax2.set_ylabel("Área de salida A₂ (m²)", color="#08519c")
    ax1.grid(alpha=0.3)
    ax1.set_title("Sensibilidad: v₂ ∝ 1/β²  y  A₂ ∝ β²")
    fig.tight_layout()
    return fig



def entrada_doble(sb, etiqueta, clave, vmin, vmax, paso, defecto, fmt,
                  num_min=None, num_max=None):
    """Control con CAMPO NUMÉRICO (valor exacto) + DESLIZADOR sincronizados.
    El valor vigente vive en st.session_state[clave]. Si el número escrito
    excede el recorrido del deslizador, este queda en su tope y se usa el
    valor escrito."""
    if clave not in st.session_state:
        st.session_state[clave] = float(defecto)

    def desde_slider():
        st.session_state[clave] = float(st.session_state[clave + "_sl"])

    def desde_numero():
        st.session_state[clave] = float(st.session_state[clave + "_nm"])

    valor = st.session_state[clave]
    # sincroniza el estado de ambos widgets ANTES de crearlos
    st.session_state[clave + "_nm"] = valor
    st.session_state[clave + "_sl"] = min(max(valor, vmin), vmax)
    sb.number_input(etiqueta, min_value=float(vmin if num_min is None else num_min),
                    max_value=float(vmax if num_max is None else num_max),
                    step=float(paso), format=fmt, key=clave + "_nm",
                    on_change=desde_numero)
    sb.slider(etiqueta, float(vmin), float(vmax), step=float(paso), format=fmt,
              key=clave + "_sl", on_change=desde_slider,
              label_visibility="collapsed")
    return st.session_state[clave]

# ----------------------------------------------------------------------------
# 4. INTERFAZ (Streamlit)
# ----------------------------------------------------------------------------
def main():
    st.set_page_config(page_title="Simulador de continuidad", layout="wide")
    st.title("Simulador de la ecuación de continuidad")
    st.caption("Física II (CBR0306) · UNTELS · Fluido ideal, incompresible, "
               "estacionario, irrotacional y unidimensional")

    # ---------------- Controles (barra lateral) ----------------
    sb = st.sidebar
    sb.header("Parámetros de entrada")
    fluido = sb.selectbox("Fluido", ["Agua", "Aceite", "Aire", "Personalizado"])
    if fluido == "Personalizado":
        rho = sb.slider("Densidad ρ (kg/m³)", 0.1, 2000.0, 1000.0, 0.1)
        mu = sb.number_input("Viscosidad μ (Pa·s)", 1e-6, 10.0, 1.002e-3,
                             format="%.6f")
        pvap, c_son = None, None
    else:
        datos_f = FLUIDOS[fluido]
        rho, mu = datos_f["rho"], datos_f["mu"]
        pvap, c_son = datos_f["pvap"], datos_f["c"]
        sb.info(f"ρ = {rho} kg/m³ · μ = {mu:g} Pa·s")

    D1 = entrada_doble(sb, "Diámetro de entrada D₁ (m)", "D1",
                       0.010, 1.000, 0.005, 0.200, "%.4f", 0.001, 5.0)
    D2 = entrada_doble(sb, "Diámetro de salida D₂ (m)", "D2",
                       0.005, 1.000, 0.005, 0.100, "%.4f", 0.001, 5.0)
    modo = sb.radio("Modo de entrada", ["Velocidad v₁", "Caudal Q"])
    if modo == "Velocidad v₁":
        v1 = entrada_doble(sb, "Velocidad de entrada v₁ (m/s)", "v1",
                           0.01, 30.0, 0.01, 2.0, "%.4f", 0.0001, 100.0)
    else:
        Q_Ls = entrada_doble(sb, "Caudal Q (L/s)", "Q_Ls",
                             0.01, 200.0, 0.0001, 62.8319, "%.4f", 0.0001, 5000.0)
        v1 = (Q_Ls / 1000.0) / area_circular(D1)      # v1 = Q / A1
    P1_kPa = entrada_doble(sb, "Presión de entrada P₁ (kPa, absoluta)", "P1",
                           50.0, 1000.0, 1.0, 150.0, "%.1f", 1.0, 100000.0)
    tipo = sb.radio("Tipo de transición", ["Gradual (cónica)", "Brusca (escalón)"])

    # ---------------- Cálculo ----------------
    e = calcular_estado(D1, D2, v1, rho, mu, P1_kPa * 1000.0)

    tab1, tab2, tab3, tab4, tab5 = st.tabs(
        ["Resultados", "Geometría", "Sensibilidad", "Validación numérica",
         "Exportar"])

    # ---- Pestaña 1: resultados numéricos y ecuaciones ----
    with tab1:
        c = st.columns(4)
        c[0].metric("Área A₁ (m²)", f"{e['A1']:.6f}")
        c[1].metric("Área A₂ (m²)", f"{e['A2']:.6f}")
        c[2].metric("Velocidad v₁ (m/s)", f"{e['v1']:.4f}")
        c[3].metric("Velocidad v₂ (m/s)", f"{e['v2']:.4f}")
        c = st.columns(4)
        c[0].metric("Caudal Q (m³/s)", f"{e['Q']:.6f}",
                    f"{e['Q'] * 1000:.4f} L/s", delta_color="off")
        c[1].metric("Flujo másico ṁ (kg/s)", f"{e['mdot']:.4f}")
        c[2].metric("Presión P₂ (kPa)", f"{e['P2'] / 1000:.3f}",
                    f"ΔP = {e['dP'] / 1000:.3f} kPa", delta_color="off")
        c[3].metric("Conservación de masa (%)", f"{e['conservacion']:.6f}")
        c = st.columns(4)
        c[0].metric("Re₁", f"{e['Re1']:.0f}", clasificar_regimen(e["Re1"]),
                    delta_color="off")
        c[1].metric("Re₂", f"{e['Re2']:.0f}", clasificar_regimen(e["Re2"]),
                    delta_color="off")
        c[2].metric("Relación β = D₂/D₁", f"{e['beta']:.4f}")
        c[3].metric("Relación v₂/v₁", f"{e['v2'] / e['v1']:.4f}")

        # Alertas de validez del modelo
        if e["P2"] <= 0:
            st.error("P₂ ≤ 0: resultado no físico (el fluido no puede soportar "
                     "presión negativa). Aumente P₁ o reduzca la contracción.")
        elif pvap is not None and e["P2"] <= pvap:
            st.error("P₂ ≤ presión de vapor: riesgo de CAVITACIÓN; el modelo "
                     "monofásico deja de ser válido.")
        if c_son is not None and e["v2"] / c_son > 0.3:
            st.warning("Mach > 0.3: la hipótesis de incompresibilidad "
                       "no es adecuada.")
        if min(e["Re1"], e["Re2"]) < RE_LAMINAR:
            st.info("Re < 2300 en alguna sección: la continuidad (velocidades "
                    "medias) sigue válida, pero Bernoulli ideal no describe "
                    "la presión (domina la fricción viscosa).")
        if tipo.startswith("Brusca") and D2 > D1:
            perd = 0.5 * rho * (e["v1"] - e["v2"]) ** 2          # ec. (7)
            st.warning(f"Expansión brusca: pérdida de Borda-Carnot = "
                       f"{perd / 1000:.3f} kPa. Presión real aproximada "
                       f"P₂,real = {(e['P2'] - perd) / 1000:.3f} kPa "
                       f"(la ideal sobrestima la recuperación).")

        st.subheader("Ecuaciones del modelo")
        st.latex(r"Q = A_1 v_1 = A_2 v_2 = \text{cte}")
        st.latex(r"\dot m = \rho Q \qquad v_2 = v_1\left(\frac{D_1}{D_2}\right)^2")
        st.latex(r"P_1 - P_2 = \tfrac{1}{2}\rho\,(v_2^2 - v_1^2)")

    # ---- Pestaña 2: geometría ----
    with tab2:
        st.pyplot(figura_geometria(D1, D2, e["v1"], e["v2"], tipo))

    # ---- Pestaña 3: sensibilidad ----
    with tab3:
        log_v = st.checkbox("Escala logarítmica para v₂", value=True)
        st.pyplot(figura_sensibilidad(D1, e["v1"], e["beta"], e["v2"],
                                      e["A2"], log_v))

    # ---- Pestaña 4: validación numérica ----
    with tab4:
        N = st.select_slider("Subintervalos de integración N",
                             [10, 100, 1000, 10000], value=1000)
        df_val, dQ, cons = validar(e, N)
        st.dataframe(df_val, hide_index=True)
        c = st.columns(3)
        c[0].metric("ΔQ = Q₁ − Q₂ (m³/s)", f"{dQ:.3e}")
        c[1].metric("Conservación Q₂/Q₁ (%)", f"{cons:.8f}")
        c[2].metric("Error % máx. (6 magnitudes)",
                    f"{max(float(x) for x in df_val['Error %']):.3e}")
        if abs(dQ) < 1e-12 * max(e["Q"], 1e-300) + 1e-15:
            st.success("Validación aprobada: ΔQ ≈ 0 y error porcentual ≈ 0 %.")
        else:
            st.error("La diferencia de caudal supera la tolerancia numérica.")

        st.markdown("**Consistencia dimensional:** [Q] = L²·L/T = L³/T; "
                    "[ṁ] = M/L³·L³/T = M/T; [ρv²] = M/(L·T²) = Pa.")
        st.markdown("**Casos límite** (con D₁ y v₁ actuales):")
        filas = []
        for b in (1.0, 0.5, 0.1, 0.01):
            ee = calcular_estado(D1, b * D1, e["v1"], rho, mu, e["P1"])
            filas.append({"β = D₂/D₁": b, "v₂ (m/s)": f"{ee['v2']:.4g}",
                          "ΔP (kPa)": f"{ee['dP'] / 1000:.4g}"})
        st.dataframe(pd.DataFrame(filas), hide_index=True)
        st.caption("β → 1: v₂ → v₁ y ΔP → 0. β → 0: v₂ y ΔP divergen "
                   "(límite matemático; físicamente aparece cavitación).")

    # ---- Pestaña 5: exportación a CSV ----
    with tab5:
        tabla = pd.DataFrame([
            ("Fluido", "-", fluido, "-"),
            ("Densidad", "ρ", rho, "kg/m³"),
            ("Viscosidad dinámica", "μ", mu, "Pa·s"),
            ("Diámetro de entrada", "D1", D1, "m"),
            ("Diámetro de salida", "D2", D2, "m"),
            ("Área de entrada", "A1", e["A1"], "m²"),
            ("Área de salida", "A2", e["A2"], "m²"),
            ("Velocidad de entrada", "v1", e["v1"], "m/s"),
            ("Velocidad de salida", "v2", e["v2"], "m/s"),
            ("Caudal volumétrico", "Q", e["Q"], "m³/s"),
            ("Flujo másico", "mdot", e["mdot"], "kg/s"),
            ("Presión de entrada", "P1", e["P1"], "Pa"),
            ("Presión de salida (ideal)", "P2", e["P2"], "Pa"),
            ("Caída de presión", "ΔP", e["dP"], "Pa"),
            ("Reynolds entrada", "Re1", e["Re1"], "-"),
            ("Reynolds salida", "Re2", e["Re2"], "-"),
            ("Conservación de masa", "-", e["conservacion"], "%"),
        ], columns=["Magnitud", "Símbolo", "Valor", "Unidad"])
        tabla["Valor"] = tabla["Valor"].astype(str)   # evita tipos mixtos
        st.dataframe(tabla, hide_index=True)
        formato = st.radio("Formato del CSV",
                           ["Excel en español (separador ; y coma decimal)",
                            "Estándar (separador , y punto decimal)"])
        es_excel = formato.startswith("Excel")
        sep, dec = (";", ",") if es_excel else (",", ".")
        csv_res = tabla.to_csv(index=False, sep=sep, decimal=dec)
        st.download_button("Exportar resultados (.csv)",
                           csv_res.encode("utf-8-sig"),
                           file_name="resultados_continuidad.csv",
                           mime="text/csv")
        beta, v2c, A2c = curva_sensibilidad(D1, e["v1"])
        sens = pd.DataFrame({"beta": beta, "D2_m": beta * D1,
                             "v2_m_s": v2c, "A2_m2": A2c})
        st.download_button("Exportar curva de sensibilidad (.csv)",
                           sens.to_csv(index=False, sep=sep, decimal=dec).encode("utf-8-sig"),
                           file_name="sensibilidad_continuidad.csv",
                           mime="text/csv")


if __name__ == "__main__":
    main()
