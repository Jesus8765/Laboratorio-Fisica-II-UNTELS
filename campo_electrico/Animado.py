"""Simulador animado - Las cargas se mueven solas y el campo se recalcula.

Uso:  python simulador_campo_electrico_animado.py          (ventana en vivo)
      python simulador_campo_electrico_animado.py --gif    (guarda un GIF)
Requiere simulador_campo_electrico_v1.py y _v2.py en la misma carpeta.
"""
import sys
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
from Electricov1 import UC, campo_en_punto
from Electricov2 import validar_cargas, dibujar, L

N_FRAMES = 120            # cuadros por vuelta completa
P = (-0.9, -0.9)         # punto de observacion fijo [m]


def posiciones(t):
    """Movimiento automatico de las tres cargas (t en radianes)."""
    return [(+3 * UC, 1.0 * np.cos(t), 1.0 * np.sin(t)),         # orbita
            (-3 * UC, 1.5 * np.cos(-t), 1.5 * np.sin(-t)),       # contraria
            (+2 * UC, 0.0, 0.5 * np.sin(2 * t))]                 # oscila en y


# |E| en P durante toda la vuelta (se calcula una vez para la grafica)
T = np.linspace(0, 2 * np.pi, N_FRAMES, endpoint=False)
E_P = np.array([campo_en_punto(posiciones(t), *P)[2] for t in T])

fig = plt.figure(figsize=(11, 5.2))
ax = fig.add_axes([0.05, 0.10, 0.47, 0.84])
ax2 = fig.add_axes([0.68, 0.14, 0.28, 0.74])
sm = plt.cm.ScalarMappable(norm=plt.Normalize(2.5, 6.0), cmap="viridis")
fig.colorbar(sm, cax=fig.add_axes([0.535, 0.10, 0.01, 0.84]),
             label=r"$\log_{10}|E|$ (N/C)")
ax2.plot(T, E_P / 1e3, color="tab:blue", lw=1.5)
ax2.set_xlim(0, 2 * np.pi); ax2.set_ylim(0, 1.1 * E_P.max() / 1e3)
ax2.set_xlabel("Posicion en la vuelta (rad)")
ax2.set_ylabel("|E| en P (kN/C)"); ax2.set_title("Campo en el punto P")
ax2.grid(alpha=0.3)
punto, = ax2.plot([], [], "o", color="tab:red")
tray = np.linspace(0, 2 * np.pi, 200)


def actualizar(k):
    t = T[k]
    cargas = posiciones(t)
    ok, msg = validar_cargas(cargas)
    if ok:
        dibujar(ax, cargas, P, n=100)
        ax.plot(np.cos(tray), np.sin(tray), ":", color="0.5", lw=0.8)
        ax.plot(1.5 * np.cos(tray), 1.5 * np.sin(tray), ":", color="0.5",
                lw=0.8)
        Ex, Ey, E, th = campo_en_punto(cargas, *P)
        ax.set_title(f"|E| en P = {E:.3e} N/C   theta = {th:+.0f} grados")
    punto.set_data([t], [E_P[k] / 1e3])
    return []


anim = FuncAnimation(fig, actualizar, frames=N_FRAMES, interval=70,
                     blit=False, repeat=True)

if __name__ == "__main__":
    if "--gif" in sys.argv:
        anim.save("campo_electrico_animado.gif", writer=PillowWriter(fps=15),
                  dpi=70)
        print("GIF guardado: campo_electrico_animado.gif")
    else:
        plt.show()