"""Simulador v1 - Campo electrico de multiples cargas puntuales (2D)."""
import numpy as np
import matplotlib.pyplot as plt

K = 8.99e9      # constante de Coulomb [N*m^2/C^2]
R_MIN = 1e-3    # radio de exclusion alrededor de cada carga [m]
UC = 1e-6       # 1 microcoulomb en coulombs


# ---------- Nucleo de calculo (ecuaciones 4 a 8) ----------
def campo_en_punto(cargas, x, y):
    """Campo resultante en P(x, y). cargas = [(q, xi, yi), ...]"""
    Ex, Ey = 0.0, 0.0
    for q, xi, yi in cargas:
        dx, dy = x - xi, y - yi
        r = np.hypot(dx, dy)                   # ecuacion (4)
        if r < R_MIN:                          # punto sobre una carga
            return np.nan, np.nan, np.nan, np.nan
        Ex += K * q * dx / r**3                # ecuacion (5)
        Ey += K * q * dy / r**3                # ecuacion (6)
    E = np.hypot(Ex, Ey)                       # ecuacion (7)
    theta = np.degrees(np.arctan2(Ey, Ex))     # ecuacion (8)
    return Ex, Ey, E, theta


# ---------- Version vectorizada sobre una malla ----------
def campo_en_malla(cargas, X, Y):
    Ex, Ey = np.zeros_like(X), np.zeros_like(Y)
    for q, xi, yi in cargas:
        dx, dy = X - xi, Y - yi
        r = np.hypot(dx, dy)
        r[r < R_MIN] = np.nan
        Ex += K * q * dx / r**3
        Ey += K * q * dy / r**3
    return Ex, Ey


def potencial_en_malla(cargas, X, Y):          # ecuacion (10)
    V = np.zeros_like(X)
    for q, xi, yi in cargas:
        r = np.hypot(X - xi, Y - yi)
        r[r < R_MIN] = np.nan
        V += K * q / r
    return V


# ---------- Visualizacion ----------
def graficar(ax, cargas, titulo, L=2.0):
    g = np.linspace(-L, L, 300)
    X, Y = np.meshgrid(g, g)
    Ex, Ey = campo_en_malla(cargas, X, Y)
    logE = np.log10(np.hypot(Ex, Ey))
    ax.streamplot(X, Y, np.nan_to_num(Ex), np.nan_to_num(Ey),
                  color=np.nan_to_num(logE), cmap="viridis",
                  density=1.4, linewidth=0.9, arrowsize=0.9)
    gv = np.linspace(-L, L, 15) + 0.0137       # evita caer sobre una carga
    XV, YV = np.meshgrid(gv, gv)
    EXv, EYv = campo_en_malla(cargas, XV, YV)
    mod = np.hypot(EXv, EYv)
    ax.quiver(XV, YV, EXv / mod, EYv / mod, color="0.2", alpha=0.8,
              pivot="mid", scale=22, width=0.004)  # flechas unitarias
    for q, xi, yi in cargas:
        ax.plot(xi, yi, "o", ms=11, mec="k",
                color="#d62728" if q > 0 else "#1f77b4")
    ax.set_title(titulo)
    ax.set_xlim(-L, L); ax.set_ylim(-L, L); ax.set_aspect("equal")
    ax.set_xlabel("x (m)"); ax.set_ylabel("y (m)")


# ---------- Entrada de parametros: configuraciones de cargas ----------
CASOS = {
    "Caso A: dipolo": [(+2*UC, -0.5, 0.0), (-2*UC, 0.5, 0.0)],
    "Caso B: dos cargas iguales": [(+2*UC, -0.5, 0.0), (+2*UC, 0.5, 0.0)],
    "Caso C: tres cargas": [(+2*UC, -1.0, -0.5), (+2*UC, 1.0, -0.5),
                            (-4*UC, 0.0, 1.0)],
}

if __name__ == "__main__":
    fig, axs = plt.subplots(1, 3, figsize=(15, 5.6))
    for ax, (nombre, cargas) in zip(axs, CASOS.items()):
        graficar(ax, cargas, nombre)
        for P in [(0.0, 0.5), (1.5, 1.0)]:
            Ex, Ey, E, th = campo_en_punto(cargas, *P)
            print(f"{nombre} | P={P} | Ex={Ex:.4e} Ey={Ey:.4e} "
                  f"|E|={E:.4e} N/C  theta={th:.2f} deg")
    fig.legend(handles=[
        plt.Line2D([], [], marker="o", ls="", mec="k", color="#d62728",
                   label="Carga positiva"),
        plt.Line2D([], [], marker="o", ls="", mec="k", color="#1f77b4",
                   label="Carga negativa")], loc="lower center", ncol=2)
    plt.tight_layout(rect=(0, 0.1, 1, 1))
    plt.show()