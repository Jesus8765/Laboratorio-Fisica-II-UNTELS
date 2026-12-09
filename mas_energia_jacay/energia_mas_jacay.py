# ==============================================================================
# MÓDULO COMPUTACIONAL: energia_mas_jacay.py
# TEMA: Análisis computacional de energía en sistemas oscilatorios armónicos
# MÓDULO: Energía en MAS sincronizada (Laboratorio de Oscilaciones y Ondas)
# AUTOR: JACAY MENDOZA, RUBÉN LEVI (Código: 2513110403 - Grupo G2 - UNTELS)
# DOCENTE ASESOR: Dr. José Antonio Manco Chávez | Física II (CBR0306)
# ==============================================================================

import csv
import os
import tkinter as tk
from tkinter import ttk, messagebox
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.animation import FuncAnimation


def run_simulation(params: dict) -> dict:
    """
    Motor de cálculo físico y numérico 100% en Python (SI).
    Compatible tanto con invocación externa del lanzador integrador como con la GUI.
    """
    m = float(params.get("m", 1.0))          # kg
    k = float(params.get("k", 16.0))         # N/m
    A = float(params.get("A", 0.25))         # m
    phi = float(params.get("phi", 0.0))      # rad
    t_max = float(params.get("t_max", 6.2832))  # s
    dt = float(params.get("dt", 0.01))       # s

    if m <= 0.0 or k <= 0.0:
        raise ValueError("La masa (m) y la rigidez (k) deben ser mayores a 0.")
    if A < 0.0 or t_max <= 0.0 or dt <= 0.0:
        raise ValueError("La amplitud A >= 0, t_max > 0 y dt > 0 son obligatorios.")

    omega_0 = np.sqrt(k / m)                 # Frecuencia angular natural [rad/s]
    periodo_T = 2.0 * np.pi / omega_0        # Período [s]
    E_teorica = 0.5 * k * (A ** 2)           # Energía mecánica total invariante [J]

    t = np.arange(0.0, t_max + dt, dt)
    N = len(t)

    # 1. Solución Analítica Cerrada
    x_an = A * np.cos(omega_0 * t + phi)
    v_an = -A * omega_0 * np.sin(omega_0 * t + phi)
    K_an = 0.5 * m * (v_an ** 2)
    U_an = 0.5 * k * (x_an ** 2)
    E_an = K_an + U_an

    # 2. Integración Numérica: Euler Explícito vs. Runge-Kutta 4 (RK4)
    x_eu, v_eu = np.zeros(N), np.zeros(N)
    x_rk, v_rk = np.zeros(N), np.zeros(N)
    x_eu[0] = x_rk[0] = A * np.cos(phi)
    v_eu[0] = v_rk[0] = -A * omega_0 * np.sin(phi)

    for n in range(N - 1):
        # Euler Explícito O(dt)
        x_eu[n + 1] = x_eu[n] + dt * v_eu[n]
        v_eu[n + 1] = v_eu[n] + dt * (-(omega_0 ** 2) * x_eu[n])

        # Runge-Kutta de 4to Orden O(dt^4)
        k1_x, k1_v = v_rk[n], -(omega_0 ** 2) * x_rk[n]
        k2_x = v_rk[n] + 0.5 * dt * k1_v
        k2_v = -(omega_0 ** 2) * (x_rk[n] + 0.5 * dt * k1_x)
        k3_x = v_rk[n] + 0.5 * dt * k2_v
        k3_v = -(omega_0 ** 2) * (x_rk[n] + 0.5 * dt * k2_x)
        k4_x = v_rk[n] + dt * k3_v
        k4_v = -(omega_0 ** 2) * (x_rk[n] + dt * k3_x)

        x_rk[n + 1] = x_rk[n] + (dt / 6.0) * (k1_x + 2 * k2_x + 2 * k3_x + k4_x)
        v_rk[n + 1] = v_rk[n] + (dt / 6.0) * (k1_v + 2 * k2_v + 2 * k3_v + k4_v)

    K_eu = 0.5 * m * (v_eu ** 2)
    U_eu = 0.5 * k * (x_eu ** 2)
    E_eu = K_eu + U_eu

    K_rk = 0.5 * m * (v_rk ** 2)
    U_rk = 0.5 * k * (x_rk ** 2)
    E_rk = K_rk + U_rk

    err_abs_eu = np.abs(E_eu - E_teorica)
    err_abs_rk = np.abs(E_rk - E_teorica)

    rmse_eu = float(np.sqrt(np.mean((E_eu - E_teorica) ** 2)))
    rmse_rk = float(np.sqrt(np.mean((E_rk - E_teorica) ** 2)))

    return {
        "params": {"m": m, "k": k, "A": A, "phi": phi, "t_max": t_max, "dt": dt},
        "omega_0": float(omega_0),
        "periodo_T": float(periodo_T),
        "E_teorica": float(E_teorica),
        "t": t,
        "x_an": x_an, "v_an": v_an, "K_an": K_an, "U_an": U_an, "E_an": E_an,
        "x_eu": x_eu, "v_eu": v_eu, "K_eu": K_eu, "U_eu": U_eu, "E_eu": E_eu,
        "x_rk": x_rk, "v_rk": v_rk, "K_rk": K_rk, "U_rk": U_rk, "E_rk": E_rk,
        "err_abs_eu": err_abs_eu, "err_abs_rk": err_abs_rk,
        "rmse_euler": rmse_eu, "rmse_rk4": rmse_rk
    }


