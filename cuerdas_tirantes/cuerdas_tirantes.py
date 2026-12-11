#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Influencia de la tensión en la propagación de ondas en cuerdas:
aplicación a la medición de la tensión en cables de puentes atirantados.

Autor: Paolo Javier Lopez Chinguel - Física II - UNTELS (2026)
Toda la lógica física, fórmulas y cálculos están programados en Python (.py).

Programa que implementa el modelo físico-matemático del documento:

    v   = sqrt(T/mu)                              (velocidad de la onda)
    f_n = (n / 2L) * sqrt(T/mu)                   (frecuencias naturales)
    T   = 4 mu L^2 (f_n / n)^2                    (tensión a partir de f_n)
    T   = 4 mu L^2 (f_n / n)^2 - n^2 pi^2 EI/L^2  (con rigidez a flexión)
    y(x,t) = sum A_n sin(n pi x / L) cos(2 pi f_n t)   (solución general)

Uso:
    python cuerdas_tirantes.py                 -> menú interactivo
    python cuerdas_tirantes.py todo            -> tablas + validación + gráficos
    python cuerdas_tirantes.py tablas
    python cuerdas_tirantes.py validar
    python cuerdas_tirantes.py errores --df 0.5 --dL 0.2 --dmu 2
    python cuerdas_tirantes.py rigidez --EI 1e6
    python cuerdas_tirantes.py estimar --f 1.1 --n 1 --L 150 --mu 60
    python cuerdas_tirantes.py graficos --salida resultados
    python cuerdas_tirantes.py animar --salida resultados

