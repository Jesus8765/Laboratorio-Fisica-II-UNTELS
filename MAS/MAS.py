"""Simulador del MAS masa-resorte (Física II - UNTELS).

Modelo: m x'' + k x = 0  ->  x'' + w^2 x = 0,  w = sqrt(k/m),  x(0) = x0,  x'(0) = v0.
Solución exacta: x(t) = x0 cos(wt) + (v0/w) sin(wt) = A cos(wt + phi),
con A = sqrt(x0^2 + (v0/w)^2) y phi = atan2(-v0/w, x0).
Energía mecánica: E = 1/2 k x0^2 + 1/2 m v0^2 = 1/2 k A^2 (constante).

Requisitos: Python 3.9+, numpy, matplotlib y customtkinter (tkinter viene con Python).
Instalación:  pip install numpy matplotlib customtkinter

MANUAL BREVE DE USUARIO
-----------------------
1. Sistema e integración: escriba m (kg), k (N/m), dt (s) y el tiempo total (s).
   Se admite coma o punto decimal. En la cabecera se muestran w, f, T y el producto w*dt
   (para una buena resolución use w*dt < 0.1; el esquema es inestable si w*dt >= 2).
2. Escenarios: marque "Usar" y escriba x0 (m) y v0 (m/s) de hasta 4 escenarios.
   "Escenario de análisis" elige el escenario de las figuras 3, 4 y 5, de la
   pestaña de validación y de la animación.
3. Previsualizar: elija la figura en la lista (o pulse Actualizar / Enter).
   La barra de Matplotlib permite ampliar, desplazar y guardar la vista.
4. Animar: abre una ventana con el bloque oscilando, x(t) y el punto en el espacio de
   fases. Los botones permiten pausar, reiniciar y cambiar la velocidad.
5. Tablas: "Resultados" muestra A, fase, energías, v_max, a_max y el período
   teórico frente al numérico. "Validación" compara Euler, Euler-Cromer y RK4 con la
   solución exacta (RMSE, error máximo relativo a A y deriva de la energía).
6. Guardar: marque las figuras (y las tablas CSV), fije los dpi (50-600) y pulse
   "Guardar seleccionados...". Se pide la carpeta y se confirma antes de sobrescribir.

Validación incorporada: (i) solución analítica, (ii) tres métodos numéricos,
(iii) conservación de la energía, (iv) convergencia al reducir dt (pendientes de
orden), (v) isocronismo (período independiente de la amplitud).

Los círculos de la cabecera cambian el tema visual (los mismos del menú principal).
Las figuras guardadas conservan fondo blanco, adecuado para el informe impreso.
"""

import csv
import os

import matplotlib
import matplotlib.style
import numpy as np
from matplotlib.animation import FuncAnimation
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

try:  # El núcleo numérico y las figuras funcionan aun sin tkinter (p. ej. en pruebas)
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from tkinter import font as tkfont
    import customtkinter as ctk
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
except ImportError:  # pragma: no cover
    tk = None

# Configuración global de estilo y tipografía para los gráficos de Matplotlib
matplotlib.style.use("seaborn-v0_8-whitegrid")
matplotlib.rcParams.update({"axes.titleweight": "bold", "axes.titlesize": 11, "legend.fontsize": 8})

# ============================ CONSTANTES Y UTILIDADES ============================
COL = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728"]  # Paleta de colores por escenario
DEFECTO = [(0.05, 0.0), (0.0, 1.0), (0.03, 0.8), (0.04, -0.8)]  # Condiciones iniciales (x0 [m], v0 [m/s])
MAX_PASOS = 200_000  # Límite de pasos de integración (evita bloqueos y alto consumo de memoria)
PASOS_POR_T = (50, 100, 200, 400, 800, 1600)  # Pasos por período usados en el estudio de convergencia
METODOS = {"euler": "Euler explícito", "cromer": "Euler-Cromer", "rk4": "Runge-Kutta 4"}
COL_MET = {"euler": "#d62728", "cromer": "#ff7f0e", "rk4": "#2ca02c"}  # Color por método numérico

# Convierte texto a flotante admitiendo coma o punto decimal
num = lambda txt: float(txt.replace(",", "."))
# Genera la etiqueta descriptiva de un escenario para leyendas
etiqueta = lambda n, x0, v0: f"Escenario {n} (x0={x0:g}m, v0={v0:g}m/s)"


# ============================ MÉTODOS NUMÉRICOS ============================
# Cada método avanza un paso h el estado (x, v) de x'' = -w2 x, con w2 = k/m.
def _euler(x, v, w2, h):
    """Euler explícito: usa x_n y v_n en ambas ecuaciones (la energía crece, orden 1)."""
    return x + v * h, v - w2 * x * h


def _cromer(x, v, w2, h):
    """Euler-Cromer (semi-implícito): actualiza v y usa v_{n+1} para x_{n+1} (simpléctico, orden 1)."""
    v = v - w2 * x * h
    return x + v * h, v


def _rk4(x, v, w2, h):
    """Runge-Kutta de 4.º orden para y = (x, v), y' = (v, -w2 x) (error global O(h^4))."""
    k1x, k1v = v, -w2 * x
    k2x, k2v = v + 0.5 * h * k1v, -w2 * (x + 0.5 * h * k1x)
    k3x, k3v = v + 0.5 * h * k2v, -w2 * (x + 0.5 * h * k2x)
    k4x, k4v = v + h * k3v, -w2 * (x + h * k3x)
    return (x + h / 6 * (k1x + 2 * k2x + 2 * k3x + k4x),
            v + h / 6 * (k1v + 2 * k2v + 2 * k3v + k4v))


PASO = {"euler": _euler, "cromer": _cromer, "rk4": _rk4}


def integrar(metodo, w2, x0, v0, dt, n):
    """Integra n pasos de tamaño dt y devuelve los arreglos x[0..n], v[0..n]."""
    paso = PASO[metodo]
    x, v = np.empty(n + 1), np.empty(n + 1)
    x[0], v[0] = xi, vi = x0, v0
    for i in range(n):
        xi, vi = paso(xi, vi, w2, dt)
        x[i + 1], v[i + 1] = xi, vi
    return x, v


def cruces_ascendentes(t, x, dt):
    """Instantes en que x cruza el cero con pendiente positiva (interpolación lineal)."""
    i = np.where((x[:-1] < 0) & (x[1:] >= 0))[0]
    return t[i] - x[i] * dt / (x[i + 1] - x[i])


