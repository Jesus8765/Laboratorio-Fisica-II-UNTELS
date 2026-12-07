"""Figuras de la experimentacion numerica. Las usa experimentos.py."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
from matplotlib.colors import ListedColormap

import experimentos as ex
import physics as ph
from simulation import run_simulation

AZUL, ROJO, GRIS, TEXTO = "#1f77b4", "#c0392b", "#7b8794", "#1f2933"
PALETA = ["#1f4e79", "#2a9d8f", "#e9a23b", "#c0392b", "#7a4fa3", "#555555"]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": GRIS, "axes.labelcolor": TEXTO})


def _guardar(fig, carpeta, nombre):
    fig.savefig(carpeta / nombre, dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_caudal(carpeta, esc):
    """Fig. 10: dP frente a Q para seis razones (escenario E1)."""
    fig, ax = plt.subplots(figsize=(6.3, 4.0))
    filas = esc["E1"]
    for i, razon in enumerate((0.3, 0.4, 0.5, 0.6, 0.7, 0.8)):
        f = [x for x in filas if x["razon"] == razon]
        ax.plot([x["Q_Ls"] for x in f], [x["dP_Pa"] / 1000 for x in f],
                "o-", ms=3.5, lw=1.5, color=PALETA[i], label=f"D2/D1 = {razon}")
    q = np.array([0.5, 5.0])
    ax.plot(q, 0.2 * q ** 2, ls=":", color="k", lw=1)
    ax.text(2.7, 0.2 * 2.7 ** 2 * 0.45, "pendiente 2", fontsize=8)
    lim = (ex.PATRON["P1"] * 1000 - ph.PV_AGUA) / 1000
    ax.axhline(lim, color=ROJO, ls="--", lw=1)
    ax.text(0.52, lim * 1.12, "límite de cavitación (P2 = Pv)", color=ROJO,
            fontsize=8)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xticks([0.5, 1, 2, 5]); ax.set_xticklabels(["0.5", "1", "2", "5"])
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xlabel("Q (L/s)"); ax.set_ylabel("ΔP (kPa)")
    ax.grid(alpha=0.3, which="both"); ax.legend(fontsize=7.5, frameon=False,
                                               loc="lower right", ncol=2)
    _guardar(fig, carpeta, "fig10_caudal.png")


def fig_razon(carpeta, esc):
    """Fig. 11: dP y v2 frente a D2/D1 (escenario E2)."""
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.3, 3.5))
    for i, Q in enumerate((1.0, 2.0, 3.0)):
        f = [x for x in esc["E2"] if x["Q_Ls"] == Q]
        r = [x["razon"] for x in f]
        a.plot(r, [x["dP_Pa"] / 1000 for x in f], "o-", ms=3.5, color=PALETA[i],
               label=f"Q = {Q:g} L/s")
        b.plot(r, [x["v2_m_s"] for x in f], "o-", ms=3.5, color=PALETA[i])
    a.set_yscale("log"); a.set_ylabel("ΔP (kPa), escala log")
    b.set_yscale("log"); b.set_ylabel("v2 (m/s), escala log")
    for ax in (a, b):
        ax.set_xlabel("D2 / D1"); ax.grid(alpha=0.3, which="both")
    a.legend(fontsize=7.5, frameon=False)
    a.set_title("(a)", loc="left", fontsize=9); b.set_title("(b)", loc="left",
                                                           fontsize=9)
    fig.tight_layout()
    _guardar(fig, carpeta, "fig11_razon.png")


def fig_perfiles(carpeta):
    """Fig. 12: perfiles v(x) y P(x) para tres razones."""
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.3, 3.5))
    for i, razon in enumerate((0.8, 0.5, 0.3)):
        D1 = 0.05
        r = run_simulation({"D1": D1, "D2": razon * D1, "Q": 2e-3,
                            "rho": 1000.0, "P1": 2e5})
        p = r["perfil"]
        a.plot(p["x"], p["v"], color=PALETA[i], lw=1.8,
               label=f"D2/D1 = {razon}")
        b.plot(p["x"], p["P_analitica"] / 1000, color=PALETA[i], lw=1.8)
        b.plot(p["x"][::25], p["P_numerica"][::25] / 1000, "k.", ms=3)
    a.set_ylabel("v (m/s)"); b.set_ylabel("P (kPa)")
    for ax in (a, b):
        ax.set_xlabel("x (m)"); ax.grid(alpha=0.3)
        for x in (0.10, 0.20, 0.25, 0.40):
            ax.axvline(x, color=GRIS, lw=0.6, ls=":")
    a.legend(fontsize=7.5, frameon=False)
    a.set_title("(a)", loc="left", fontsize=9); b.set_title("(b)", loc="left",
                                                           fontsize=9)
    fig.tight_layout()
    _guardar(fig, carpeta, "fig12_perfiles.png")


def fig_mapas(carpeta):
    """Fig. 14: mapa de estados (Q, D2/D1) para tres presiones de entrada."""
    fig, ejes = plt.subplots(1, 3, figsize=(6.6, 3.0), sharey=True)
    cmap = ListedColormap(["#cfe8d5", "#f4c542", "#e6a1a1"])
    for ax, P1 in zip(ejes, (100.0, 150.0, 200.0)):
        Qs, Rs, cod, _ = ex.mapa_estados(P1)
        ax.pcolormesh(Qs, Rs, cod, cmap=cmap, vmin=0, vmax=2, shading="auto")
        ax.contour(Qs, Rs, cod, levels=[0.5, 1.5], colors="k", linewidths=0.8)
        ax.set_title(f"P1 = {P1:.0f} kPa", fontsize=9)
        ax.set_xlabel("Q (L/s)")
        ax.set_xticks([1, 2, 3, 4, 5])
    ejes[0].set_ylabel("D2 / D1")
    from matplotlib.patches import Patch
    fig.legend(handles=[Patch(fc="#cfe8d5", ec="k", label="válido"),
                        Patch(fc="#f4c542", ec="k", label="cavitación"),
                        Patch(fc="#e6a1a1", ec="k", label="no válido")],
               loc="lower center", ncol=3, frameon=False, fontsize=8,
               bbox_to_anchor=(0.5, -0.07))
    fig.tight_layout()
    _guardar(fig, carpeta, "fig14_mapas.png")


def fig_colapso(carpeta, base):
    """Fig. 15: dP/(0.5 rho v1^2) de las 1728 corridas y errores numericos."""
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.3, 3.4))
    razon = np.array([f["razon"] for f in base])
    coef = np.array([f["coef_dP"] for f in base])
    rr = np.linspace(0.28, 0.82, 100)
    a.plot(rr, rr ** -4 - 1, color=ROJO, lw=1.6, label="(D1/D2)⁴ − 1")
    a.plot(razon, coef, "k.", ms=3, label=f"{len(base)} corridas")
    a.set_yscale("log"); a.set_xlabel("D2 / D1")
    a.set_ylabel("ΔP / (½ρv1²)"); a.grid(alpha=0.3, which="both")
    a.legend(fontsize=7.5, frameon=False)
    a.set_title("(a)", loc="left", fontsize=9)
    err = np.array([f["error_dP_pct"] for f in base])
    b.hist(err, bins=30, color=AZUL, edgecolor="white")
    b.axvline(0.1, color=ROJO, ls="--", lw=1)
    b.text(0.1, b.get_ylim()[1] * 0.9, " criterio 0.1 %", color=ROJO,
           fontsize=8, ha="right")
    b.set_xlabel("error numérico en ΔP (%)"); b.set_ylabel("corridas")
    b.set_title("(b)", loc="left", fontsize=9)
    fig.tight_layout()
    _guardar(fig, carpeta, "fig15_colapso_error.png")


def fig_rho_p1(carpeta, esc):
    """Fig. 13: efecto de rho (E4) y de P1 (E5)."""
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.3, 3.4))
    f = esc["E4"]
    rho = [x["rho"] for x in f]
    a.plot(rho, [x["dP_Pa"] / 1000 for x in f], "o-", color=AZUL, ms=4,
           label="ΔP (kPa)")
    a.set_xlabel("ρ (kg/m³)"); a.set_ylabel("ΔP (kPa)", color=AZUL)
    a2 = a.twinx(); a2.spines["right"].set_visible(True)
    a2.plot(rho, [x["h_m"] for x in f], "s--", color=ROJO, ms=4)
    a2.set_ylabel("h (m)", color=ROJO); a2.set_ylim(0, 1.0)
    a.grid(alpha=0.3); a.set_title("(a)", loc="left", fontsize=9)
    g = esc["E5"]
    p1 = [x["P1_kPa"] for x in g]
    b.plot(p1, [x["P2_Pa"] / 1000 for x in g], "o-", color=ROJO, ms=4,
           label="P2")
    b.plot(p1, [x["dP_Pa"] / 1000 for x in g], "s--", color=AZUL, ms=4,
           label="ΔP")
    b.axhline(0, color="k", lw=0.8)
    b.set_xlabel("P1 (kPa)"); b.set_ylabel("presión (kPa)")
    b.grid(alpha=0.3); b.legend(fontsize=7.5, frameon=False)
    b.set_title("(b)", loc="left", fontsize=9)
    fig.tight_layout()
    _guardar(fig, carpeta, "fig13_rho_p1.png")


def generar(carpeta):
    esc = ex.escenarios()
    base = ex.base_factorial()
    fig_caudal(carpeta, esc)
    fig_razon(carpeta, esc)
    fig_perfiles(carpeta)
    fig_rho_p1(carpeta, esc)
    fig_mapas(carpeta)
    fig_colapso(carpeta, base)
