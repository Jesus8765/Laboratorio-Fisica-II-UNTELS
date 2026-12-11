"""
graficos.py  -  Gráficas del simulador (prototipo v1).

Cada función recibe el resultado de run_simulation() y devuelve una figura de
Matplotlib (objeto Figure). No depende de la interfaz: la misma figura se puede
mostrar en Streamlit, guardar como PNG o insertar en un informe.
"""
import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import Polygon, Rectangle

import physics as ph
from simulation import curva_carga_deflexion
from validacion import LAZAREVIC_TABLA1

AZUL, ROJO, VERDE, GRIS = "#1f4e79", "#b00020", "#2e7d32", "#777777"


def escala_automatica(r, fraccion_visible=0.12):
    """Factor de ampliación para que la flecha máxima se vea como ~12 % de L."""
    dmax = r["delta_max"]
    if dmax <= 0:
        return 1.0
    bruto = fraccion_visible * r["params"]["L"] / dmax
    return 1.0 if bruto <= 1 else float(f"{bruto:.2g}")


def _apoyos(ax, apoyo, L):
    """Dibuja los símbolos de apoyo sobre el eje (en y = 0)."""
    t = 0.035 * L
    if apoyo == "cantilever":
        ax.add_patch(Rectangle((-0.03 * L, -0.07 * L), 0.03 * L, 0.14 * L,
                               fill=False, hatch="////", ec=GRIS, lw=1.2))
    else:
        ax.add_patch(Polygon([[0, 0], [-t, -2 * t], [t, -2 * t]], fc=GRIS, ec=GRIS))
        ax.add_patch(Polygon([[L, 0], [L - t, -2 * t], [L + t, -2 * t]], fc=GRIS, ec=GRIS))
        ax.plot([L - 1.4 * t, L + 1.4 * t], [-2.25 * t] * 2, color=GRIS, lw=2)


def fig_deformada(r, escala=None, fraccion_carga=1.0):
    """Viga original y deformada (con ampliación), apoyos y flecha máxima."""
    p = r["params"]
    L, a, apoyo = p["L"], p["a"], p["support"]
    escala = escala_automatica(r) if escala is None else escala
    x = r["x"]
    y = -r["delta_analitica"] * fraccion_carga * escala        # hacia abajo = negativo
    fig = Figure(figsize=(7.5, 3.6))
    ax = fig.subplots()
    ax.plot([0, L], [0, 0], color=AZUL, lw=7, alpha=0.30, solid_capstyle="butt", label="viga sin carga")
    ax.plot(x, y, color=ROJO, lw=2.4, label=f"deformada (ampliada ×{escala:g})")
    _apoyos(ax, apoyo, L)
    if p.get("load") == "uniform":
        # Carga uniforme: flechas repartidas a lo largo de la viga
        for xi in np.linspace(0.05 * L, 0.95 * L, 11):
            yi = float(np.interp(xi, x, y))
            ax.annotate("", xy=(xi, yi), xytext=(xi, yi + 0.16 * L),
                        arrowprops=dict(arrowstyle="-|>", color=VERDE, lw=1.6))
        ax.text(0.5 * L, 0.27 * L, f"w = {p['w']:.0f} N/m  (resultante {p['F']:.0f} N)", ha="center",
                color=VERDE, fontsize=9)
    else:
        # Carga puntual
        ya = float(np.interp(a, x, y))
        ax.annotate("", xy=(a, ya), xytext=(a, ya + 0.22 * L),
                    arrowprops=dict(arrowstyle="-|>", color=VERDE, lw=2.2))
        ax.text(a, ya + 0.235 * L, f"F = {p['F']:.0f} N", ha="center", color=VERDE, fontsize=9)
    # Flecha máxima
    i = int(np.argmax(r["delta_analitica"]))
    ax.plot(x[i], y[i], "o", color=ROJO)
    derecha = x[i] > 0.6 * L          # si el máximo está a la derecha, el texto va a su izquierda
    ax.annotate(f"δmax = {r['delta_max'] * fraccion_carga * 1e3:.3f} mm",
                (x[i], y[i]), textcoords="offset points", xytext=(-8 if derecha else 8, -18),
                ha="right" if derecha else "left", color=ROJO, fontsize=9)
    ax.set_xlim(-0.1 * L, 1.1 * L)
    ax.set_ylim(min(y.min(), -0.2 * L) - 0.05 * L, 0.30 * L)
    ax.set_xlabel("x (m)")
    ax.set_ylabel("posición vertical ampliada (m)")
    ax.set_title("Deformada de la viga")
    ax.grid(alpha=0.3)
    ax.legend(loc="lower left", fontsize=8)
    fig.tight_layout()
    return fig


