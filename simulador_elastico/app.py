"""
app.py - Simulador de ensayos de acero (Streamlit). ARCHIVO PRINCIPAL.

Ejecutar con cualquiera de estas dos formas:
    streamlit run app.py
    python app.py          (lanza Streamlit automáticamente)

Todos los cálculos están en motor.py (Python). Aquí solo se dibuja.
"""

import sys
import subprocess

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import Normalize
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle
import numpy as np
import pandas as pd
import streamlit as st
from streamlit.runtime.scriptrunner import get_script_run_ctx

import motor

AUTOR = "Rossell Sebastian Celestino Ochoa"
BG, FG, GRID = "#0b1120", "#f8fafc", "#1e293b"
AZUL, ROJO, CIAN, AMBAR = "#3b82f6", "#f87171", "#22d3ee", "#fbbf24"
TRACCION = "1. Tracción horizontal (estiramiento y rotura)"
FLEXION = "2. Flexión (pesos verticales colgados)"


def fmt(x, n=2):
    if x is None or np.isnan(x):
        return "—"
    if np.isposinf(x):
        return "∞"
    return f"{x:,.{n}f}"


def estilo_ejes(ax):
    ax.set_facecolor(BG)
    ax.tick_params(colors=FG)
    for s in ax.spines.values():
        s.set_color("#475569")
    ax.grid(color=GRID)


def barra_color(fig, ax, vmax, etiqueta):
    sm = plt.cm.ScalarMappable(norm=Normalize(0, vmax), cmap="jet")
    cb = fig.colorbar(sm, ax=ax, fraction=0.025, pad=0.01)
    cb.set_label(etiqueta, color=FG)
    cb.ax.yaxis.set_tick_params(color=FG, labelcolor=FG)
    cb.outline.set_edgecolor("#475569")


def malla(ax, x, yc, h, val, perfil, vmax=1.0, nb=14):
    """Dibuja un sólido 2D en franjas coloreadas con el mapa 'jet'.
    val: valor local a lo largo de x; perfil(s): variación a través del espesor (s en [-1,1])."""
    x, yc, h, val = map(np.asarray, (x, yc, h, val))
    vseg = 0.5 * (val[1:] + val[:-1])
    verts, cols = [], []
    for k in range(nb):
        s0, s1 = -1 + 2 * k / nb, -1 + 2 * (k + 1) / nb
        sm = (s0 + s1) / 2
        brillo = np.cos(0.5 * np.pi * sm) ** 0.6
        quad = np.stack([
            np.stack([x[:-1], yc[:-1] + h[:-1] * s0], -1),
            np.stack([x[1:], yc[1:] + h[1:] * s0], -1),
            np.stack([x[1:], yc[1:] + h[1:] * s1], -1),
            np.stack([x[:-1], yc[:-1] + h[:-1] * s1], -1)], 1)
        c = plt.cm.jet(np.clip(vseg * perfil(sm) / vmax, 0, 1))
        c[:, :3] = np.clip(c[:, :3] * (0.55 + 0.5 * brillo), 0, 1)
        verts.append(quad)
        cols.append(c)
    cols = np.concatenate(cols)
    ax.add_collection(PolyCollection(np.concatenate(verts), facecolors=cols,
                                     edgecolors=cols, linewidths=0.4))
    ax.plot(x, yc + h, color="#e2e8f0", lw=1.0, alpha=0.8)
    ax.plot(x, yc - h, color="#020617", lw=1.2, alpha=0.9)