# ============================ FÍSICA ============================
class Sistema:
    """Modelo físico de un oscilador armónico simple (masa-resorte sin amortiguamiento)."""

    def __init__(self, m, k, dt, t_max):
        """Calcula frecuencia angular (w), frecuencia (f) y período natural (T) a partir de m y k."""
        self.m, self.k, self.dt, self.t_max = m, k, dt, t_max
        self.w = np.sqrt(k / m)
        self.T = 2 * np.pi / self.w
        self.f = 1 / self.T

    # --- Magnitudes derivadas de las condiciones iniciales ---
    def amp(self, x0, v0):
        """Amplitud de oscilación A = sqrt(x0^2 + (v0/w)^2)."""
        return float(np.hypot(x0, v0 / self.w))

    def fase(self, x0, v0):
        """Constante de fase phi (rad) de x(t) = A cos(wt + phi): phi = atan2(-v0/w, x0)."""
        return float(np.arctan2(-v0 / self.w, x0))

    def energia(self, x0, v0):
        """Energía mecánica total E = 1/2 k x0^2 + 1/2 m v0^2 (J)."""
        return 0.5 * self.k * x0**2 + 0.5 * self.m * v0**2

    # --- Solución exacta ---
    def analitica(self, x0, v0, t):
        """Evalúa posición x(t) y velocidad v(t) exactas en el arreglo de tiempos t."""
        c, s = np.cos(self.w * t), np.sin(self.w * t)
        return x0 * c + v0 / self.w * s, -x0 * self.w * s + v0 * c

    # --- Solución numérica ---
    def numerica(self, metodo, x0, v0, t_fin=None, dt=None):
        """Integra con `metodo` hasta t_fin (por defecto t_max). Devuelve t, x, v."""
        dt = dt or self.dt
        n = max(1, int(round((t_fin or self.t_max) / dt)))
        x, v = integrar(metodo, self.k / self.m, x0, v0, dt, n)
        return np.arange(n + 1) * dt, x, v

    def periodo(self, x0, v0, metodo="cromer"):
        """Período medido numéricamente (cruces ascendentes por cero), ventana >= 6 períodos."""
        t, x, _ = self.numerica(metodo, x0, v0, max(self.t_max, 6 * self.T))
        c = cruces_ascendentes(t, x, self.dt)
        return float(np.mean(np.diff(c))) if len(c) >= 2 else float("nan")

    # --- Validación ---
    def simular_todos(self, x0, v0):
        """Solución exacta y de los tres métodos en [0, t_max]. Devuelve t, xe, ve, {método: (x, v)}."""
        num_ = {m: self.numerica(m, x0, v0) for m in METODOS}
        t = num_["rk4"][0]
        xe, ve = self.analitica(x0, v0, t)
        return t, xe, ve, {m: (d[1], d[2]) for m, d in num_.items()}

    def validar(self, x0, v0, datos=None):
        """Métricas por método frente a la solución exacta: RMSE, error máximo, error relativo
        máximo (% de A), deriva máxima de la energía (% de E0) y error del período (%)."""
        t, xe, _, num_ = datos or self.simular_todos(x0, v0)
        A, E0 = self.amp(x0, v0), self.energia(x0, v0)
        res = {}
        for met, (x, v) in num_.items():
            err = np.abs(x - xe)
            E = 0.5 * self.m * v**2 + 0.5 * self.k * x**2
            Tn = self.periodo(x0, v0, met)
            res[met] = dict(
                rmse=float(np.sqrt(np.mean(err**2))), emax=float(err.max()),
                erel=float(err.max() / A * 100) if A else float("nan"),
                deriva=float(np.abs(E - E0).max() / E0 * 100) if E0 else float("nan"),
                T_num=Tn, err_T=abs(Tn - self.T) / self.T * 100)
        return res

    def convergencia(self, x0, v0):
        """Error máximo (% de A) sobre 5 períodos al refinar dt = T/p. Devuelve dt, errores y pendientes
        de orden (ajuste log-log con los tres pasos más finos)."""
        A = self.amp(x0, v0) or 1.0
        dts = np.array([self.T / p for p in PASOS_POR_T])
        err = {m: [] for m in METODOS}
        for p, dt in zip(PASOS_POR_T, dts):
            t = np.arange(5 * p + 1) * dt
            xe = self.analitica(x0, v0, t)[0]
            for m in METODOS:
                x, _ = integrar(m, self.k / self.m, x0, v0, dt, 5 * p)
                err[m].append(np.abs(x - xe).max() / A * 100)
        err = {m: np.array(e) for m, e in err.items()}
        # Pendiente de orden: ajuste log-log con los 3 pasos más finos (régimen asintótico)
        pend = {m: float(np.polyfit(np.log(dts[-3:]), np.log(np.maximum(e[-3:], 1e-300)), 1)[0])
                for m, e in err.items()}
        return dts, err, pend


# ============================ TABLAS Y CSV ============================
CAB_RES = ["Escenario", "x0 (m)", "v0 (m/s)", "A (cm)", "phi (°)", "E (mJ)", "U0 (mJ)", "K0 (mJ)",
           "v_max (m/s)", "a_max (m/s²)", "T teórico (s)", "T numérico (s)", "Error T (%)"]
COLS_TABLA = [0, 1, 2, 3, 4, 5, 8, 9, 11, 12]  # Columnas de CAB_RES que muestra la tabla de la interfaz
CAB_VAL = ["Método", "dt (s)", "RMSE x (m)", "Error máx (m)", "Error rel. máx (% de A)",
           "Deriva máx de E (%)", "T numérico (s)", "Error T (%)"]


def tabla_resultados(s, esc):
    """Filas numéricas (una por escenario activo) con las magnitudes del movimiento."""
    filas = []
    for n, x0, v0, _ in esc:
        A, Tn = s.amp(x0, v0), s.periodo(x0, v0)
        filas.append([n, x0, v0, A * 100, np.degrees(s.fase(x0, v0)), s.energia(x0, v0) * 1e3,
                      0.5 * s.k * x0**2 * 1e3, 0.5 * s.m * v0**2 * 1e3, s.w * A, s.w**2 * A,
                      s.T, Tn, abs(Tn - s.T) / s.T * 100])
    return filas


def filas_validacion(s, val):
    """Convierte el diccionario de `Sistema.validar` en filas de tabla."""
    return [[METODOS[m], s.dt, r["rmse"], r["emax"], r["erel"], r["deriva"], r["T_num"], r["err_T"]]
            for m, r in val.items()]


def guardar_csv(ruta, cabecera, filas):
    """Escribe un CSV (UTF-8 con BOM para que Excel respete tildes y símbolos)."""
    with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(cabecera)
        w.writerows(filas)


def csv_validacion(s, esc):
    """Cabecera y filas de validación para todos los escenarios activos (formato largo)."""
    filas = []
    for n, x0, v0, _ in esc:
        filas += [[n, x0, v0] + f for f in filas_validacion(s, s.validar(x0, v0))]
    return ["Escenario", "x0 (m)", "v0 (m/s)"] + CAB_VAL, filas