Requiere: numpy, matplotlib  (Pillow solo para guardar la animación en GIF).
"""

import argparse
import os
import sys

import numpy as np

# ----------------------------------------------------------------------
# DATOS DE LA TARJETA DEL MENÚ
# ----------------------------------------------------------------------
TITULO = ("Influencia de la tensión en la propagación de ondas en cuerdas: "
          "aplicación a la medición de la tensión en cables de puentes atirantados")
AUTOR = "Paolo Javier Lopez Chinguel"
DESCRIPCION = ("Simula cómo la tensión determina la velocidad y las frecuencias de una cuerda "
               "y estima la tensión de tirantes de puentes a partir de su vibración.")


def tarjeta():
    """Devuelve los datos de la tarjeta: (título, autor, descripción de 1 línea)."""
    return TITULO, AUTOR, DESCRIPCION


# Valores de referencia del documento (hipotéticos pero realistas)
L0 = 150.0       # m
MU0 = 60.0       # kg/m
T0 = 6.534e6     # N  (tensión de referencia ~ 6,534 MN)
EI0 = 1.0e6      # N·m²


# ======================================================================
# 1. MODELO FÍSICO-MATEMÁTICO
# ======================================================================
def velocidad(T, mu):
    """v = sqrt(T/mu)  [m/s]"""
    return np.sqrt(np.asarray(T, dtype=float) / mu)


def frecuencia(T, mu, L, n=1):
    """f_n = (n/2L) sqrt(T/mu)  [Hz]"""
    return n / (2.0 * L) * velocidad(T, mu)


def tension_desde_frecuencia(f, mu, L, n=1, EI=0.0):
    """T = 4 mu L^2 (f/n)^2 - n^2 pi^2 EI / L^2  [N]
    Con EI = 0 se obtiene el modelo de cuerda ideal."""
    f = np.asarray(f, dtype=float)
    return 4.0 * mu * L**2 * (f / n) ** 2 - (n**2) * np.pi**2 * EI / L**2


def longitud_onda(L, n=1):
    """lambda_n = 2L/n  [m]"""
    return 2.0 * L / n


def forma_modo(x, L, n):
    """Forma espacial del modo n: sin(n pi x / L)"""
    return np.sin(n * np.pi * x / L)


def solucion_general(x, t, L, T, mu, A):
    """y(x,t) = sum_n A_n sin(n pi x/L) cos(2 pi f_n t)
    A: lista de amplitudes [A_1, A_2, ...]"""
    x = np.asarray(x, dtype=float)
    y = np.zeros_like(x)
    for n, An in enumerate(A, start=1):
        y += An * forma_modo(x, L, n) * np.cos(2 * np.pi * frecuencia(T, mu, L, n) * t)
    return y


def coeficientes_fourier(y0, L, N=10, puntos=4001):
    """A_n = (2/L) ∫ y0(x) sin(n pi x/L) dx   (integración numérica)"""
    x = np.linspace(0, L, puntos)
    yy = y0(x)
    return np.array([(2.0 / L) * np.trapezoid(yy * forma_modo(x, L, n), x)
                     for n in range(1, N + 1)])


def incertidumbre_tension(df_f, dL_L, dmu_mu):
    """δT/T = sqrt[(δmu/mu)² + (2 δL/L)² + (2 δf/f)²]   (en fracción)"""
    return np.sqrt(dmu_mu**2 + (2 * dL_L) ** 2 + (2 * df_f) ** 2)


# ======================================================================
# 2. UTILIDADES DE IMPRESIÓN
# ======================================================================
def fmt(x, dec=3):
    """Número con coma decimal (estilo del documento)."""
    return f"{x:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def titulo(txt):
    print("\n" + "=" * 70)
    print(txt)
    print("=" * 70)


# ======================================================================
# 3. TABLAS DEL DOCUMENTO (sección 9)
# ======================================================================
def tabla_tension(L=L0, mu=MU0, tensiones_MN=(4.0, 5.0, 6.534, 8.0)):
    titulo(f"Tabla 1. Efecto de la tensión (L = {L:g} m; μ = {mu:g} kg/m)")
    print(f"{'T (MN)':>8} {'v (m/s)':>10} {'f1 (Hz)':>10} {'f2 (Hz)':>10} {'f3 (Hz)':>10}")
    for TM in tensiones_MN:
        T = TM * 1e6
        print(f"{fmt(TM):>8} {fmt(velocidad(T, mu), 1):>10} "
              f"{fmt(frecuencia(T, mu, L, 1)):>10} {fmt(frecuencia(T, mu, L, 2)):>10} "
              f"{fmt(frecuencia(T, mu, L, 3)):>10}")

    # Pérdida de tensión
    f_ref = frecuencia(T0, mu, L, 1)
    print("\nDetección de daño (pérdida de tensión respecto a T = 6,534 MN):")
    for perdida in (0.05, 0.10):
        T = T0 * (1 - perdida)
        f = frecuencia(T, mu, L, 1)
        print(f"  -{perdida*100:>4.0f} % de T ({fmt(T/1e6)} MN) -> f1 = {fmt(f)} Hz "
              f"(variación {fmt((f/f_ref-1)*100, 2)} %)")


def tabla_longitud(T=T0, mu=MU0, longitudes=(75, 150, 225)):
    titulo(f"Tabla 2. f1 según la longitud (T = {fmt(T/1e6)} MN; μ = {mu:g} kg/m)")
    print(f"{'L (m)':>8} {'f1 (Hz)':>10}")
    for L in longitudes:
        print(f"{L:>8} {fmt(frecuencia(T, mu, L, 1)):>10}")


def tabla_mu(T=T0, L=L0, mus=(50, 60, 70)):
    titulo(f"Tabla 3. Efecto de μ (T = {fmt(T/1e6)} MN; L = {L:g} m)")
    print(f"{'μ (kg/m)':>9} {'v (m/s)':>10} {'f1 (Hz)':>10}")
    for mu in mus:
        print(f"{mu:>9} {fmt(velocidad(T, mu), 1):>10} {fmt(frecuencia(T, mu, L, 1)):>10}")


# ======================================================================
# 4. VALIDACIÓN (sección 8)
# ======================================================================
def validar():
    titulo("Validación preliminar")
    # Cuerda de laboratorio
    L, mu = 1.0, 0.001
    print("Caso conocido: cuerda ideal de laboratorio (L = 1,00 m; μ = 0,001 kg/m)")
    prev = None
    for T in (100.0, 200.0):
        v, f1 = velocidad(T, mu), frecuencia(T, mu, L, 1)
        extra = f"   (factor v: {fmt(v/prev[0])}, factor f1: {fmt(f1/prev[1])})" if prev else ""
        print(f"  T = {T:>5.0f} N -> v = {fmt(v,1)} m/s, f1 = {fmt(f1,1)} Hz{extra}")
        prev = (v, f1)

    # Armónicos y relación inversa en el escenario del tirante
    print("\nConsistencia con la solución analítica (tirante L = 150 m; μ = 60 kg/m):")
    f1, f2, f3 = (frecuencia(T0, MU0, L0, n) for n in (1, 2, 3))
    print(f"  f2/f1 = {fmt(f2/f1, 6)}   f3/f1 = {fmt(f3/f1, 6)}")
    for n in (1, 2, 3):
        T_rec = tension_desde_frecuencia(frecuencia(T0, MU0, L0, n), MU0, L0, n)
        ok = np.isclose(T_rec, T0)
        print(f"  Relación inversa con n = {n}: T = {fmt(float(T_rec)/1e6, 6)} MN  "
              f"{'✔ recupera T' if ok else '✘ NO coincide'}")

    # Consistencia dimensional
    print("\nConsistencia dimensional: N/(kg/m) = (kg·m/s²)/(kg/m) = m²/s² → √ = m/s ✔")


# ======================================================================
# 5. ERRORES Y SENSIBILIDAD (sección 9.3)
# ======================================================================
def errores(df=0.5, dL=0.2, dmu=2.0):
    titulo("Análisis de errores y sensibilidad")
    dT = incertidumbre_tension(df / 100, dL / 100, dmu / 100) * 100
    print(f"δf/f = {df} %   δL/L = {dL} %   δμ/μ = {dmu} %")
    print(f"δT/T = √[(δμ/μ)² + (2δL/L)² + (2δf/f)²] = {fmt(dT, 2)} %")
    print(f"\nUn error de 1 % en f produce, por sí solo, {fmt(float(incertidumbre_tension(0.01, 0, 0))*100, 1)} % en T.")
    print("\nContribución de cada fuente al cuadrado de la incertidumbre:")
    comp = {"frecuencia (2·δf/f)": (2 * df) ** 2,
            "longitud   (2·δL/L)": (2 * dL) ** 2,
            "densidad   (δμ/μ)  ": dmu**2}
    total = sum(comp.values())
    for k, v in comp.items():
        print(f"  {k}: {fmt(v/total*100, 1):>6} %")


# ======================================================================
# 6. RIGIDEZ A FLEXIÓN (sección 9.4)
# ======================================================================
def rigidez(EI=EI0, T=T0, mu=MU0, L=L0, n=1):
    titulo("Influencia de la rigidez a flexión")
    corr = n**2 * np.pi**2 * EI / L**2
    print(f"EI = {EI:.3e} N·m²   n = {n}   L = {L:g} m")
    print(f"Corrección π²·EI/L² = {fmt(corr, 0)} N  "
          f"({fmt(corr/T*100, 4)} % de T = {fmt(T/1e6)} MN)")
    print("\nPeso de la corrección según la longitud (misma T, EI):")
    print(f"{'L (m)':>8} {'corrección (N)':>16} {'% de T':>10}")
    for LL in (5, 10, 20, 50, 100, 150, 225):
        c = np.pi**2 * EI / LL**2
        print(f"{LL:>8} {fmt(c, 0):>16} {fmt(c/T*100, 4):>10}")
    print("→ Proporcional a 1/L²: en cables cortos deja de ser despreciable.")


# ======================================================================
# 7. ESTIMADOR DE TENSIÓN (aplicación al tirante)
# ======================================================================
def estimar(f, n, L, mu, EI=0.0, df=0.5, dL=0.2, dmu=2.0):
    titulo("Estimación de la tensión de un tirante")
    T = float(tension_desde_frecuencia(f, mu, L, n, EI))
    T_ideal = float(tension_desde_frecuencia(f, mu, L, n, 0.0))
    inc = incertidumbre_tension(df / 100, dL / 100, dmu / 100)
    print(f"Datos: f_{n} = {fmt(f)} Hz   L = {L:g} m   μ = {mu:g} kg/m   EI = {EI:.2e} N·m²")
    print(f"Tensión (cuerda ideal) : {fmt(T_ideal/1e6, 4)} MN  ({fmt(T_ideal/1e3, 1)} kN)")
    if EI:
        print(f"Tensión (con rigidez)  : {fmt(T/1e6, 4)} MN  ({fmt(T/1e3, 1)} kN)")
    print(f"Incertidumbre estimada : ±{fmt(inc*100, 2)} %  "
          f"→ [{fmt(T*(1-inc)/1e6, 3)} ; {fmt(T*(1+inc)/1e6, 3)}] MN")
    print(f"Velocidad de onda      : {fmt(float(velocidad(T, mu)), 1)} m/s")
    return T


# ======================================================================
# 8. GRÁFICOS
# ======================================================================
def _plt():
    import matplotlib
    if not os.environ.get("DISPLAY") and sys.platform.startswith("linux"):
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"axes.grid": True, "grid.alpha": 0.3, "font.size": 10})
    return plt


def graficos(salida="resultados", mostrar=False):
    plt = _plt()
    os.makedirs(salida, exist_ok=True)
    guardados = []

    def guardar(fig, nombre):
        ruta = os.path.join(salida, nombre)
        fig.tight_layout()
        fig.savefig(ruta, dpi=150)
        guardados.append(ruta)

    # --- Fig 1: v y f_n vs T ---
    T = np.linspace(2e6, 10e6, 200)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    ax[0].plot(T / 1e6, velocidad(T, MU0), color="tab:blue")
    ax[0].set(xlabel="Tensión T (MN)", ylabel="v (m/s)", title="Velocidad de onda: v = √(T/μ)")
    for n in (1, 2, 3):
        ax[1].plot(T / 1e6, frecuencia(T, MU0, L0, n), label=f"n = {n}")
    ax[1].set(xlabel="Tensión T (MN)", ylabel="fₙ (Hz)", title="Frecuencias naturales (L = 150 m)")
    ax[1].legend()
    guardar(fig, "fig1_tension_velocidad_frecuencia.png")

    # --- Fig 2: f1 vs L y vs mu ---
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    LL = np.linspace(50, 250, 200)
    ax[0].plot(LL, frecuencia(T0, MU0, LL, 1), color="tab:green")
    ax[0].set(xlabel="L (m)", ylabel="f₁ (Hz)", title="f₁ ∝ 1/L  (T = 6,534 MN)")
    mm = np.linspace(40, 80, 200)
    ax[1].plot(mm, frecuencia(T0, mm, L0, 1), color="tab:red")
    ax[1].set(xlabel="μ (kg/m)", ylabel="f₁ (Hz)", title="f₁ ∝ 1/√μ  (T = 6,534 MN)")
    guardar(fig, "fig2_longitud_densidad.png")

    # --- Fig 3: modos normales ---
    x = np.linspace(0, L0, 500)
    fig, ax = plt.subplots(3, 1, figsize=(8, 6), sharex=True)
    for n, a in zip((1, 2, 3), ax):
        a.plot(x, forma_modo(x, L0, n), color="tab:purple")
        a.plot(x, -forma_modo(x, L0, n), color="tab:purple", ls="--", alpha=0.5)
        a.axhline(0, color="k", lw=0.8)
        a.set_ylabel(f"n = {n}")
        a.set_title(f"λ = {fmt(longitud_onda(L0, n), 1)} m ; f = {fmt(frecuencia(T0, MU0, L0, n))} Hz",
                    fontsize=9, loc="right")
    ax[-1].set_xlabel("x (m)")
    fig.suptitle("Modos normales de la cuerda con extremos fijos")
    guardar(fig, "fig3_modos_normales.png")

    # --- Fig 4: evolución de la cuerda (condición inicial triangular) ---
    h = 1.0
    y0 = lambda xx: np.where(xx < L0 / 2, 2 * h * xx / L0, 2 * h * (L0 - xx) / L0)
    A = coeficientes_fourier(y0, L0, N=15)
    f1 = float(frecuencia(T0, MU0, L0, 1))
    Tper = 1 / f1
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for frac in (0, 0.125, 0.25, 0.375, 0.5):
        ax.plot(x, solucion_general(x, frac * Tper, L0, T0, MU0, A), label=f"t = {frac:.3f} T₁")
    ax.set(xlabel="x (m)", ylabel="y (m)",
           title="y(x,t) = Σ Aₙ sen(nπx/L) cos(2π fₙ t) — pulso inicial triangular")
    ax.legend(fontsize=8)
    guardar(fig, "fig4_evolucion_cuerda.png")

    # --- Fig 5: sensibilidad (error en T vs error en f) ---
    ef = np.linspace(0, 3, 100)
    fig, ax = plt.subplots(figsize=(6.5, 4.2))
    ax.plot(ef, 2 * ef, label="solo frecuencia (δT/T = 2·δf/f)")
    ax.plot(ef, incertidumbre_tension(ef / 100, 0.002, 0.02) * 100,
            label="combinado (δL/L = 0,2 %; δμ/μ = 2 %)")
    ax.set(xlabel="Error relativo en f (%)", ylabel="Error relativo en T (%)",
           title="Sensibilidad de la tensión estimada")
    ax.legend()
    guardar(fig, "fig5_sensibilidad.png")

    # --- Fig 6: rigidez a flexión vs longitud ---
    LL = np.logspace(np.log10(3), np.log10(250), 200)
    fig, ax = plt.subplots(figsize=(6.5, 4.2))
    ax.loglog(LL, np.pi**2 * EI0 / LL**2 / T0 * 100)
    ax.set(xlabel="L (m)", ylabel="Corrección / T (%)",
           title="Corrección por rigidez a flexión (n = 1; EI = 10⁶ N·m²)")
    guardar(fig, "fig6_rigidez_flexion.png")

    print("Gráficos guardados:")
    for r in guardados:
        print("  ", r)
    if mostrar:
        plt.show()
    plt.close("all")


def animar(salida="resultados", mostrar=False):
    """Animación de la cuerda vibrando (frecuencias reducidas para visualizar)."""
    plt = _plt()
    from matplotlib.animation import FuncAnimation
    os.makedirs(salida, exist_ok=True)

    x = np.linspace(0, L0, 400)
    h = 1.0
    y0 = lambda xx: np.where(xx < L0 / 3, 3 * h * xx / L0, 1.5 * h * (L0 - xx) / L0)
    A = coeficientes_fourier(y0, L0, N=25)
    Tper = 1 / float(frecuencia(T0, MU0, L0, 1))
    tiempos = np.linspace(0, 2 * Tper, 160)

    fig, ax = plt.subplots(figsize=(8, 3.8))
    linea, = ax.plot([], [], lw=2)
    ax.set(xlim=(0, L0), ylim=(-1.2, 1.2), xlabel="x (m)", ylabel="y (m)")
    txt = ax.text(0.02, 0.9, "", transform=ax.transAxes)
    ax.set_title(f"Cuerda tensa: T = {fmt(T0/1e6)} MN, μ = {MU0:g} kg/m, L = {L0:g} m")

    def paso(k):
        linea.set_data(x, solucion_general(x, tiempos[k], L0, T0, MU0, A))
        txt.set_text(f"t = {tiempos[k]:.3f} s")
        return linea, txt

    ani = FuncAnimation(fig, paso, frames=len(tiempos), interval=40, blit=True)
    if mostrar:
        plt.show()
    else:
        ruta = os.path.join(salida, "animacion_cuerda.gif")
        try:
            ani.save(ruta, writer="pillow", fps=25)
            print("Animación guardada en", ruta)
        except Exception as e:  # Pillow no disponible
            print("No se pudo guardar el GIF (¿falta Pillow?):", e)
    plt.close("all")


# ======================================================================
# 9. INTERFAZ
# ======================================================================
def pedir(msg, defecto):
    r = input(f"  {msg} [{defecto}]: ").strip().replace(",", ".")
    return float(r) if r else float(defecto)


def mostrar_tarjeta():
    t, a, d = tarjeta()
    print("\n" + "─" * 70)
    print(f"Título del tema : {t}")
    print(f"Autor           : {a}")
    print(f"Descripción     : {d}")
    print("─" * 70)


def menu(salida):
    mostrar_tarjeta()
    while True:
        print("""