# ------------------------------------------------------------------ TRACCIÓN
def figura_curva(t, i):
    fig, ax = plt.subplots(figsize=(9, 3.6))
    fig.patch.set_facecolor(BG)
    estilo_ejes(ax)
    ax.plot(t.eps * 100, t.sigma_MPa, color=AZUL, lw=2.6)
    sy, su = t.sy / 1e6, t.su / 1e6
    ax.axhline(sy, color=ROJO, ls="--", lw=1.2)
    ax.text(t.e_f * 100 * 0.35, sy * 0.88, f"σy = {sy:.0f} MPa", color=ROJO, ha="left", fontsize=9)
    ax.axhline(su, color=AMBAR, ls="--", lw=1.0)
    ax.text(t.e_f * 100, su * 1.02, f"σu = {su:.0f} MPa", color=AMBAR, ha="right", fontsize=9)
    ax.axvline(t.e_u * 100, color="#94a3b8", ls=":", lw=1)
    ax.text(t.e_u * 100, su * 0.05, " inicio de estricción", color="#94a3b8", fontsize=8)
    ax.scatter([t.eps[i] * 100], [t.sigma_MPa[i]], s=120, color=CIAN, edgecolor="white",
               linewidth=2, zorder=5)
    ax.set_xlim(0, t.e_f * 100 * 1.02)
    ax.set_ylim(0, su * 1.2)
    ax.set_xlabel("Deformación de ingeniería ε (%)", color=FG)
    ax.set_ylabel("Esfuerzo σ (MPa)", color=FG)
    ax.set_title("Curva esfuerzo – deformación (σ–ε)", color=FG, fontsize=11, fontweight="bold")
    fig.tight_layout()
    return fig


def figura_probeta(t, i):
    eps, sig = t.eps[i], t.sigma_MPa[i]
    rota = i >= motor.N_PASOS
    cuello = float(np.clip((eps - t.e_u) / (t.e_f - t.e_u), 0, 1))
    Lv = 1.0 + 0.45 * eps / t.e_f                      # alargamiento visual ampliado
    gap = 0.09 if rota else 0.0

    fig, ax = plt.subplots(figsize=(11, 3.8))
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    x = np.linspace(0, Lv, 400)
    u = x / Lv
    g = np.exp(-((u - 0.5) / 0.11) ** 2)
    h = 0.115 * (1 - 0.55 * cuello * g)
    val = sig / (t.su / 1e6) * (1 + 0.6 * cuello * g)  # el esfuerzo local sube en el cuello
    tramos = [(u < 0.49, -gap / 2), (u > 0.51, gap / 2)] if rota else [(u >= 0, 0.0)]
    for m, dx in tramos:
        malla(ax, x[m] + dx, np.full(m.sum(), 0.52), h[m], val[m], lambda s: 1.0)
    for lado, xx, txt, col in [(-1, -0.09 - gap / 2, "FIJO", "#cbd5e1"),
                               (1, Lv + gap / 2, "TRACCIÓN ➔", "#fca5a5")]:
        ax.add_patch(FancyBboxPatch((xx, 0.34), 0.09, 0.36, boxstyle="round,pad=0.01,rounding_size=0.015",
                                    fc="#334155", ec="#94a3b8", lw=1.5))
        ax.text(xx + 0.045, 0.52, txt, color=col, ha="center", va="center", fontsize=6.5, fontweight="bold")
    ax.text(Lv / 2, 0.80, f"Paso {i}: F = {t.F_kN[i]:.2f} kN · σ = {sig:.1f} MPa · ΔL = {t.dL_mm[i]:.2f} mm",
            color=FG, ha="center", fontsize=10, fontweight="bold")
    ax.text(Lv / 2, 0.24, "El alargamiento y el cuello se dibujan ampliados", color="#94a3b8",
            ha="center", fontsize=8.5)
    ax.set_xlim(-0.2, 1.72)
    ax.set_ylim(0.15, 0.9)
    ax.axis("off")
    ax.set_title("Ensayo de tracción — mapa de esfuerzo y estricción", color=FG, fontsize=11, fontweight="bold")
    barra_color(fig, ax, 1.0, "σ local / σu")
    fig.tight_layout()
    return fig