def csv_convergencia(s, esc):
    """Cabecera y filas del estudio de convergencia para todos los escenarios activos."""
    filas = []
    for n, x0, v0, _ in esc:
        dts, err, pend = s.convergencia(x0, v0)
        for j, dt in enumerate(dts):
            filas.append([n, x0, v0, PASOS_POR_T[j], dt] + [err[m][j] for m in METODOS])
        filas.append([n, x0, v0, "pendiente", ""] + [pend[m] for m in METODOS])
    return ["Escenario", "x0 (m)", "v0 (m/s)", "Pasos por T", "dt (s)"] + \
           [f"Error máx {METODOS[m]} (% de A)" for m in METODOS], filas


# ============================ FIGURAS (dibujan sobre un Figure ya creado) ============================
def f_cinematica(fig, s, esc, _):
    """Dibuja x(t) para los escenarios activos y compara los períodos medidos frente al teórico."""
    a, b = fig.subplots(1, 2, gridspec_kw={"width_ratios": [1.4, 1]})
    tf = np.linspace(0, s.t_max, 2000)
    Amax = max(s.amp(x0, v0) for _, x0, v0, _ in esc) * 100 or 1

    # Panel izquierdo: curvas temporales x(t) en cm y marca del período teórico T
    for n, x0, v0, c in esc:
        a.plot(tf, s.analitica(x0, v0, tf)[0] * 100, color=c, lw=2, label=etiqueta(n, x0, v0))
    a.axvline(s.T, color="gray", ls="--", lw=1.8, label=f"T = {s.T:.4f} s")
    a.set(xlabel="Tiempo t (s)", ylabel="Posición x (cm)", ylim=(-1.15 * Amax, 2.0 * Amax),
          title="Cinemática temporal x(t)\nVerificación del isocronismo")
    a.legend(loc="upper right")

    # Panel derecho: período numérico (Euler-Cromer) por escenario frente al período teórico
    for j, (n, x0, v0, c) in enumerate(esc):
        Tn = s.periodo(x0, v0)
        b.bar(f"E{n}", Tn, color=c, alpha=0.85, width=0.45)
        b.text(j, Tn * 1.02, f"A={s.amp(x0, v0) * 100:.2f}cm\nT={Tn:.4f}s", ha="center", fontsize=8,
               fontweight="bold")
    b.axhline(s.T, color="gray", ls="--", lw=1.5, label=f"T teórico = {s.T:.4f} s")
    b.set(xlabel="Escenario experimental", ylabel="Período T (s)", ylim=(0, 1.45 * s.T),
          title="Independencia del período T\nrespecto a la amplitud A")
    b.legend(loc="upper right")


def f_fases(fig, s, esc, _):
    """Dibuja las trayectorias cerradas en el espacio de fases (x, v) durante un período T."""
    ax = fig.subplots()
    vmax = max(s.amp(x0, v0) for _, x0, v0, _ in esc) * s.w or 1
    for n, x0, v0, c in esc:
        x, v = s.analitica(x0, v0, np.linspace(0, s.T, 600))
        ax.plot(x * 100, v, color=c, lw=2, label=etiqueta(n, x0, v0))
        ax.plot(x0 * 100, v0, "o", color=c, ms=7)  # Punto inicial (t = 0)
    ax.axhline(0, color="k", lw=0.8, alpha=0.6)
    ax.axvline(0, color="k", lw=0.8, alpha=0.6)
    ax.set(xlabel="Posición x (cm)", ylabel="Velocidad v (m/s)", ylim=(-1.15 * vmax, 1.7 * vmax),
           title="Órbitas elípticas en el espacio de fases (x, v)")
    ax.legend(loc="upper right")


def f_energia(fig, s, _, ene):
    """Dibuja energía potencial elástica U(t), cinética K(t) y total E(t) para un escenario."""
    n, x0, v0 = ene
    ax = fig.subplots()
    tf = np.linspace(0, s.t_max, 3000)
    x, v = s.analitica(x0, v0, tf)
    U, K = 0.5 * s.k * x**2 * 1e3, 0.5 * s.m * v**2 * 1e3  # Conversión de Joules a milijoules (mJ)
    E = s.energia(x0, v0) * 1e3
    for y, kw in [(U, dict(lw=2.2, color=COL[0], label="Energía potencial elástica U(t)")),
                  (K, dict(lw=2.2, color=COL[1], label="Energía cinética K(t)")),
                  (U + K, dict(lw=2.4, color=COL[2], ls="--", label="Energía mecánica total E(t)"))]:
        ax.plot(tf, y, **kw)
    ax.axhline(E / 2, color="gray", ls=":", lw=1.5, label="E/2 (valor medio de U y de K)")
    ax.set(xlabel="Tiempo t (s)", ylabel="Energía (mJ)", ylim=(0, 1.35 * E or 1),
           title=f"Conservación y conversión de energía (Escenario {n}, E = {E:.2f} mJ)")
    ax.legend(loc="upper right", ncol=2)


def f_validacion(fig, s, _, ene):
    """Compara Euler, Euler-Cromer y RK4 con la solución exacta: error, energía y espacio de fases."""
    n, x0, v0 = ene
    a, b, c = fig.subplots(1, 3)
    datos = s.simular_todos(x0, v0)
    t, xe, ve, numer = datos
    A, E0 = s.amp(x0, v0), s.energia(x0, v0)
    for met, (x, v) in numer.items():
        lab = METODOS[met]
        a.semilogy(t, np.maximum(np.abs(x - xe) / (A or 1) * 100, 1e-12), color=COL_MET[met], lw=1.8, label=lab)
        b.plot(t, (0.5 * s.m * v**2 + 0.5 * s.k * x**2) / (E0 or 1), color=COL_MET[met], lw=1.8, label=lab)
        c.plot(x * 100, v, color=COL_MET[met], lw=1.4, label=lab)
    xx, vv = s.analitica(x0, v0, np.linspace(0, s.T, 400))
    c.plot(xx * 100, vv, "k--", lw=1.2, label="Solución exacta")
    b.axhline(1, color="k", ls="--", lw=1)
    a.set(xlabel="Tiempo t (s)", ylabel="Error |x_num − x_exacta| (% de A)",
          title="Error en la posición", ylim=(1e-10, None))
    b.set(xlabel="Tiempo t (s)", ylabel=r"$E(t)\,/\,E_0$", title="Conservación de la energía")
    c.set(xlabel="Posición x (cm)", ylabel="Velocidad v (m/s)", title="Espacio de fases por método")
    for ax in (a, b, c):
        ax.legend(loc="best")
    fig.suptitle(f"Validación numérica frente a la solución analítica (Escenario {n}, "
                 f"Δt = {s.dt:g} s, ω·Δt = {s.w * s.dt:.3f})", fontsize=11, fontweight="bold")