╔════════════════════════════════════════════════════════════╗
║  ONDAS EN CUERDAS · TENSIÓN DE TIRANTES (método vibración) ║
╠════════════════════════════════════════════════════════════╣
║ 1) Tablas 1-3 del documento                                ║
║ 2) Validación preliminar                                   ║
║ 3) Errores y sensibilidad                                  ║
║ 4) Rigidez a flexión                                       ║
║ 5) Estimar tensión a partir de una frecuencia medida       ║
║ 6) Generar gráficos                                        ║
║ 7) Generar animación (GIF)                                 ║
║ 0) Salir                                                   ║
╚════════════════════════════════════════════════════════════╝""")
        op = input("Opción: ").strip()
        if op == "1":
            tabla_tension(); tabla_longitud(); tabla_mu()
        elif op == "2":
            validar()
        elif op == "3":
            errores(pedir("δf/f (%)", 0.5), pedir("δL/L (%)", 0.2), pedir("δμ/μ (%)", 2))
        elif op == "4":
            rigidez(pedir("EI (N·m²)", 1e6), pedir("T (N)", T0), pedir("μ (kg/m)", MU0),
                    pedir("L (m)", L0), int(pedir("n", 1)))
        elif op == "5":
            estimar(pedir("Frecuencia medida f (Hz)", 1.1), int(pedir("Modo n", 1)),
                    pedir("Longitud L (m)", L0), pedir("Densidad lineal μ (kg/m)", MU0),
                    pedir("EI (N·m², 0 = ignorar)", 0))
        elif op == "6":
            graficos(salida)
        elif op == "7":
            animar(salida)
        elif op == "0":
            break
        else:
            print("Opción no válida.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("info", help="muestra la tarjeta (título, autor, descripción)")
    for nombre in ("todo", "tablas", "validar", "graficos", "animar"):
        s = sub.add_parser(nombre)
        s.add_argument("--salida", default="resultados", help="carpeta de salida de las figuras")
    s = sub.add_parser("errores")
    s.add_argument("--df", type=float, default=0.5, help="δf/f en %%")
    s.add_argument("--dL", type=float, default=0.2, help="δL/L en %%")
    s.add_argument("--dmu", type=float, default=2.0, help="δμ/μ en %%")
    s = sub.add_parser("rigidez")
    s.add_argument("--EI", type=float, default=EI0)
    s.add_argument("--T", type=float, default=T0)
    s.add_argument("--mu", type=float, default=MU0)
    s.add_argument("--L", type=float, default=L0)
    s.add_argument("--n", type=int, default=1)
    s = sub.add_parser("estimar")
    s.add_argument("--f", type=float, required=True, help="frecuencia medida (Hz)")
    s.add_argument("--n", type=int, default=1)
    s.add_argument("--L", type=float, default=L0)
    s.add_argument("--mu", type=float, default=MU0)
    s.add_argument("--EI", type=float, default=0.0)
    a = p.parse_args()

    if a.cmd is None:
        menu("resultados")
    elif a.cmd == "info":
        mostrar_tarjeta()
    elif a.cmd == "todo":
        tabla_tension(); tabla_longitud(); tabla_mu(); validar(); errores(); rigidez()
        graficos(a.salida)
    elif a.cmd == "tablas":
        tabla_tension(); tabla_longitud(); tabla_mu()
    elif a.cmd == "validar":
        validar()
    elif a.cmd == "errores":
        errores(a.df, a.dL, a.dmu)
    elif a.cmd == "rigidez":
        rigidez(a.EI, a.T, a.mu, a.L, a.n)
    elif a.cmd == "estimar":
        estimar(a.f, a.n, a.L, a.mu, a.EI)
    elif a.cmd == "graficos":
        graficos(a.salida)
    elif a.cmd == "animar":
        animar(a.salida)


if __name__ == "__main__":
    main()