def fig_momento(r):
    """Diagrama de momento flector M(x)."""
    p = r["params"]
    M = r["M"]
    fig = Figure(figsize=(7.5, 3.0))
    ax = fig.subplots()
    ax.plot(r["x"], M / 1e3, color=AZUL, lw=2)
    ax.fill_between(r["x"], M / 1e3, 0, color=AZUL, alpha=0.2)
    ax.axhline(0, color="k", lw=0.8)
    ax.set_xlabel("x (m)")
    ax.set_ylabel("M (kN·m)")
    ax.set_title(f"Momento flector (|M|max = {np.max(np.abs(M)) / 1e3:.3f} kN·m)")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    return fig


def fig_comparacion(r):
    """Solución analítica frente a numérica, y su diferencia."""
    x = r["x"]
    fig = Figure(figsize=(7.5, 4.4))
    ax1, ax2 = fig.subplots(2, 1, sharex=True, gridspec_kw={"height_ratios": [3, 1.3]})
    ax1.plot(x, r["delta_analitica"] * 1e3, color=AZUL, lw=2.2, label="analítica")
    paso = max(1, len(x) // 25)
    ax1.plot(x[::paso], r["delta_numerica"][::paso] * 1e3, "o", color="k", ms=4, label="numérica")
    ax1.set_ylabel("δ (mm), positiva hacia abajo")
    ax1.set_title(f"Solución analítica frente a numérica (error de δmax = {r['error_pct']:.4f} %)")
    ax1.legend()
    ax1.grid(alpha=0.3)
    ax2.plot(x, (r["delta_numerica"] - r["delta_analitica"]) * 1e6, color=ROJO, lw=1.6)
    ax2.set_xlabel("x (m)")
    ax2.set_ylabel("diferencia (µm)")
    ax2.grid(alpha=0.3)
    fig.tight_layout()
    return fig


def fig_carga_deflexion(params, n_pasos=20):
    """Curva carga–deflexión (incremento cuasiestático de F) con la energía U."""
    Fs, dms, _ = curva_carga_deflexion(params, n_pasos)
    fig = Figure(figsize=(6.0, 3.6))
    ax = fig.subplots()
    ax.plot(dms * 1e3, Fs, "-o", color=VERDE, ms=3.5, lw=1.8)
    ax.fill_between(dms * 1e3, Fs, 0, color=VERDE, alpha=0.15)
    ax.set_xlabel("δmax (mm)")
    ax.set_ylabel("F (N)")
    ax.set_title("Curva carga–deflexión (el área es proporcional a la energía)")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    return fig


def fig_cortante_esbeltez(nu=0.35):
    """Aumento de la flecha por cortante (voladizo con carga en el extremo) frente a L/h.
    Curvas del modelo y puntos de la Tabla 1 de Lazarević et al. (2024)."""
    lh = np.linspace(1, 10, 100)
    fig = Figure(figsize=(6.0, 3.6))
    ax = fig.subplots()
    for kappa, etiqueta, color in [(2 / 3, "κ = 2/3", AZUL), (5 / 6, "κ = 5/6", VERDE)]:
        ax.plot(lh, 100 * (1 + nu) / (2 * kappa) / lh**2, color=color, lw=2, label=f"modelo, {etiqueta}")
    ax.plot(list(LAZAREVIC_TABLA1), list(LAZAREVIC_TABLA1.values()), "ko", ms=6,
            label="Lazarević et al. (2024), Tabla 1")
    ax.axvline(10, color=ROJO, ls="--", lw=1)
    ax.text(9.8, 60, "umbral L/h = 10", color=ROJO, rotation=90, ha="right", fontsize=8)
    ax.set_yscale("log")
    ax.set_xlabel("L/h")
    ax.set_ylabel("aumento de la flecha por cortante (%)")
    ax.set_title(f"Efecto del cortante según la esbeltez (ν = {nu})")
    ax.grid(alpha=0.3, which="both")
    ax.legend(fontsize=8)
    fig.tight_layout()
    return fig


# ----------------------------------------------------------------------------
# Figuras de la experimentación numérica (semana 9)
# ----------------------------------------------------------------------------
def fig_sensibilidad(resultado_sens):
    """delta_max / delta_base frente al factor aplicado a cada variable (escala log-log)."""
    fig = Figure(figsize=(6.4, 4.0))
    ax = fig.subplots()
    colores = {"F": VERDE, "L": ROJO, "b": "#e08a00", "h": AZUL, "E": GRIS}
    for var, d in resultado_sens.items():
        d0 = d["delta"][list(d["factores"]).index(1.0)]
        ax.plot(d["factores"], d["delta"] / d0, "--s" if var == "E" else "-o", ms=4, lw=1.8, color=colores[var],
                label=f"{var}: pendiente = {d['exponente']:+.2f}" + (" (coincide con b)" if var == "E" else ""))
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("factor aplicado a la variable (× valor base)")
    ax.set_ylabel("δmax / δmax,base")
    ax.set_title("Sensibilidad de la flecha a cada variable (una a la vez)")
    ax.grid(alpha=0.3, which="both")
    ax.legend(fontsize=8)
    fig.tight_layout()
    return fig


def fig_superficie(b_vals, h_vals, Z, A0=None, punto=None, titulo="Voladizo (carga en el extremo)"):
    """Superficie de respuesta delta_max(b, h) como mapa de contornos (escala logarítmica)."""
    fig = Figure(figsize=(6.6, 4.4))
    ax = fig.subplots()
    B, H = np.meshgrid(b_vals * 1e3, h_vals * 1e3)
    cs = ax.contourf(B, H, np.log10(Z * 1e3), levels=18, cmap="viridis_r")
    cl = ax.contour(B, H, np.log10(Z * 1e3), levels=cs.levels[::3], colors="k", linewidths=0.4)
    ax.clabel(cl, fmt=lambda v: f"{10**v:.3g}", fontsize=7)
    fig.colorbar(cs, ax=ax, label="log₁₀ δmax (mm)")
    if A0 is not None:
        bb = np.linspace(b_vals.min(), b_vals.max(), 200)
        hh = A0 / bb
        m = (hh >= h_vals.min()) & (hh <= h_vals.max())
        ax.plot(bb[m] * 1e3, hh[m] * 1e3, "w--", lw=1.8, label=f"área constante {A0 * 1e6:.0f} mm²")
    if punto is not None:
        ax.plot(punto[0] * 1e3, punto[1] * 1e3, "r*", ms=13, label="caso base")
    ax.set_xlabel("ancho b (mm)")
    ax.set_ylabel("altura h (mm)")
    ax.set_title(f"Superficie de respuesta δmax(b, h): {titulo}", fontsize=9.5)
    ax.legend(loc="upper right", fontsize=8)
    fig.tight_layout()
    return fig


def fig_area_constante(resultados_r, base, A0, apoyo):
    """delta_max frente a h/b a área constante, con el óptimo de cada restricción h/b <= r_max."""
    from experimentos import delta_cerrado_area_cte
    r = np.linspace(0.25, 6.5, 200)
    fig = Figure(figsize=(6.4, 3.8))
    ax = fig.subplots()
    ax.plot(r, [delta_cerrado_area_cte(apoyo, base, A0, x) * 1e3 for x in r], color=AZUL, lw=2,
            label="δmax ∝ 1/r  (fórmula cerrada)")
    for rm, o in resultados_r.items():
        if o:
            ax.plot(o["r"], o["delta"] * 1e3, "o", color=ROJO, ms=7)
            ax.annotate(f"r_max = {rm:g}", (o["r"], o["delta"] * 1e3), textcoords="offset points",
                        xytext=(6, 6), fontsize=8, color=ROJO)
    ax.set_xlabel("relación h/b de la sección (área constante)")
    ax.set_ylabel("δmax (mm)")
    ax.set_title(f"Área constante A₀ = {A0 * 1e6:.0f} mm²: óptimo según la restricción h/b ≤ r_max")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    return fig


def fig_posicion(fracs, deltas):
    """delta_max normalizado frente a la posición relativa de la carga a/L."""
    fig = Figure(figsize=(6.4, 3.6))
    ax = fig.subplots()
    dv = deltas["cantilever"]
    xs_v = np.append(fracs, 1.0)
    ax.plot(xs_v, dv / dv[-1], "-o", ms=4, color=ROJO, label="voladizo (ref.: carga en el extremo)")
    da = deltas["simply_supported"]
    ax.plot(fracs, da / da.max(), "-s", ms=4, color=AZUL, label="apoyada (ref.: carga central)")
    ax.set_xlabel("posición de la carga a/L")
    ax.set_ylabel("δmax / δmax de referencia")
    ax.set_title("Influencia de la posición de la carga")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    return fig


def fig_estabilidad(lam_por_L, rs=None):
    """Factor de seguridad lateral (carga crítica / carga aplicada) frente a h/b a área constante."""
    import experimentos as ex
    rs = ex.R_LATERAL if rs is None else rs
    fig = Figure(figsize=(6.4, 3.8))
    ax = fig.subplots()
    colores = [AZUL, ROJO, "#2e7d32", "#7b1fa2"]
    for (L, lam), c in zip(lam_por_L.items(), colores):
        ax.semilogy(rs, lam, "-o", ms=4, color=c, label=f"L = {L:g} m")
    ax.axhline(3.0, color="k", ls="--", lw=1)
    ax.annotate("límite propuesto λ = 3", (rs[0], 3.0), textcoords="offset points", xytext=(4, 4), fontsize=8)
    ax.set_xlabel("relación h/b de la sección (área constante)")
    ax.set_ylabel("λ = carga crítica lateral / carga aplicada")
    ax.set_title("Estabilidad lateral del voladizo a área constante (A = 5000 mm², F = 1 kN)", fontsize=9)
    ax.grid(alpha=0.3, which="both")
    ax.legend(fontsize=8)
    fig.tight_layout()
    return fig