def f_convergencia(fig, s, _, ene):
    """Error máximo frente a Δt en escala log-log y pendientes de orden de cada método."""
    n, x0, v0 = ene
    ax = fig.subplots()
    if s.amp(x0, v0) == 0:
        ax.text(0.5, 0.5, "Amplitud nula: no hay error que medir.", ha="center", transform=ax.transAxes)
        return
    dts, err, pend = s.convergencia(x0, v0)
    for met in METODOS:
        ax.loglog(dts, err[met], "o-", color=COL_MET[met], lw=1.8,
                  label=f"{METODOS[met]} (pendiente {pend[met]:.2f})")
    ax.loglog(dts, err["cromer"][0] * (dts / dts[0]), "k:", lw=1, label=r"Referencia $O(\Delta t)$")
    ax.loglog(dts, err["rk4"][0] * (dts / dts[0]) ** 4, "k-.", lw=1, label=r"Referencia $O(\Delta t^4)$")
    ax.set(xlabel="Paso Δt (s)", ylabel="Error máximo en 5 períodos (% de A)",
           title=f"Convergencia numérica (Escenario {n})")
    ax.legend(loc="lower right")


def f_animacion(fig, s, ene, fps=25):
    """Prepara la animación del escenario `ene` sobre `fig`. Devuelve (FuncAnimation, estado).
    `estado` = {"t": tiempo actual (s), "factor": velocidad respecto al tiempo real}."""
    n, x0, v0 = ene
    A = s.amp(x0, v0) * 100 or 1.0  # amplitud en cm
    tf = max(s.t_max, 2 * s.T)
    t = np.linspace(0, tf, 2000)
    xc, vc = s.analitica(x0, v0, t)
    xc = xc * 100
    gs = fig.add_gridspec(2, 2, height_ratios=[1, 1.6])
    a0, a1, a2 = fig.add_subplot(gs[0, :]), fig.add_subplot(gs[1, 0]), fig.add_subplot(gs[1, 1])

    # Esquema del sistema: pared, resorte (zigzag), bloque y posición de equilibrio
    pared, ancho = -2.6 * A, 0.5 * A
    a0.set(xlim=(pared - 0.3 * A, 1.7 * A), ylim=(-0.7 * A, 0.7 * A), yticks=[], xlabel="x (cm)",
           title=f"Escenario {n}: bloque y resorte (x = 0 es el equilibrio)")
    a0.axvline(0, color="gray", ls="--", lw=1)
    a0.axvline(-A, color="gray", ls=":", lw=1)
    a0.axvline(A, color="gray", ls=":", lw=1)
    a0.plot([pared, pared], [-0.5 * A, 0.5 * A], "k", lw=5)
    a0.plot([pared, 1.7 * A], [-0.25 * A, -0.25 * A], "k", lw=1.5)
    bloque = Rectangle((xc[0] - ancho / 2, -0.25 * A), ancho, 0.5 * A, fc=COL[0], ec="k", zorder=3)
    a0.add_patch(bloque)
    resorte, = a0.plot([], [], color="#555", lw=1.8)
    texto = a0.text(0.085, 0.95, "", transform=a0.transAxes, fontsize=9, va="top", family="monospace")
    ys = 0.18 * A * (-1.0) ** np.arange(24)
    ys[0] = ys[-1] = 0.0

    # x(t) con cursor
    a1.plot(t, xc, color=COL[0], lw=1.5, alpha=0.6)
    punto_t, = a1.plot([], [], "o", color=COL[3], ms=8)
    a1.set(xlabel="Tiempo t (s)", ylabel="x (cm)", ylim=(-1.2 * A, 1.2 * A), title="x(t)")
    # Órbita en el espacio de fases con punto móvil
    a2.plot(xc, vc, color=COL[0], lw=1.5, alpha=0.6)
    punto_f, = a2.plot([], [], "o", color=COL[3], ms=8)
    a2.set(xlabel="x (cm)", ylabel="v (m/s)", title="Espacio de fases (x, v)")

    estado = {"t": 0.0, "factor": 0.25}

    def actualizar(_):
        """Avanza el reloj de la simulación y redibuja bloque, resorte, cursores y texto."""
        estado["t"] = (estado["t"] + estado["factor"] / fps) % tf
        x, v = s.analitica(x0, v0, np.array([estado["t"]]))
        x_cm, v_ = float(x[0] * 100), float(v[0])
        bloque.set_x(x_cm - ancho / 2)
        resorte.set_data(np.linspace(pared, x_cm - ancho / 2, len(ys)), ys)
        punto_t.set_data([estado["t"]], [x_cm])
        punto_f.set_data([x_cm], [v_])
        texto.set_text(f"t = {estado['t']:.3f} s   x = {x_cm:+.2f} cm\n"
                       f"v = {v_:+.3f} m/s   a = {-s.w**2 * x_cm / 100:+.2f} m/s²")
        return bloque, resorte, punto_t, punto_f, texto

    anim = FuncAnimation(fig, actualizar, interval=1000 / fps, blit=False, cache_frame_data=False)
    return anim, estado


# Registro centralizado de figuras: clave -> (título visible, nombre de archivo, tamaño en pulgadas, función)
GRAFICOS = {
    "cin": ("Figura 1: Cinemática e isocronismo", "fig1_cinematica_isocronismo.png", (13, 5), f_cinematica),
    "fas": ("Figura 2: Espacio de fases", "fig2_espacio_fases.png", (7.5, 5), f_fases),
    "ene": ("Figura 3: Energía", "fig3_energia.png", (8.5, 4.4), f_energia),
    "val": ("Figura 4: Validación numérica", "fig4_validacion_numerica.png", (14, 4.8), f_validacion),
    "con": ("Figura 5: Convergencia", "fig5_convergencia.png", (7.5, 5), f_convergencia),
}
CON_ESCENARIO_ANALISIS = {"ene", "val", "con"}  # Figuras que usan un único escenario


