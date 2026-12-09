"""Simulador v2 - Campo electrico de cargas puntuales (2D), interactivo."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.widgets import Slider, Button
from Electricov1 import (K, R_MIN, UC, CASOS,
                                          campo_en_punto, campo_en_malla)

L = 2.0          # semilado del dominio [m]
N_MAX = 3        # numero maximo de cargas en la interfaz


# ---------- Validacion de datos (paso "Datos validos?") ----------
def validar_cargas(cargas, L=L):
    """Devuelve (ok, mensaje) tras revisar valores, dominio y solapes."""
    for i, (q, x, y) in enumerate(cargas, start=1):
        if not np.all(np.isfinite([q, x, y])):
            return False, f"Carga {i}: dato no numerico"
        if abs(x) > L or abs(y) > L:
            return False, f"Carga {i}: fuera del dominio"
    for i in range(len(cargas)):
        for j in range(i + 1, len(cargas)):
            d = np.hypot(cargas[i][1] - cargas[j][1],
                         cargas[i][2] - cargas[j][2])
            if d < 10 * R_MIN:
                return False, f"Cargas {i+1} y {j+1} coinciden"
    return True, "Datos validos"


# ---------- Dibujo del campo (se vuelve a llamar al mover un control) ----
def dibujar(ax, cargas, P, L=L, n=140):
    ax.clear()
    g = np.linspace(-L, L, n)
    X, Y = np.meshgrid(g, g)
    Ex, Ey = campo_en_malla(cargas, X, Y)
    logE = np.log10(np.hypot(Ex, Ey))
    ax.streamplot(X, Y, np.nan_to_num(Ex), np.nan_to_num(Ey),
                  color=np.nan_to_num(logE), cmap="viridis",
                  norm=plt.Normalize(2.5, 6.0), density=1.3,
                  linewidth=0.9, arrowsize=0.9)
    for q, xi, yi in cargas:
        if q != 0:
            ax.plot(xi, yi, "o", ms=11, mec="k",
                    color="#d62728" if q > 0 else "#1f77b4")
    Ex_p, Ey_p, E_p, _ = campo_en_punto(cargas, *P)
    ax.plot(*P, "kx", ms=10, mew=2)
    ax.annotate("P", P, xytext=(6, 6), textcoords="offset points")
    if np.isfinite(E_p) and E_p > 0:      # vector resultante en P
        ax.annotate("", xy=(P[0] + 0.5 * Ex_p / E_p, P[1] + 0.5 * Ey_p / E_p),
                    xytext=P, arrowprops=dict(arrowstyle="-|>", lw=2.2,
                                              color="k"))
    ax.set_xlim(-L, L); ax.set_ylim(-L, L); ax.set_aspect("equal")
    ax.set_xlabel("x (m)"); ax.set_ylabel("y (m)")


# ---------- Interfaz con controles deslizantes ----------
def crear_interfaz(cargas0=CASOS["Caso C: tres cargas"], P0=(1.5, 1.0)):
    fig = plt.figure(figsize=(12, 7))
    ax = fig.add_axes([0.06, 0.09, 0.50, 0.86])
    cax = fig.add_axes([0.575, 0.09, 0.015, 0.86])
    sm = plt.cm.ScalarMappable(norm=plt.Normalize(2.5, 6.0), cmap="viridis")
    fig.colorbar(sm, cax=cax, label=r"$\log_{10}|E|$ (N/C)")
    sl, y0 = {}, 0.93
    def nuevo(nombre, vmin, vmax, v0, paso):
        nonlocal y0
        a = fig.add_axes([0.74, y0, 0.22, 0.025])
        sl[nombre] = Slider(a, nombre, vmin, vmax, valinit=v0, valstep=paso)
        y0 -= 0.045
    for i in range(N_MAX):
        q, x, y = cargas0[i] if i < len(cargas0) else (0.0, 0.0, 0.0)
        nuevo(f"q{i+1} (uC)", -10, 10, q / UC, 0.5)
        nuevo(f"x{i+1} (m)", -L, L, x, 0.05)
        nuevo(f"y{i+1} (m)", -L, L, y, 0.05)
        y0 -= 0.015
    nuevo("Px (m)", -L, L, P0[0], 0.05)
    nuevo("Py (m)", -L, L, P0[1], 0.05)
    texto = fig.text(0.62, 0.20, "", family="monospace", fontsize=10,
                     va="top")

    def actualizar(_=None):
        cargas = [(sl[f"q{i} (uC)"].val * UC, sl[f"x{i} (m)"].val,
                   sl[f"y{i} (m)"].val) for i in range(1, N_MAX + 1)]
        P = (sl["Px (m)"].val, sl["Py (m)"].val)
        ok, msg = validar_cargas(cargas)
        if ok:
            dibujar(ax, cargas, P)
            Ex, Ey, E, th = campo_en_punto(cargas, *P)
            texto.set_text(f"{msg}\nEx = {Ex:+.3e} N/C\nEy = {Ey:+.3e} N/C\n"
                           f"|E| = {E:.3e} N/C\ntheta = {th:+.1f} grados")
        else:
            texto.set_text(msg)
        fig.canvas.draw_idle()

    for s in sl.values():
        s.on_changed(actualizar)
    actualizar()
    return fig, sl, actualizar


if __name__ == "__main__":
    fig, sl, actualizar = crear_interfaz()
    plt.show()