# ------------------------------------------------------------------- FLEXIÓN
def figura_viga(b, cargas, factor):
    xn = b.x / b.L
    razon = b.v_m / b.L
    amp = 0.08 / razon.max() if razon.max() > 0 else 0.0
    yc = 0.62 - razon * amp
    h = np.full_like(xn, 0.045)

    fig, ax = plt.subplots(figsize=(11, 4.4))
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    # σ en la fibra extrema; varía linealmente con la distancia al eje neutro
    malla(ax, xn, yc, h, b.sigma_MPa / b.sy_MPa, lambda s: abs(s), vmax=1.0)
    ax.plot(xn, np.full_like(xn, 0.62), color="#94a3b8", lw=0.8, ls=":")     # posición inicial

    for sx in (0.0, 1.0):
        ax.add_patch(Polygon([[sx - 0.035, 0.46], [sx + 0.035, 0.46], [sx, 0.575]], closed=True,
                             fc="#475569", ec="#cbd5e1", lw=1.2))
        ax.add_patch(Rectangle((sx - 0.05, 0.43), 0.10, 0.03, fc="#1e293b", ec="#64748b", lw=1))

    for k, (a, P) in enumerate(cargas):
        idx = int(np.argmin(np.abs(xn - a)))
        y0 = yc[idx] - h[idx]
        ax.plot([a, a], [y0, 0.36], color="#cbd5e1", lw=1.6)
        ax.add_patch(FancyBboxPatch((a - 0.05, 0.26), 0.10, 0.10, boxstyle="round,pad=0.005,rounding_size=0.012",
                                    fc="#991b1b", ec="#fca5a5", lw=1.2))
        ax.text(a, 0.31, f"P{k+1}\n{P * factor:.2f} kN", color="white", ha="center", va="center",
                fontsize=8, fontweight="bold")
        ax.annotate("", xy=(a, 0.14), xytext=(a, 0.25), arrowprops=dict(arrowstyle="-|>", color=ROJO, lw=1.6))

    ax.text(0.5, 0.86, f"Luz L = {b.L:.2f} m · deformada ampliada ×{amp:,.0f} · el espesor no está a escala",
            color="#94a3b8", ha="center", fontsize=8.5)
    ax.set_xlim(-0.12, 1.14)
    ax.set_ylim(0.08, 0.92)
    ax.axis("off")
    ax.set_title("Viga simplemente apoyada con pesos colgados — flexión y esfuerzo en la fibra extrema",
                 color=FG, fontsize=11, fontweight="bold")
    barra_color(fig, ax, 1.0, "σ / σy  (rojo = fluencia)")
    fig.tight_layout()
    return fig


def figura_diagramas(b):
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(11, 4.4), sharex=True)
    fig.patch.set_facecolor(BG)
    for ax in (a1, a2):
        estilo_ejes(ax)
    a1.fill_between(b.x, b.V_kN, color=AZUL, alpha=0.4)
    a1.plot(b.x, b.V_kN, color=AZUL, lw=2)
    a1.set_ylabel("V (kN)", color=FG)
    a1.set_title("Diagrama de fuerza cortante V(x) y momento flector M(x)", color=FG, fontsize=11, fontweight="bold")
    a2.fill_between(b.x, b.M_kNm, color=AMBAR, alpha=0.4)
    a2.plot(b.x, b.M_kNm, color=AMBAR, lw=2)
    a2.axhline(b.My_kNm, color=ROJO, ls="--", lw=1.2)
    a2.text(b.L * 0.99, b.My_kNm * 1.04, f"My = {b.My_kNm:.3f} kN·m (inicio de fluencia)", color=ROJO,
            ha="right", fontsize=8.5)
    a2.axhline(b.Mp_kNm, color="#e879f9", ls="--", lw=1.2)
    a2.text(b.L * 0.99, b.Mp_kNm * 1.04, f"Mp = {b.Mp_kNm:.3f} kN·m (rótula plástica)", color="#e879f9",
            ha="right", fontsize=8.5)
    a2.set_ylim(0, max(b.Mp_kNm, b.M_max_kNm) * 1.25)
    a2.set_ylabel("M (kN·m)", color=FG)
    a2.set_xlabel("Posición x (m)", color=FG)
    fig.tight_layout()
    return fig


def mostrar(fig):
    st.pyplot(fig)
    plt.close(fig)