# ============================ TEMA VISUAL (igual que menu_principal.py) ============================
TEMAS = {
    "Noche Azul UNTELS": dict(
        fondo="#0D1626", sidebar="#0B0E14", card="#13203A", hover="#18294A",
        borde="#22314F", acento="#38BDF8", acento_hover="#7DD3FC"),
    "Obsidiana Ámbar": dict(
        fondo="#0F1012", sidebar="#0A0A0B", card="#17181B", hover="#1E1F23",
        borde="#2A2B30", acento="#F59E0B", acento_hover="#FBBF24"),
    "Púrpura Cósmico": dict(
        fondo="#120B24", sidebar="#0C0818", card="#1A1033", hover="#22164A",
        borde="#33245E", acento="#A78BFA", acento_hover="#C4B5FD"),
    "Océano Profundo": dict(
        fondo="#06161C", sidebar="#031014", card="#0B2530", hover="#103341",
        borde="#164455", acento="#2DD4BF", acento_hover="#5EEAD4"),
}
TEMA_INICIAL = "Noche Azul UNTELS"
C_TEXTO, C_SUAVE, C_ORO = "#F4F6F8", "#8FA0BA", "#D4AF37"
C_AVISO, C_TEXTO_BOTON = "#F59E0B", "#07111F"


def tematizar(fig, T):
    """Adapta al tema oscuro una figura ya dibujada (solo en pantalla, no en la exportación)."""
    neutros = {"#000000": C_TEXTO, "#555555": C_SUAVE, "#808080": C_SUAVE}

    def aclarar(color):
        return neutros.get(matplotlib.colors.to_hex(color), color)

    fig.set_facecolor(T["card"])
    for t in fig.findobj(matplotlib.text.Text):
        t.set_color(C_TEXTO)
    for ax in fig.axes:
        ax.set_facecolor(T["fondo"])
        ax.tick_params(which="both", colors=C_SUAVE, labelcolor=C_SUAVE)
        ax.grid(True, color=T["borde"])
        for borde in ax.spines.values():
            borde.set_color(T["borde"])
        for linea in ax.lines:
            linea.set_color(aclarar(linea.get_color()))
        for p in ax.patches:
            if isinstance(p, Rectangle) and p.get_zorder() == 3:  # bloque de la animación
                p.set_edgecolor(C_TEXTO)
        leyenda = ax.get_legend()
        if leyenda:
            leyenda.get_frame().set_facecolor(T["card"])
            leyenda.get_frame().set_edgecolor(T["borde"])
            for linea in leyenda.get_lines():
                linea.set_color(aclarar(linea.get_color()))


