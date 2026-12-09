"""Simulador v3 - Interfaz mejorada, estable y con componente didactico."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.widgets import Slider, RadioButtons, CheckButtons
from Electricov1 import (K, R_MIN, UC, CASOS, campo_en_punto,
                                          campo_en_malla, potencial_en_malla)
from Electricov2 import validar_cargas, L, N_MAX

COLORES = ["#d62728", "#2ca02c", "#9467bd"]       # un color por carga
NIVELES_V = np.array([-80, -40, -20, -10, -5, -2, 0,
                      2, 5, 10, 20, 40, 80]) * 1e3    # equipotenciales [V]
PRESETS = {"Caso A": CASOS["Caso A: dipolo"] + [(0.0, 0.0, 1.5)],
           "Caso B": CASOS["Caso B: dos cargas iguales"] + [(0.0, 0.0, 1.5)],
           "Caso C": CASOS["Caso C: tres cargas"]}


# ---------- Componente didactico: suma vectorial en el punto P ----------
def contribuciones(cargas, P):
    """Campo (Ex, Ey) que produce cada carga por separado en P."""
    return [campo_en_punto([c], *P)[:2] for c in cargas if c[0] != 0]


def dibujar_suma(ax, cargas, P):
    """Dibuja E1, E2, ... encadenados (cabeza con cola) y el resultante."""
    parciales = contribuciones(cargas, P)
    tot = sum(np.hypot(*e) for e in parciales)
    if tot == 0 or not np.isfinite(tot):
        return
    esc = 1.4 / tot                               # solo escala de dibujo
    x, y = P
    for i, (ex, ey) in enumerate(parciales):
        ax.annotate("", xy=(x + esc * ex, y + esc * ey), xytext=(x, y),
                    arrowprops=dict(arrowstyle="-|>", lw=2, color=COLORES[i]))
        x, y = x + esc * ex, y + esc * ey
    ax.annotate("", xy=(x, y), xytext=P,
                arrowprops=dict(arrowstyle="-|>", lw=2.6, color="k"))


# ---------- Dibujo por capas (se activan con casillas) ----------
def dibujar(ax, cargas, P, capas, L=L, n=140):
    ax.clear()
    g = np.linspace(-L, L, n)
    X, Y = np.meshgrid(g, g)
    Ex, Ey = campo_en_malla(cargas, X, Y)
    if capas["Lineas de campo"]:
        logE = np.log10(np.hypot(Ex, Ey))
        ax.streamplot(X, Y, np.nan_to_num(Ex), np.nan_to_num(Ey),
                      color=np.nan_to_num(logE), cmap="viridis",
                      norm=plt.Normalize(2.5, 6.0), density=1.2,
                      linewidth=0.8, arrowsize=0.8)
    if capas["Equipotenciales"]:
        V = np.ma.masked_invalid(potencial_en_malla(cargas, X, Y))
        ax.contour(X, Y, V, levels=NIVELES_V, cmap="coolwarm",
                   linewidths=1.0, linestyles="solid")
    if capas["Vectores"]:
        gv = np.linspace(-L, L, 15) + 0.0137
        XV, YV = np.meshgrid(gv, gv)
        EX, EY = campo_en_malla(cargas, XV, YV)
        m = np.hypot(EX, EY)
        ax.quiver(XV, YV, EX / m, EY / m, color="0.2", alpha=0.7,
                  pivot="mid", scale=22, width=0.004)
    for q, xi, yi in cargas:
        if q != 0:
            ax.plot(xi, yi, "o", ms=11, mec="k",
                    color="#d62728" if q > 0 else "#1f77b4", zorder=5)
    ax.plot(*P, "kx", ms=10, mew=2, zorder=6)
    ax.annotate("P", P, xytext=(6, 6), textcoords="offset points")
    if capas["Suma en P"]:
        dibujar_suma(ax, cargas, P)
    ax.set_xlim(-L, L); ax.set_ylim(-L, L); ax.set_aspect("equal")
    ax.set_xlabel("x (m)"); ax.set_ylabel("y (m)")


# ---------- Interfaz ----------
def crear_interfaz(P0=(1.5, 1.0)):
    fig = plt.figure(figsize=(13, 7.5))
    ax = fig.add_axes([0.05, 0.09, 0.47, 0.86])
    sm = plt.cm.ScalarMappable(norm=plt.Normalize(2.5, 6.0), cmap="viridis")
    fig.colorbar(sm, cax=fig.add_axes([0.54, 0.09, 0.012, 0.86]),
                 label=r"$\log_{10}|E|$ (N/C)")
    sl, y0, base = {}, 0.93, PRESETS["Caso C"]
    def nuevo(nombre, vmin, vmax, v0, paso):
        nonlocal y0
        a = fig.add_axes([0.81, y0, 0.15, 0.025])
        sl[nombre] = Slider(a, nombre, vmin, vmax, valinit=v0, valstep=paso)
        y0 -= 0.045
    for i in range(N_MAX):
        q, x, y = base[i]
        nuevo(f"q{i+1} (uC)", -10, 10, q / UC, 0.5)
        nuevo(f"x{i+1} (m)", -L, L, x, 0.05)
        nuevo(f"y{i+1} (m)", -L, L, y, 0.05)
        y0 -= 0.015
    nuevo("Px (m)", -L, L, P0[0], 0.05)
    nuevo("Py (m)", -L, L, P0[1], 0.05)
    rb = RadioButtons(fig.add_axes([0.60, 0.80, 0.10, 0.12]),
                      list(PRESETS), active=2)
    nombres = ["Lineas de campo", "Vectores", "Equipotenciales", "Suma en P"]
    cb = CheckButtons(fig.add_axes([0.60, 0.60, 0.15, 0.16]), nombres,
                      [True, True, False, True])
    texto = fig.text(0.60, 0.52, "", family="monospace", fontsize=9, va="top")
    bloqueo = [False]

    def actualizar(_=None):
        if bloqueo[0]:
            return
        cargas = [(sl[f"q{i} (uC)"].val * UC, sl[f"x{i} (m)"].val,
                   sl[f"y{i} (m)"].val) for i in range(1, N_MAX + 1)]
        P = (sl["Px (m)"].val, sl["Py (m)"].val)
        ok, msg = validar_cargas(cargas)
        if not ok:
            texto.set_text(msg); fig.canvas.draw_idle(); return
        Ex, Ey, E, th = campo_en_punto(cargas, *P)
        if np.isnan(E):
            texto.set_text("P coincide con una carga"); fig.canvas.draw_idle()
            return
        try:
            dibujar(ax, cargas, P, dict(zip(nombres, cb.get_status())))
        except Exception as err:                   # la interfaz no se cae
            texto.set_text(f"Error al dibujar: {err}")
            return
        lin = [f"{msg}", "", "Suma vectorial en P (N/C):"]
        for i, (ex, ey) in enumerate(contribuciones(cargas, P), start=1):
            lin.append(f"E{i} = ({ex:+.2e}, {ey:+.2e})")
        lin += [f"E  = ({Ex:+.2e}, {Ey:+.2e})",
                f"|E| = {E:.3e}   theta = {th:+.1f} deg"]
        texto.set_text("\n".join(lin))
        fig.canvas.draw_idle()

    def cambiar_preset(nombre):
        bloqueo[0] = True
        for i, (q, x, y) in enumerate(PRESETS[nombre], start=1):
            sl[f"q{i} (uC)"].set_val(q / UC)
            sl[f"x{i} (m)"].set_val(x); sl[f"y{i} (m)"].set_val(y)
        bloqueo[0] = False
        actualizar()

    for s in sl.values():
        s.on_changed(actualizar)
    rb.on_clicked(cambiar_preset)
    cb.on_clicked(actualizar)
    actualizar()
    return fig, sl, rb, cb, actualizar


if __name__ == "__main__":
    interfaz = crear_interfaz()
    plt.show()