def aviso(codigo, msg):
    {"ok": st.success, "warn": st.warning, "plastico": st.warning,
     "estriccion": st.warning, "rotura": st.error}[codigo](msg)


# ----------------------------------------------------------------- aplicación
def main():
    st.set_page_config(page_title="Simulador de ensayos de acero", page_icon="🔩", layout="wide")
    st.markdown(
        f"""<h1 style='text-align:center;color:#3b82f6;margin-bottom:0'>Simulador de ensayos y límite elástico del acero</h1>
        <p style='text-align:center;font-size:1.05rem;color:#94a3b8;margin-top:4px'>
        Tracción con curva σ–ε real por tramos o flexión de una viga con pesos colgados editables</p>
        <p style='text-align:center;font-size:.85rem;color:#64748b'>Autor: {AUTOR}</p>""",
        unsafe_allow_html=True)

    with st.sidebar:
        st.header("⚙️ Configuración del ensayo")
        modo = st.radio("Selecciona el tipo de ensayo:", (TRACCION, FLEXION))
        st.subheader("Propiedades del material")
        acero = st.selectbox("Grado de acero:", list(motor.ACEROS), key="acero")
        mat = motor.ACEROS[acero]
        st.caption(f"σy = {mat['sy']/1e6:.0f} MPa · σu = {mat['su']/1e6:.0f} MPa · E = 200 GPa "
                   "(valores típicos de referencia)")
        d_mm = st.number_input("Diámetro de la barra (mm):", min_value=1.0, value=20.0, step=1.0, key="d")
        if modo == TRACCION:
            L = st.number_input("Longitud inicial L (m):", min_value=0.1, value=1.0, step=0.1, key="L_t")
            st.subheader("Control de tracción")
            F_trab = st.number_input("Carga de trabajo (kN):", min_value=0.0, value=50.0, step=5.0)
            c1, c2, c3 = st.columns(3)
            c1.button("Fluencia", on_click=lambda: st.session_state.update(paso=motor.I_Y))
            c2.button("Máx.", on_click=lambda: st.session_state.update(paso=motor.I_U))
            c3.button("Rotura", on_click=lambda: st.session_state.update(paso=motor.N_PASOS))
            st.session_state.setdefault("paso", 0)
            st.slider("Avance del ensayo (paso)", 0, motor.N_PASOS, key="paso",
                      help="Mueve el trazador sobre la curva σ–ε")
        else:
            L = st.number_input("Luz entre apoyos L (m):", min_value=0.1, value=1.0, step=0.1, key="L_f")
            st.subheader("Pesos verticales editables")
            n = st.slider("Cantidad de pesos colgados", 1, 3, 2)
            cargas = []
            for k in range(n):
                st.markdown(f"**Peso {k+1}**")
                pos = st.slider(f"Posición (% de la luz) #{k+1}", 10, 90, [25, 65, 45][k], key=f"pos{k}")
                P = st.number_input(f"Carga vertical (kN) #{k+1}:", min_value=0.0, value=[0.40, 0.50, 0.20][k],
                                    step=0.05, format="%.2f", key=f"P{k}")
                cargas.append((pos / 100.0, P))
            factor = st.slider("Factor de aplicación de carga (%)", 0, 300, 100) / 100.0

    # ------------------------------------------------------------------ modo 1
    if modo == TRACCION:
        err = motor.validar_tension(d_mm, L, F_trab)
        if err:
            st.error(" ".join(err))
            st.stop()
        t = motor.tension(acero, d_mm, L, F_trab)
        i = int(st.session_state["paso"])
        aviso(*motor.estado_tension(t, i))
        FS = motor.factor_seguridad_tension(t, i)
        m = st.columns(4)
        m[0].metric("Fuerza aplicada F", f"{fmt(t.F_kN[i], 2)} kN")
        m[1].metric("Esfuerzo σ", f"{fmt(t.sigma_MPa[i], 1)} MPa")
        m[2].metric("Deformación ε", f"{t.eps[i]:.4f}")
        m[3].metric("Alargamiento ΔL", f"+{fmt(t.dL_mm[i], 2)} mm")
        m = st.columns(4)
        m[0].metric("Área A", f"{fmt(t.area_mm2, 2)} mm²")
        m[1].metric("Carga de fluencia Fy", f"{fmt(t.Fy_kN, 2)} kN", help="Fy = σy·A (límite elástico)")
        m[2].metric("Carga máxima Fu", f"{fmt(t.Fu_kN, 2)} kN", help="Fu = σu·A")
        m[3].metric("Energía U", f"{fmt(t.U_J[i], 2)} J", help="U = A·L·∫σ dε")
        m = st.columns(4)
        m[0].metric("Deformación de fluencia εy", f"{t.eps_y:.5f}")
        m[1].metric("Rigidez axial k", f"{fmt(t.rigidez_kN_m, 0)} kN/m")
        m[2].metric("FS actual (Fy/F)", fmt(FS, 3))
        m[3].metric("FS con carga de trabajo", fmt(t.FS_trabajo, 3), help="Fy / Ftrab")
        if t.FS_trabajo < 1:
            st.error("La carga de trabajo supera la carga de fluencia Fy: la barra fluiría (FS < 1).")
        mostrar(figura_probeta(t, i))
        mostrar(figura_curva(t, i))
        st.subheader("Tabla de incrementos")
        df = pd.DataFrame({"Paso": t.paso, "F (kN)": t.F_kN, "σ (MPa)": t.sigma_MPa, "ε": t.eps,
                           "ΔL (mm)": t.dL_mm, "U (J)": t.U_J})
        st.dataframe(df, hide_index=True)
        st.download_button("⬇ Exportar tabla CSV", df.to_csv(index=False).encode("utf-8-sig"),
                           "resultados_traccion.csv", "text/csv")
        st.caption("Modelo: σ = F/A · ε = ΔL/L · Fy = σy·A · FS = Fy/F · U = A·L·∫σ dε. "
                   "Curva de ingeniería por tramos (elástico, fluencia, endurecimiento, estricción).")

    # ------------------------------------------------------------------ modo 2
    else:
        err = motor.validar_viga(d_mm, L, cargas, factor)
        if err:
            st.error(" ".join(err))
            st.stop()
        b = motor.viga(acero, d_mm, L, cargas, factor)
        codigo, msg = motor.estado_viga(b)
        aviso(codigo, msg)
        carga_total = sum(P for _, P in cargas) * factor
        m = st.columns(4)
        m[0].metric("Carga colgada total", f"{fmt(carga_total, 2)} kN")
        m[1].metric("Reacciones RA / RB", f"{fmt(b.RA_kN, 3)} / {fmt(b.RB_kN, 3)} kN")
        m[2].metric("Momento máximo Mmax", f"{fmt(b.M_max_kNm, 4)} kN·m")
        m[3].metric("Esfuerzo máx. σ = M·c/I", f"{fmt(b.sigma_max_MPa, 1)} MPa")
        m = st.columns(4)
        m[0].metric("Deflexión máxima", f"{fmt(b.v_max_mm, 2)} mm",
                    help="Teoría elástica: válida solo mientras σmax < σy")
        m[1].metric("Factor de seguridad σy/σmax", fmt(b.FS, 3))
        m[2].metric("My (inicio de fluencia)", f"{fmt(b.My_kNm, 4)} kN·m")
        m[3].metric("Mp (rótula plástica)", f"{fmt(b.Mp_kNm, 4)} kN·m")
        mostrar(figura_viga(b, cargas, factor))
        mostrar(figura_diagramas(b))
        st.caption("Modelo de Euler-Bernoulli: σ = M·c/I con I = πd⁴/64 y c = d/2 · My = σy·I/c · "
                   "Mp = σy·d³/6 (sección circular). Las deflexiones usan superposición de cargas puntuales.")


if get_script_run_ctx() is None:
    subprocess.run([sys.executable, "-m", "streamlit", "run", __file__])
else:
    main()