# ============================ INTERFAZ ============================
class App(ctk.CTk if tk else object):
    """Ventana principal: parámetros, previsualización, tablas, animación y exportación."""

    def __init__(self):
        """Crea las variables (sobreviven al cambio de tema) y construye la interfaz."""
        super().__init__()
        ctk.set_appearance_mode("dark")
        familias = set(tkfont.families())
        self.fuente = "Inter" if "Inter" in familias else "Segoe UI"
        self.title("Simulador MAS masa-resorte · UNTELS")
        self.geometry("1280x820")
        self.minsize(1100, 700)

        self.par = {n: tk.StringVar(value=str(v)) for n, v in
                    (("m", 0.5), ("k", 200.0), ("dt", 0.001), ("t_max", 1.0))}
        self.usar = [tk.BooleanVar(value=True) for _ in DEFECTO]
        self.x0 = [tk.StringVar(value=str(x)) for x, _ in DEFECTO]
        self.v0 = [tk.StringVar(value=str(v)) for _, v in DEFECTO]
        self.guardar = {c: tk.BooleanVar(value=True) for c in GRAFICOS}
        self.guardar_csv = tk.BooleanVar(value=True)
        self.dpi = tk.StringVar(value="200")
        self.claves = list(GRAFICOS)
        self.sel_vista = 0
        self.sel_ene = 2  # Escenario 3 por defecto
        self.nombre_tema = TEMA_INICIAL

        self._construir_ui()
        self.bind("<Return>", lambda e: self.previsualizar())
        self.after(100, self.previsualizar)

    # ---------------- Componentes reutilizables ----------------
    def _f(self, tam, peso="normal"):
        return ctk.CTkFont(self.fuente, tam, peso)

    def _label(self, master, texto, tam=12, peso="normal", color=None, **kw):
        return ctk.CTkLabel(master, text=texto, font=self._f(tam, peso),
                            text_color=color or C_TEXTO, **kw)

    def _tarjeta(self, master, titulo=None):
        marco = ctk.CTkFrame(master, fg_color=self.T["card"], corner_radius=12,
                             border_width=1, border_color=self.T["borde"])
        if titulo:
            self._label(marco, titulo, 10, "bold", C_SUAVE, anchor="w").pack(fill="x", padx=14, pady=(10, 4))
        return marco

    def _entrada(self, master, var, ancho):
        return ctk.CTkEntry(master, textvariable=var, width=ancho, height=28, corner_radius=8,
                            fg_color=self.T["fondo"], border_color=self.T["borde"],
                            text_color=C_TEXTO, font=self._f(12))

    def _check(self, master, texto, var, ancho=100):
        return ctk.CTkCheckBox(master, text=texto, variable=var, width=ancho, font=self._f(11),
                               text_color=C_TEXTO, checkbox_width=18, checkbox_height=18,
                               corner_radius=5, border_width=2, border_color=self.T["borde"],
                               fg_color=self.T["acento"], hover_color=self.T["acento_hover"],
                               checkmark_color=C_TEXTO_BOTON)

    def _boton(self, master, texto, comando, principal=True, **kw):
        T = self.T
        estilo = (dict(fg_color=T["acento"], hover_color=T["acento_hover"], text_color=C_TEXTO_BOTON)
                  if principal else
                  dict(fg_color=T["card"], hover_color=T["hover"], text_color=T["acento"],
                       border_width=1, border_color=T["borde"]))
        kw.setdefault("height", 34)
        return ctk.CTkButton(master, text=texto, command=comando, corner_radius=10,
                             font=self._f(12, "bold"), **estilo, **kw)

    def _combo(self, master, valores, indice, al_elegir, ancho):
        T = self.T
        c = ctk.CTkOptionMenu(master, values=valores, width=ancho, height=32, corner_radius=10,
                              fg_color=T["card"], button_color=T["borde"],
                              button_hover_color=T["hover"], text_color=C_TEXTO,
                              dropdown_fg_color=T["card"], dropdown_hover_color=T["hover"],
                              dropdown_text_color=C_TEXTO, font=self._f(12), dropdown_font=self._f(12),
                              command=lambda v: al_elegir(valores.index(v)))
        c.set(valores[indice])
        return c

    # ---------------- Construcción (se repite al cambiar de tema) ----------------
    def _construir_ui(self):
        self.T = TEMAS[self.nombre_tema]
        self.configure(fg_color=self.T["fondo"])
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._crear_sidebar()
        self._crear_area_principal()

    def _crear_sidebar(self):
        T = self.T
        sb = ctk.CTkScrollableFrame(self, width=272, fg_color=T["sidebar"], corner_radius=0,
                                    scrollbar_button_color=T["borde"],
                                    scrollbar_button_hover_color=T["acento"])
        sb.grid(row=0, column=0, sticky="ns")

        self._label(sb, "UNTELS", 20, "bold", anchor="w").pack(fill="x", padx=14, pady=(14, 0))
        self._label(sb, "  FÍSICA II  ", 11, "bold", "#2A1F00", fg_color=C_ORO,
                    corner_radius=8, height=22).pack(anchor="w", padx=14, pady=(4, 12))

        # Parámetros físicos y de integración
        sis = self._tarjeta(sb, "SISTEMA E INTEGRACIÓN")
        sis.pack(fill="x", padx=8)
        rejilla = ctk.CTkFrame(sis, fg_color="transparent")
        rejilla.pack(fill="x", padx=14, pady=(0, 10))
        rejilla.grid_columnconfigure(0, weight=1)
        for i, (n, etq) in enumerate([("m", "Masa m (kg)"), ("k", "Constante k (N/m)"),
                                      ("dt", "Paso Δt (s)"), ("t_max", "Tiempo total (s)")]):
            self._label(rejilla, etq, anchor="w").grid(row=i, column=0, sticky="w")
            self._entrada(rejilla, self.par[n], 90).grid(row=i, column=1, pady=2)

        # Escenarios
        esc = self._tarjeta(sb, "ESCENARIOS (CONDICIONES INICIALES)")
        esc.pack(fill="x", padx=8, pady=10)
        rejilla = ctk.CTkFrame(esc, fg_color="transparent")
        rejilla.pack(fill="x", padx=14)
        for j, t in enumerate(["Usar", "x0 (m)", "v0 (m/s)"]):
            self._label(rejilla, t, 11, "bold", C_SUAVE).grid(row=0, column=j, sticky="w", padx=3)
        for i in range(4):
            chk = self._check(rejilla, f"Esc. {i + 1}", self.usar[i], 80)
            chk.configure(text_color=COL[i])
            chk.grid(row=i + 1, column=0, sticky="w")
            for j, var in enumerate((self.x0[i], self.v0[i])):
                self._entrada(rejilla, var, 62).grid(row=i + 1, column=1 + j, padx=3, pady=2)
        self._label(esc, "Escenario de análisis", anchor="w").pack(fill="x", padx=14, pady=(8, 2))

        def elegir_ene(i):
            self.sel_ene = i
            self.previsualizar()

        self._combo(esc, [f"Escenario {i}" for i in range(1, 5)], self.sel_ene, elegir_ene, 220
                    ).pack(fill="x", padx=14, pady=(0, 12))

        # Exportación
        gua = self._tarjeta(sb, "GUARDAR RESULTADOS")
        gua.pack(fill="x", padx=8)
        for c, g in GRAFICOS.items():
            self._check(gua, g[0], self.guardar[c]).pack(anchor="w", padx=14, pady=2)
        self._check(gua, "Tablas CSV (3 archivos)", self.guardar_csv).pack(anchor="w", padx=14, pady=2)
        fila = ctk.CTkFrame(gua, fg_color="transparent")
        fila.pack(fill="x", padx=14, pady=6)
        self._label(fila, "Resolución (dpi)").pack(side="left")
        self._entrada(fila, self.dpi, 64).pack(side="right")
        self._boton(gua, "Guardar seleccionados…", self.guardar_seleccionados
                    ).pack(fill="x", padx=14, pady=(0, 12))
        self._boton(sb, "Manual de usuario", self.ayuda, False).pack(fill="x", padx=8, pady=10)

    def _crear_area_principal(self):
        T = self.T
        der = ctk.CTkFrame(self, fg_color="transparent")
        der.grid(row=0, column=1, sticky="nsew", padx=18, pady=(14, 12))
        der.grid_columnconfigure(0, weight=1)
        der.grid_rowconfigure(3, weight=1)

        # Cabecera: título y selector de tema
        cab = ctk.CTkFrame(der, fg_color="transparent")
        cab.grid(row=0, column=0, sticky="ew")
        izq = ctk.CTkFrame(cab, fg_color="transparent")
        izq.pack(side="left")
        self._label(izq, "Simulador MAS masa-resorte", 24, "bold").pack(anchor="w")
        self._label(izq, "Universidad Nacional Tecnológica de Lima Sur · Física II",
                    color=C_SUAVE).pack(anchor="w")
        temas = self._tarjeta(cab, "TEMA")
        temas.pack(side="right")
        fila = ctk.CTkFrame(temas, fg_color="transparent")
        fila.pack(padx=11, pady=(0, 10))
        for nombre, p in TEMAS.items():
            activo = nombre == self.nombre_tema
            ctk.CTkButton(fila, text="", width=24, height=24, corner_radius=12,
                          fg_color=p["acento"], hover_color=p["acento_hover"],
                          border_width=3 if activo else 1,
                          border_color=C_TEXTO if activo else p["borde"],
                          command=lambda n=nombre: self._cambiar_tema(n)).pack(side="left", padx=3)

        # Indicadores del sistema
        kpis = ctk.CTkFrame(der, fg_color="transparent")
        kpis.grid(row=1, column=0, sticky="ew", pady=10)
        self.kpi = {}
        for i, (clave, titulo) in enumerate([("w", "ω (rad/s)"), ("f", "FRECUENCIA (Hz)"),
                                             ("T", "PERÍODO T (s)"), ("wdt", "ω·Δt")]):
            kpis.grid_columnconfigure(i, weight=1, uniform="kpi")
            t = self._tarjeta(kpis, titulo)
            t.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 8, 0))
            self.kpi[clave] = self._label(t, "—", 20, "bold", T["acento"], anchor="w")
            self.kpi[clave].pack(fill="x", padx=14, pady=(0, 6))

        # Barra de selección
        barra = ctk.CTkFrame(der, fg_color="transparent")
        barra.grid(row=2, column=0, sticky="ew")

        def elegir_vista(i):
            self.sel_vista = i
            self.previsualizar()

        self._combo(barra, [g[0] for g in GRAFICOS.values()], self.sel_vista, elegir_vista, 320
                    ).pack(side="left")
        self._boton(barra, "Actualizar", self.previsualizar, False, width=110).pack(side="right")
        self._boton(barra, "Animar   →", self.animar, width=130).pack(side="right", padx=8)

        # Visor de figuras
        visor = self._tarjeta(der)
        visor.grid(row=3, column=0, sticky="nsew", pady=8)
        self.zona = tk.Frame(visor, bg=T["card"])
        self.zona.pack(fill="both", expand=True, padx=8, pady=8)
        self.zona.pack_propagate(False)

        # Tablas
        self._estilo_tablas()
        libro = ctk.CTkTabview(der, height=190, fg_color=T["card"], corner_radius=12,
                               border_width=1, border_color=T["borde"],
                               segmented_button_fg_color=T["fondo"],
                               segmented_button_selected_color=T["borde"],
                               segmented_button_selected_hover_color=T["hover"],
                               segmented_button_unselected_color=T["fondo"],
                               segmented_button_unselected_hover_color=T["hover"],
                               text_color=C_TEXTO)
        libro.grid(row=4, column=0, sticky="ew")
        self.t_res = self.tabla(libro, "Resultados por escenario", [CAB_RES[i] for i in COLS_TABLA], 4)
        self.t_val = self.tabla(libro, "Validación numérica (análisis)", CAB_VAL, 4)

    def _estilo_tablas(self):
        T, e = self.T, self._get_window_scaling()
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure("MAS.Treeview", background=T["card"], fieldbackground=T["card"],
                     foreground=C_TEXTO, borderwidth=0, rowheight=int(24 * e),
                     font=(self.fuente, 10))
        st.layout("MAS.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        st.configure("MAS.Treeview.Heading", background=T["fondo"], foreground=T["acento"],
                     relief="flat", font=(self.fuente, 9, "bold"))
        st.map("MAS.Treeview.Heading", background=[("active", T["hover"])])
        st.map("MAS.Treeview", background=[("selected", T["borde"])],
               foreground=[("selected", C_TEXTO)])
        st.configure("MAS.Horizontal.TScrollbar", background=T["borde"], troughcolor=T["card"],
                     bordercolor=T["card"], arrowcolor=C_SUAVE, lightcolor=T["borde"],
                     darkcolor=T["borde"])
        st.map("MAS.Horizontal.TScrollbar", background=[("disabled", T["card"]), ("active", T["hover"])],
               arrowcolor=[("disabled", T["card"])])

    def _cambiar_tema(self, nombre):
        """Reconstruye la interfaz con otro tema, conservando los datos escritos."""
        if nombre == self.nombre_tema:
            return
        self.nombre_tema = nombre
        for hijo in self.winfo_children():
            if not isinstance(hijo, tk.Toplevel):  # respeta animaciones y manual abiertos
                hijo.destroy()
        self._construir_ui()
        self.previsualizar()

    @staticmethod
    def tabla(libro, titulo, columnas, alto):
        """Crea una pestaña con un Treeview de solo lectura y devuelve el Treeview."""
        marco = libro.add(titulo)
        tv = ttk.Treeview(marco, columns=columnas, show="headings", height=alto, style="MAS.Treeview")
        medida = tkfont.Font(font=ttk.Style().lookup("MAS.Treeview.Heading", "font"))
        for c in columnas:
            tv.heading(c, text=c)
            ancho = medida.measure(c) + 14
            tv.column(c, width=ancho, minwidth=ancho, anchor="center", stretch=True)
        barra = ttk.Scrollbar(marco, orient="horizontal", command=tv.xview,
                              style="MAS.Horizontal.TScrollbar")
        tv.configure(xscrollcommand=barra.set)
        barra.pack(side="bottom", fill="x")
        tv.pack(fill="both", expand=True)
        return tv

    @staticmethod
    def llenar(tv, filas):
        """Reemplaza el contenido de un Treeview por `filas` (números con 4 cifras significativas)."""
        tv.delete(*tv.get_children())
        for f in filas:
            tv.insert("", "end", values=[v if isinstance(v, str) else f"{v:.4g}" for v in f])

    @staticmethod
    def error(msg):
        """Muestra un cuadro de diálogo estándar con un mensaje de error de validación."""
        messagebox.showerror("Datos no válidos", msg)

    def ayuda(self):
        """Muestra el manual breve de usuario (el docstring del módulo) en una ventana."""
        v = ctk.CTkToplevel(self, fg_color=self.T["fondo"])
        v.title("Manual de usuario")
        v.geometry("760x620")
        txt = ctk.CTkTextbox(v, wrap="word", font=self._f(13), fg_color=self.T["card"],
                             text_color=C_TEXTO, corner_radius=12)
        txt.insert("1.0", __doc__)
        txt.configure(state="disabled")
        txt.pack(fill="both", expand=True, padx=14, pady=14)
        v.after(100, v.lift)

    def escenario(self, i):
        """Lee y valida las condiciones iniciales (índice base 0) del escenario i + 1."""
        try:
            n, x0, v0 = i + 1, num(self.x0[i].get()), num(self.v0[i].get())
        except ValueError:
            raise ValueError(f"x0 y v0 del Escenario {i + 1} deben ser números.")
        if not (np.isfinite(x0) and np.isfinite(v0)):
            raise ValueError(f"x0 y v0 del Escenario {i + 1} deben ser números finitos.")
        return n, x0, v0

    def leer(self):
        """Valida entradas y devuelve (Sistema, escenarios activos) o lanza ValueError con mensaje claro."""
        try:
            m, k, dt, t_max = (num(self.par[n].get()) for n in ("m", "k", "dt", "t_max"))
        except ValueError:
            raise ValueError("Los parámetros del sistema deben ser números.")
        if not all(np.isfinite([m, k, dt, t_max])) or min(m, k, dt, t_max) <= 0:
            raise ValueError("m, k, Δt y el tiempo total deben ser números positivos.")
        if dt >= t_max:
            raise ValueError("Δt debe ser menor que el tiempo total.")

        s = Sistema(m, k, dt, t_max)
        if s.w * dt >= 2:
            raise ValueError(f"ω·Δt = {s.w * dt:.2f} ≥ 2: el esquema numérico es inestable. Reduce Δt.")
        if max(t_max, 6 * s.T) / dt > MAX_PASOS:
            raise ValueError(f"Demasiados pasos (> {MAX_PASOS:,}). Aumenta Δt o reduce el tiempo total.")

        for clave, texto in (("w", f"{s.w:.3f}"), ("f", f"{s.f:.3f}"), ("T", f"{s.T:.4f}")):
            self.kpi[clave].configure(text=texto)
        baja = s.w * dt > 0.2
        self.kpi["wdt"].configure(text=f"{s.w * dt:.4f}" + ("  ⚠ baja resolución" if baja else ""),
                                  text_color=C_AVISO if baja else self.T["acento"])
        esc = [(*self.escenario(i), COL[i]) for i in range(4) if self.usar[i].get()]
        if not esc:
            raise ValueError("Activa al menos un escenario.")
        return s, esc

    def construir(self, clave, s, esc, tam):
        """Crea una Figure de Matplotlib y invoca la función de dibujo correspondiente a `clave`."""
        fig = Figure(figsize=tam, layout="constrained")
        ene = self.escenario(self.sel_ene) if clave in CON_ESCENARIO_ANALISIS else None
        GRAFICOS[clave][3](fig, s, esc, ene)
        return fig

    def previsualizar(self):
        """Actualiza el lienzo incrustado y las tablas con el gráfico actualmente seleccionado."""
        try:
            s, esc = self.leer()
            clave = self.claves[self.sel_vista]
            fig = self.construir(clave, s, esc, (7, 5))
            self.llenar(self.t_res, [[f[i] for i in COLS_TABLA] for f in tabla_resultados(s, esc)])
            _, x0, v0 = self.escenario(self.sel_ene)
            self.llenar(self.t_val, filas_validacion(s, s.validar(x0, v0)))
        except ValueError as e:
            return self.error(str(e))

        # Limpia widgets previos antes de insertar el nuevo canvas y su barra de navegación
        for w in self.zona.winfo_children():
            w.destroy()
        tematizar(fig, self.T)
        canvas = FigureCanvasTkAgg(fig, master=self.zona)
        self._barra_matplotlib(canvas).pack(side="bottom", fill="x")
        canvas.get_tk_widget().configure(bg=self.T["card"], highlightthickness=0)
        canvas.get_tk_widget().pack(fill="both", expand=True)
        canvas.draw()

    def _barra_matplotlib(self, canvas):
        """Barra de navegación de Matplotlib con los colores del tema."""
        barra = NavigationToolbar2Tk(canvas, self.zona, pack_toolbar=False)
        barra.configure(background=self.T["card"])
        for w in barra.winfo_children():
            w.configure(background=self.T["card"])
            if isinstance(w, (tk.Button, tk.Checkbutton)):
                w.configure(foreground=C_TEXTO, activebackground=self.T["hover"],
                            relief="flat", borderwidth=0, highlightthickness=0)
                if isinstance(w, tk.Checkbutton):
                    w.configure(selectcolor=self.T["borde"])
                barra._set_image_for_button(w)  # iconos claros sobre fondo oscuro
            elif isinstance(w, tk.Label):
                w.configure(foreground=C_SUAVE)
        return barra

    def animar(self):
        """Abre una ventana con la animación del escenario de análisis (pausa, reinicio y velocidad)."""
        try:
            s, _ = self.leer()
            ene = self.escenario(self.sel_ene)
        except ValueError as e:
            return self.error(str(e))

        T = self.T
        ven = ctk.CTkToplevel(self, fg_color=T["fondo"])
        ven.title(f"Animación - Escenario {ene[0]}")
        ven.geometry("860x680")
        fig = Figure(figsize=(8.4, 6), layout="constrained")
        canvas = FigureCanvasTkAgg(fig, master=ven)  # El canvas debe existir antes de crear la animación
        anim, estado = f_animacion(fig, s, ene)
        tematizar(fig, T)
        ven._anim = anim  # Referencia necesaria: si se libera, la animación se detiene
        controles = ctk.CTkFrame(ven, fg_color=T["card"], corner_radius=12)
        controles.pack(side="bottom", fill="x", padx=10, pady=10)
        canvas.get_tk_widget().configure(bg=T["card"], highlightthickness=0)
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=(10, 0))

        pausa = {"activa": False}

        def alternar():
            pausa["activa"] = not pausa["activa"]
            (anim.pause if pausa["activa"] else anim.resume)()
            boton.configure(text="Reproducir" if pausa["activa"] else "Pausar")

        boton = self._boton(controles, "Pausar", alternar, width=110)
        boton.pack(side="left", padx=(10, 0), pady=10)
        self._boton(controles, "Reiniciar", lambda: estado.update(t=0.0), False,
                    width=100).pack(side="left", padx=8)
        self._label(controles, "Velocidad (× tiempo real)").pack(side="left", padx=(12, 6))
        etq = self._label(controles, "0.25", 13, "bold", T["acento"], width=44)

        def cambiar(v):
            estado["factor"] = float(v)
            etq.configure(text=f"{float(v):.2f}")

        escala = ctk.CTkSlider(controles, from_=0.05, to=1.0, command=cambiar, width=220,
                               fg_color=T["borde"], progress_color=T["acento"],
                               button_color=T["acento"], button_hover_color=T["acento_hover"])
        escala.set(0.25)
        escala.pack(side="left")
        etq.pack(side="left", padx=6)

        def cerrar():
            anim.event_source.stop()
            ven.destroy()

        ven.protocol("WM_DELETE_WINDOW", cerrar)
        ven.after(100, ven.lift)
        canvas.draw_idle()

    def guardar_seleccionados(self):
        """Valida DPI y carpeta destino, pregunta si hay sobrescritura y exporta lo marcado."""
        elegidos = [c for c, v in self.guardar.items() if v.get()]
        if not elegidos and not self.guardar_csv.get():
            return messagebox.showinfo("Guardar", "Marca al menos un gráfico o las tablas CSV para guardar.")

        d = self.dpi.get().strip()
        if not (d.isdigit() and 50 <= int(d) <= 600):
            return self.error("La resolución debe ser un entero entre 50 y 600.")

        try:
            s, esc = self.leer()
            carpeta = filedialog.askdirectory(title="Carpeta donde guardar los resultados")
            if not carpeta:
                return

            nombres = {c: GRAFICOS[c][1] for c in elegidos}
            if self.guardar_csv.get():
                nombres.update(csv_res="resultados_escenarios.csv", csv_val="validacion_numerica.csv",
                               csv_con="convergencia.csv")
            ruta = lambda c: os.path.join(carpeta, nombres[c])
            existentes = [nombres[c] for c in nombres if os.path.exists(ruta(c))]
            if existentes and not messagebox.askyesno(
                "Sobrescribir", "Ya existen:\n" + "\n".join(existentes) + "\n\n¿Sobrescribir?"
            ):
                return

            for c in elegidos:  # Figuras nuevas de tamaño fijo, independientes de la ventana
                self.construir(c, s, esc, GRAFICOS[c][2]).savefig(ruta(c), dpi=int(d))
            if self.guardar_csv.get():
                guardar_csv(ruta("csv_res"), CAB_RES, tabla_resultados(s, esc))
                guardar_csv(ruta("csv_val"), *csv_validacion(s, esc))
                guardar_csv(ruta("csv_con"), *csv_convergencia(s, esc))
        except ValueError as e:
            return self.error(str(e))
        except OSError as e:
            return self.error(f"No se pudo escribir en la carpeta elegida:\n{e}")

        messagebox.showinfo("Guardado", f"Se guardaron {len(nombres)} archivo(s) en:\n{carpeta}")


# ============================ PUNTO DE ENTRADA ============================
if __name__ == "__main__":
    if tk is None:
        raise SystemExit("Este programa necesita tkinter (en Linux: sudo apt install python3-tk).")
    App().mainloop()