class SimuladorEnergiaMASApp:
    """Interfaz Gráfica Interactiva en Tkinter + Matplotlib embebido."""

    def __init__(self, root):
        self.root = root
        self.root.title("Física II UNTELS | Energía en MAS Sincronizada — Rubén Jacay")
        self.root.geometry("1120x680")
        self.root.configure(bg="#F4F6F9")
        self.ani = None
        self.resultados = None

        self._construir_ui()
        self.ejecutar_simulacion()

    def _construir_ui(self):
        panel_ctrl = tk.Frame(self.root, bg="#FFFFFF", width=290, padx=14, pady=14, relief=tk.RIDGE, bd=1)
        panel_ctrl.pack(side=tk.LEFT, fill=tk.Y, padx=8, pady=8)

        tk.Label(panel_ctrl, text="PARÁMETROS FÍSICOS (SI)", font=("Arial", 11, "bold"),
                 bg="#FFFFFF", fg="#0F2C59").pack(anchor="w", pady=(0, 8))

        self.vars = {}
        campos = [
            ("Masa m (kg):", "m", "1.0"),
            ("Rigidez k (N/m):", "k", "16.0"),
            ("Amplitud A (m):", "A", "0.25"),
            ("Fase inicial φ (rad):", "phi", "0.0"),
            ("Tiempo total t_max (s):", "t_max", "6.2832"),
            ("Paso temporal Δt (s):", "dt", "0.01"),
        ]
        for etiqueta, clave, defecto in campos:
            tk.Label(panel_ctrl, text=etiqueta, font=("Arial", 10), bg="#FFFFFF").pack(anchor="w", pady=(4, 0))
            var = tk.StringVar(value=defecto)
            self.vars[clave] = var
            ttk.Entry(panel_ctrl, textvariable=var, width=24).pack(anchor="w", pady=(1, 3))

        ttk.Button(panel_ctrl, text="▶ Simular y Actualizar", command=self.ejecutar_simulacion).pack(fill=tk.X, pady=(10, 4))
        ttk.Button(panel_ctrl, text="🎬 Animar MAS Sincronizado", command=self.iniciar_animacion).pack(fill=tk.X, pady=4)
        ttk.Button(panel_ctrl, text="📈 Ver Convergencia (RMSE)", command=self.mostrar_convergencia).pack(fill=tk.X, pady=4)
        ttk.Button(panel_ctrl, text="💾 Exportar Datos (.CSV)", command=self.exportar_csv).pack(fill=tk.X, pady=4)

        ttk.Separator(panel_ctrl, orient="horizontal").pack(fill=tk.X, pady=10)
        tk.Label(panel_ctrl, text="MÉTRICAS DE VALIDACIÓN", font=("Arial", 10, "bold"),
                 bg="#FFFFFF", fg="#0F2C59").pack(anchor="w")

        self.lbl_info = tk.Label(panel_ctrl, text="", font=("Consolas", 9), bg="#F8F9FA",
                                 justify=tk.LEFT, anchor="nw", padx=6, pady=6, relief=tk.SUNKEN)
        self.lbl_info.pack(fill=tk.BOTH, expand=True, pady=(6, 0))

        panel_graf = tk.Frame(self.root, bg="#FFFFFF", relief=tk.RIDGE, bd=1)
        panel_graf.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(0, 8), pady=8)

        self.fig = plt.Figure(figsize=(8.0, 6.2), dpi=100)
        self.canvas = FigureCanvasTkAgg(self.fig, master=panel_graf)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    def _leer_params(self):
        return {k: float(v.get()) for k, v in self.vars.items()}

    def ejecutar_simulacion(self):
        if self.ani is not None:
            self.ani.event_source.stop()
            self.ani = None
        try:
            params = self._leer_params()
            res = run_simulation(params)
            self.resultados = res
        except Exception as e:
            messagebox.showerror("Error de Parámetros", str(e))
            return

        self.lbl_info.config(
            text=(
                f"ω₀ = {res['omega_0']:.4f} rad/s\n"
                f"T  = {res['periodo_T']:.4f} s\n"
                f"E₀ = {res['E_teorica']:.6f} J\n"
                f"----------------------\n"
                f"RMSE RK4:\n {res['rmse_rk4']:.3e} J\n"
                f"RMSE Euler:\n {res['rmse_euler']:.3e} J"
            )
        )

        self.fig.clear()
        gs = self.fig.add_gridspec(2, 2, hspace=0.38, wspace=0.28)
        ax1 = self.fig.add_subplot(gs[0, 0])
        ax2 = self.fig.add_subplot(gs[1, 0])
        ax3 = self.fig.add_subplot(gs[:, 1])

        t = res["t"]
        ax1.plot(t, res["x_an"], "k-", lw=1.6, label="Analítica")
        ax1.plot(t, res["x_rk"], "b--", lw=1.2, label="RK4")
        ax1.set_title("Posición x(t)", fontsize=10, fontweight="bold")
        ax1.set_ylabel("x (m)", fontsize=9)
        ax1.grid(True, alpha=0.3)
        ax1.legend(fontsize=8)

        ax2.plot(t, res["K_rk"], "#D9534F", lw=1.4, label="Cinética K(t)")
        ax2.plot(t, res["U_rk"], "#2E7D32", ls="--", lw=1.4, label="Potencial U(t)")
        ax2.plot(t, res["E_rk"], "k-", lw=1.8, label="Total E(t)")
        ax2.set_title("Energías K(t), U(t) y E(t)", fontsize=10, fontweight="bold")
        ax2.set_xlabel("Tiempo t (s)", fontsize=9)
        ax2.set_ylabel("Energía (J)", fontsize=9)
        ax2.grid(True, alpha=0.3)
        ax2.legend(fontsize=8)

        ax3.plot(res["x_an"], res["v_an"], "k-", lw=2.0, label="Analítica (Elipse)")
        ax3.plot(res["x_rk"], res["v_rk"], "b:", lw=1.6, label="RK4 (Estable)")
        ax3.plot(res["x_eu"], res["v_eu"], "r--", lw=1.0, alpha=0.65, label="Euler (Divergente)")
        ax3.set_title("Espacio de Fases (x, v)", fontsize=10, fontweight="bold")
        ax3.set_xlabel("Posición x (m)", fontsize=9)
        ax3.set_ylabel("Velocidad v (m/s)", fontsize=9)
        ax3.grid(True, alpha=0.3)
        ax3.legend(fontsize=8)

        self.canvas.draw()

    def iniciar_animacion(self):
        if self.resultados is None:
            self.ejecutar_simulacion()
        res = self.resultados
        if self.ani is not None:
            self.ani.event_source.stop()

        self.fig.clear()
        gs = self.fig.add_gridspec(2, 2, width_ratios=[1.2, 1.0], hspace=0.4, wspace=0.3)
        ax_sys = self.fig.add_subplot(gs[0, 0])
        ax_bar = self.fig.add_subplot(gs[1, 0])
        ax_cur = self.fig.add_subplot(gs[:, 1])

        A = res["params"]["A"]
        E_max = max(res["E_teorica"] * 1.15, 0.05)
        t, x, K, U, E = res["t"], res["x_rk"], res["K_rk"], res["U_rk"], res["E_rk"]

        ax_sys.set_xlim(-A * 1.45, A * 1.45)
        ax_sys.set_ylim(-0.2, 0.3)
        ax_sys.axvline(0, color="gray", ls=":")
        ax_sys.set_title("Oscilador Armónico (Tiempo Real)", fontsize=10, fontweight="bold")
        ax_sys.set_xlabel("x (m)", fontsize=9)
        ax_sys.set_yticks([])

        bloque, = ax_sys.plot([], [], "s", markersize=22, color="#0F2C59")
        resorte, = ax_sys.plot([], [], "-", lw=2.2, color="#455A64")
        txt = ax_sys.text(0.03, 0.82, "", transform=ax_sys.transAxes, fontsize=9)

        barras = ax_bar.bar(["K (Cinética)", "U (Potencial)", "E (Total)"], [0, 0, 0],
                            color=["#D9534F", "#2E7D32", "#212121"])
        ax_bar.set_ylim(0, E_max)
        ax_bar.set_ylabel("Energía (J)", fontsize=9)
        ax_bar.set_title("Balance Instantáneo", fontsize=10, fontweight="bold")
        ax_bar.grid(True, axis="y", alpha=0.3)

        ax_cur.plot(t, K, "#D9534F", lw=1.3, label="K(t)")
        ax_cur.plot(t, U, "#2E7D32", ls="--", lw=1.3, label="U(t)")
        ax_cur.plot(t, E, "k-", lw=1.6, label="E(t)")
        linea_t = ax_cur.axvline(0, color="#0F2C59", ls=":")
        ax_cur.set_title("Curvas Sincronizadas", fontsize=10, fontweight="bold")
        ax_cur.set_xlabel("t (s)", fontsize=9)
        ax_cur.set_ylabel("Energía (J)", fontsize=9)
        ax_cur.grid(True, alpha=0.3)
        ax_cur.legend(fontsize=8)

        step = max(1, len(t) // 250)

        def update(idx):
            bloque.set_data([x[idx]], [0.05])
            resorte.set_data([-A * 1.35, x[idx]], [0.05, 0.05])
            txt.set_text(f"t = {t[idx]:.2f} s | x = {x[idx]:+.3f} m")
            barras[0].set_height(K[idx])
            barras[1].set_height(U[idx])
            barras[2].set_height(E[idx])
            linea_t.set_xdata([t[idx], t[idx]])
            return bloque, resorte, txt, linea_t, *barras

        self.ani = FuncAnimation(self.fig, update, frames=range(0, len(t), step), interval=25, blit=False)
        self.canvas.draw()

    def mostrar_convergencia(self):
        if self.ani is not None:
            self.ani.event_source.stop()
            self.ani = None
        params = self._leer_params()
        dts = np.array([0.1, 0.05, 0.025, 0.01, 0.005, 0.001])
        rmse_eu, rmse_rk = [], []
        for d in dts:
            p = dict(params, dt=float(d))
            r = run_simulation(p)
            rmse_eu.append(r["rmse_euler"])
            rmse_rk.append(r["rmse_rk4"])

        self.fig.clear()
        ax = self.fig.add_subplot(111)
        ax.loglog(dts, rmse_eu, "o-", color="#C62828", lw=1.8, label="Euler Explícito O(Δt¹)")
        ax.loglog(dts, rmse_rk, "s-", color="#1565C0", lw=1.8, label="Runge-Kutta 4 O(Δt⁴)")
        ax.set_title("Validación Numérica: Convergencia de RMSE Energético vs. Paso Δt", fontsize=11, fontweight="bold")
        ax.set_xlabel("Tamaño de paso Δt (s)", fontsize=10)
        ax.set_ylabel("RMSE Energético (J)", fontsize=10)
        ax.grid(True, which="both", alpha=0.35)
        ax.legend(fontsize=9.5)
        self.canvas.draw()

    def exportar_csv(self):
        if self.resultados is None:
            self.ejecutar_simulacion()
        res = self.resultados
        fname = "resultados_energia_mas_Jacay.csv"
        with open(fname, mode="w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["t_s", "x_an_m", "v_an_m_s", "K_rk4_J", "U_rk4_J", "E_rk4_J", "Error_RK4_J", "E_euler_J"])
            for i in range(len(res["t"])):
                w.writerow([
                    f"{res['t'][i]:.6f}", f"{res['x_an'][i]:.6f}", f"{res['v_an'][i]:.6f}",
                    f"{res['K_rk'][i]:.6f}", f"{res['U_rk'][i]:.6f}", f"{res['E_rk'][i]:.8f}",
                    f"{res['err_abs_rk'][i]:.8e}", f"{res['E_eu'][i]:.6f}"
                ])
        messagebox.showinfo("Exportación Exitosa", f"Datos guardados en:\n{os.path.abspath(fname)}")


def main():
    root = tk.Tk()
    app = SimuladorEnergiaMASApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
