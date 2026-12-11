import os
import csv
import tkinter as tk
from tkinter import ttk, messagebox
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.animation import FuncAnimation
from matplotlib.patches import Rectangle


def run_simulation(params):
    """Calcula cinemática y energías (K, U, E) de un MAS ideal en unidades SI."""
    m = float(params["m"])
    k = float(params["k"])
    A = float(params["A"])
    phi = float(params.get("phi", 0.0))
    t_max = float(params.get("t_max", 10.0))
    dt = float(params.get("dt", 0.02))

    if m <= 0 or k <= 0 or A <= 0:
        raise ValueError("m, k y A deben ser mayores que cero (unidades SI).")
    if t_max <= 0 or dt <= 0 or dt >= t_max:
        raise ValueError("Revisa t_max y dt: deben ser positivos y dt < t_max.")

    omega = np.sqrt(k / m)
    periodo = 2.0 * np.pi / omega
    frecuencia = 1.0 / periodo
    e_max = 0.5 * k * (A ** 2)
    v_max = omega * A
    a_max = (omega ** 2) * A

    t = np.arange(0.0, t_max + dt * 0.5, dt)
    x = A * np.cos(omega * t + phi)
    v = -A * omega * np.sin(omega * t + phi)
    a = -A * (omega ** 2) * np.cos(omega * t + phi)

    K = 0.5 * m * (v ** 2)
    U = 0.5 * k * (x ** 2)
    E = K + U

    error_E = np.abs(E - e_max)
    rmse_E = float(np.sqrt(np.mean((E - e_max) ** 2)))
    max_error_E = float(np.max(error_E))
    conservacion_pct = float(max(0.0, 100.0 * (1.0 - max_error_E / max(e_max, 1e-12))))

    return {
        "params": {"m": m, "k": k, "A": A, "phi": phi, "t_max": t_max, "dt": dt},
        "omega": float(omega),
        "periodo": float(periodo),
        "frecuencia": float(frecuencia),
        "E_max": float(e_max),
        "v_max": float(v_max),
        "a_max": float(a_max),
        "rmse_E": rmse_E,
        "max_error_E": max_error_E,
        "conservacion_pct": conservacion_pct,
        "t": t,
        "x": x,
        "v": v,
        "a": a,
        "K": K,
        "U": U,
        "E": E,
        "error_E": error_E,
    }


def _encontrar_picos_locales(valores):
    """Devuelve índices de máximos locales en la serie temporal."""
    n = len(valores)
    if n == 0:
        return np.array([], dtype=int)
    if n == 1:
        return np.array([0], dtype=int)

    picos = []
    if valores[0] >= valores[1]:
        picos.append(0)
    for i in range(1, n - 1):
        if valores[i] >= valores[i - 1] and valores[i] >= valores[i + 1]:
            picos.append(i)
    if valores[-1] >= valores[-2]:
        picos.append(n - 1)
    return np.array(picos, dtype=int)


def clasificar_estado_fisico(xi, ki, ui, A, e_max, es_k_max=False, es_u_max=False):
    if es_u_max and (not es_k_max or ui >= ki):
        return "U máx"
    if es_k_max:
        return "K máx"

    tol_e = max(e_max * 0.03, 1e-6)
    ratio_a = abs(xi) / max(A, 1e-9)
    if abs(ui - e_max) <= tol_e or ratio_a >= 0.96:
        return "U máx"
    if abs(ki - e_max) <= tol_e or ratio_a <= 0.04:
        return "K máx"
    if ui > ki:
        return "Predomina U"
    return "Predomina K"


def exportar_csv(data, filepath):
    with open(filepath, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["t_s", "x_m", "v_m_s", "a_m_s2", "K_J", "U_J", "E_J", "error_E_J", "estado_fisico"])
        A = data["params"]["A"]
        e_max = data["E_max"]
        for ti, xi, vi, ai, ki, ui, ei, erri in zip(
            data["t"], data["x"], data["v"], data["a"],
            data["K"], data["U"], data["E"], data["error_E"]
        ):
            estado = clasificar_estado_fisico(xi, ki, ui, A, e_max)
            writer.writerow([
                f"{ti:.6f}", f"{xi:.6f}", f"{vi:.6f}", f"{ai:.6f}",
                f"{ki:.8f}", f"{ui:.8f}", f"{ei:.8f}", f"{erri:.3e}", estado
            ])


class SimuladorMASVertical:
    PALETA = {
        "bg_main": "#0B1120",
        "bg_panel": "#111827",
        "bg_plot": "#0F172A",
        "bg_entry": "#1E293B",
        "border": "#38BDF8",
        "border_soft": "#334155",
        "text_main": "#F8FAFC",
        "text_muted": "#94A3B8",
        "accent": "#38BDF8",
        "accent_hover": "#0284C7",
        "k_color": "#F59E0B",
        "u_color": "#60A5FA",
        "e_color": "#F8FAFC",
        "x_color": "#34D399",
        "emax_line": "#A78BFA",
        "marker": "#FB7185",
    }

    MAX_DRAG_A = 0.50
    PASOS_PARAMETROS = {
        "m": 0.1,
        "k": 1.0,
        "A": 0.02,
        "phi": 0.25,
        "t_max": 1.0,
    }

    def __init__(self, root):
        self.root = root
        self.root.title("Energía en MAS sincronizada (Vertical Interactivo) — Física II")
        self.root.geometry("1320x760")
        self.root.minsize(1080, 650)
        self.root.configure(bg=self.PALETA["bg_main"])

        self.anim = None
        self.is_paused = False
        self.is_dragging = False
        self.current_data = None
        self.current_x_pos = -0.25
        self.limite_y = 0.65
        self._last_ui_update = -1
        self.btn_pausa = None

        self._configurar_estilos()
        self._build_ui()
        self._conectar_eventos_raton()
        self.actualizar_simulacion()

    def _configurar_estilos(self):
        p = self.PALETA
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "Treeview",
            background="#162033",
            foreground="#F8FAFC",
            fieldbackground="#162033",
            bordercolor=p["border_soft"],
            rowheight=21,
            font=("Segoe UI", 9),
        )
        style.configure(
            "Treeview.Heading",
            background="#1E293B",
            foreground="#38BDF8",
            bordercolor=p["border_soft"],
            font=("Segoe UI", 9, "bold"),
        )
        style.map("Treeview", background=[("selected", "#0369A1")], foreground=[("selected", "#FFFFFF")])

    def _ajustar_parametro(self, key, signo):
        paso = self.PASOS_PARAMETROS.get(key, 0.1)
        try:
            actual = float(self.vars[key].get())
        except ValueError:
            actual = 0.0

        nuevo = actual + signo * paso
        if key in ("m", "k", "A", "t_max"):
            minimo = 0.02 if key == "A" else 0.1
            nuevo = max(minimo, nuevo)

        if key == "A":
            self.vars[key].set(f"{nuevo:.3f}")
        elif key == "phi":
            self.vars[key].set(f"{nuevo:.4f}")
        else:
            self.vars[key].set(f"{nuevo:.2f}")

        self.actualizar_simulacion()

    def _build_ui(self):
        p = self.PALETA
        main_frame = tk.Frame(self.root, bg=p["bg_main"])
        main_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        left_holder = tk.Frame(main_frame, bg=p["bg_main"], width=265)
        left_holder.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
        left_holder.pack_propagate(False)

        left_panel = tk.LabelFrame(
            left_holder,
            text="Parámetros SI y Análisis",
            bg=p["bg_panel"],
            fg=p["accent"],
            font=("Segoe UI", 10, "bold"),
            bd=1,
            relief=tk.SOLID,
            padx=8,
            pady=6,
        )
        left_panel.pack(fill=tk.BOTH, expand=True)

        tk.Label(
            left_panel,
            text="Arrastra la masa azul o usa - / +.",
            bg=p["bg_panel"],
            fg=p["x_color"],
            font=("Segoe UI", 9, "bold"),
            justify=tk.LEFT,
            wraplength=235,
        ).pack(anchor=tk.W, pady=(0, 6))

        self.vars = {
            "m": tk.StringVar(value="1.00"),
            "k": tk.StringVar(value="16.00"),
            "A": tk.StringVar(value="0.250"),
            "phi": tk.StringVar(value="3.1416"),
            "t_max": tk.StringVar(value="10.00"),
        }

        campos = [
            ("m [kg]:", "m"),
            ("k [N/m]:", "k"),
            ("A [m]:", "A"),
            ("φ [rad]:", "phi"),
            ("t_max [s]:", "t_max"),
        ]

        for label_txt, key in campos:
            row = tk.Frame(left_panel, bg=p["bg_panel"])
            row.pack(fill=tk.X, pady=2)
            tk.Label(
                row,
                text=label_txt,
                bg=p["bg_panel"],
                fg=p["text_main"],
                font=("Segoe UI", 9),
                anchor=tk.W,
            ).pack(side=tk.LEFT)

            ctrl_box = tk.Frame(row, bg=p["bg_panel"])
            ctrl_box.pack(side=tk.RIGHT)

            tk.Button(
                ctrl_box,
                text="-",
                width=2,
                bg="#1E293B",
                fg=p["text_main"],
                activebackground="#334155",
                activeforeground="#FFFFFF",
                relief=tk.FLAT,
                font=("Segoe UI", 8, "bold"),
                command=lambda k_name=key: self._ajustar_parametro(k_name, -1),
            ).pack(side=tk.LEFT, padx=(0, 2))

            tk.Entry(
                ctrl_box,
                textvariable=self.vars[key],
                width=7,
                justify=tk.RIGHT,
                bg=p["bg_entry"],
                fg=p["text_main"],
                insertbackground=p["text_main"],
                relief=tk.FLAT,
                font=("Segoe UI", 9),
            ).pack(side=tk.LEFT)

            tk.Button(
                ctrl_box,
                text="+",
                width=2,
                bg="#1E293B",
                fg=p["text_main"],
                activebackground="#334155",
                activeforeground="#FFFFFF",
                relief=tk.FLAT,
                font=("Segoe UI", 8, "bold"),
                command=lambda k_name=key: self._ajustar_parametro(k_name, 1),
            ).pack(side=tk.LEFT, padx=(2, 0))

        tk.Frame(left_panel, bg=p["border_soft"], height=1).pack(fill=tk.X, pady=6)
        tk.Label(
            left_panel,
            text="Energía Máxima y Conservación",
            bg=p["bg_panel"],
            fg=p["accent"],
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor=tk.W)

        self.lbl_emax = tk.Label(
            left_panel, text="E_máx = 1/2·k·A²: -- J",
            bg=p["bg_panel"], fg=p["text_main"], font=("Segoe UI", 9), anchor=tk.W, justify=tk.LEFT, wraplength=235
        )
        self.lbl_emax.pack(anchor=tk.W, pady=1)

        self.lbl_vmax = tk.Label(
            left_panel, text="v_máx (en x=0): -- m/s",
            bg=p["bg_panel"], fg=p["text_muted"], font=("Segoe UI", 8), anchor=tk.W, justify=tk.LEFT, wraplength=235
        )
        self.lbl_vmax.pack(anchor=tk.W, pady=1)

        self.lbl_amax = tk.Label(
            left_panel, text="a_máx (en ±A): -- m/s²",
            bg=p["bg_panel"], fg=p["text_muted"], font=("Segoe UI", 8), anchor=tk.W, justify=tk.LEFT, wraplength=235
        )
        self.lbl_amax.pack(anchor=tk.W, pady=1)

        self.lbl_cons = tk.Label(
            left_panel, text="Conservación E: -- % | ΔE_máx: --",
            bg=p["bg_panel"], fg=p["text_muted"], font=("Segoe UI", 8), anchor=tk.W, justify=tk.LEFT, wraplength=235
        )
        self.lbl_cons.pack(anchor=tk.W, pady=1)

        tk.Frame(left_panel, bg=p["border_soft"], height=1).pack(fill=tk.X, pady=6)
        tk.Label(
            left_panel,
            text="Lectura en Tiempo Real",
            bg=p["bg_panel"],
            fg=p["accent"],
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor=tk.W)

        self.lbl_inst = tk.Label(
            left_panel, text="t = 0.00 s | x = -- m",
            bg=p["bg_panel"], fg=p["text_main"], font=("Segoe UI", 9), anchor=tk.W, justify=tk.LEFT, wraplength=235
        )
        self.lbl_inst.pack(anchor=tk.W, pady=1)

        self.lbl_ku = tk.Label(
            left_panel, text="K = -- J | U = -- J",
            bg=p["bg_panel"], fg=p["text_main"], font=("Segoe UI", 9), anchor=tk.W, justify=tk.LEFT, wraplength=235
        )
        self.lbl_ku.pack(anchor=tk.W, pady=1)

        self.lbl_fase_fisica = tk.Label(
            left_panel, text="Estado: --",
            bg=p["bg_panel"], fg=p["x_color"], font=("Segoe UI", 9, "bold"), anchor=tk.W, justify=tk.LEFT, wraplength=235
        )
        self.lbl_fase_fisica.pack(anchor=tk.W, pady=2)

        tk.Frame(left_panel, bg=p["border_soft"], height=1).pack(fill=tk.X, pady=6)

        tk.Button(
            left_panel, text="Simular / Aplicar Valores",
            bg="#0369A1", fg="#FFFFFF", activebackground=p["accent_hover"], activeforeground="#FFFFFF",
            relief=tk.FLAT, font=("Segoe UI", 9, "bold"), pady=4, command=self.actualizar_simulacion
        ).pack(fill=tk.X, pady=2)

        self.btn_pausa = tk.Button(
            left_panel, text="Pausar Animación",
            bg="#1E293B", fg=p["text_main"], activebackground="#334155", activeforeground="#FFFFFF",
            relief=tk.FLAT, font=("Segoe UI", 9), pady=4, command=self.toggle_animacion
        ).pack(fill=tk.X, pady=2)

        tk.Button(
            left_panel, text="Exportar CSV",
            bg="#1E293B", fg=p["text_main"], activebackground="#334155", activeforeground="#FFFFFF",
            relief=tk.FLAT, font=("Segoe UI", 9), pady=4, command=self.guardar_csv
        ).pack(fill=tk.X, pady=2)

        right_panel = tk.Frame(main_frame, bg=p["bg_main"])
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        right_panel.grid_rowconfigure(0, weight=3)
        right_panel.grid_rowconfigure(1, weight=2)
        right_panel.grid_columnconfigure(0, weight=1)

        plots_frame = tk.Frame(right_panel, bg=p["bg_main"])
        plots_frame.grid(row=0, column=0, sticky="nsew")

        self.fig = plt.Figure(figsize=(9.5, 4.2), dpi=100, facecolor=p["bg_main"])
        gs = self.fig.add_gridspec(2, 2, width_ratios=[0.75, 1.5], height_ratios=[1.0, 1.15], hspace=0.45, wspace=0.25)

        self.ax_anim = self.fig.add_subplot(gs[:, 0])
        self.ax_xt = self.fig.add_subplot(gs[0, 1])
        self.ax_energy = self.fig.add_subplot(gs[1, 1])

        self.canvas = FigureCanvasTkAgg(self.fig, master=plots_frame)
        self.canvas.get_tk_widget().configure(bg=p["bg_main"], highlightthickness=0)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        table_box = tk.LabelFrame(
            right_panel,
            text="Resultados desde t = 0 s (Tiempos en ±A y Máximos de K y U)",
            bg=p["bg_panel"],
            fg=p["x_color"],
            font=("Segoe UI", 10, "bold"),
            bd=1,
            relief=tk.SOLID,
            padx=6,
            pady=4,
        )
        table_box.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        table_box.grid_rowconfigure(0, weight=1)
        table_box.grid_columnconfigure(0, weight=1)

        cols = ("t", "x", "ratio_A", "v", "K", "U", "E", "estado")
        self.tree = ttk.Treeview(table_box, columns=cols, show="headings", height=6)

        headers = {
            "t": "t [s]",
            "x": "x [m]",
            "ratio_A": "|x|/A [%]",
            "v": "v [m/s]",
            "K": "K [J]",
            "U": "U [J]",
            "E": "E [J]",
            "estado": "Qué pasa en el sistema",
        }
        widths = {
            "t": 65,
            "x": 75,
            "ratio_A": 72,
            "v": 75,
            "K": 78,
            "U": 78,
            "E": 82,
            "estado": 150,
        }

        for c in cols:
            self.tree.heading(c, text=headers[c])
            anchor = tk.W if c == "estado" else tk.E
            self.tree.column(c, width=widths[c], anchor=anchor)

        scrollbar = ttk.Scrollbar(table_box, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

    def _estilizar_ejes(self):
        p = self.PALETA
        for ax in (self.ax_anim, self.ax_xt, self.ax_energy):
            ax.set_facecolor(p["bg_plot"])
            ax.tick_params(colors=p["text_muted"], labelsize=8)
            ax.xaxis.label.set_color(p["text_muted"])
            ax.yaxis.label.set_color(p["text_muted"])
            ax.title.set_color(p["text_main"])
            for spine in ax.spines.values():
                spine.set_color(p["border_soft"])

    def _conectar_eventos_raton(self):
        self.canvas.mpl_connect("button_press_event", self._on_press)
        self.canvas.mpl_connect("motion_notify_event", self._on_motion)
        self.canvas.mpl_connect("button_release_event", self._on_release)

    def _on_press(self, event):
        if event.inaxes != self.ax_anim or event.ydata is None or event.xdata is None:
            return
        if abs(event.xdata) <= 0.35 and abs(event.ydata - self.current_x_pos) <= 0.14:
            self.is_dragging = True
            if self.anim is not None and self.anim.event_source is not None:
                self.anim.event_source.stop()
            self.lbl_fase_fisica.config(text="Estado: Ajustando posición")

    def _on_motion(self, event):
        if not self.is_dragging or event.inaxes != self.ax_anim or event.ydata is None:
            return

        y_clamped = float(np.clip(event.ydata, -self.MAX_DRAG_A, self.MAX_DRAG_A))
        if abs(y_clamped) < 0.02:
            y_clamped = 0.02 if y_clamped >= 0 else -0.02

        self.current_x_pos = y_clamped
        A_nueva = abs(y_clamped)
        phi_nueva = 0.0 if y_clamped >= 0 else np.pi

        self.vars["A"].set(f"{A_nueva:.3f}")
        self.vars["phi"].set(f"{phi_nueva:.4f}")

        try:
            k_val = float(self.vars["k"].get())
            u_inst = 0.5 * k_val * (y_clamped ** 2)
            self.lbl_emax.config(text=f"E_máx = 1/2·k·A²: {u_inst:.4f} J")
            self.lbl_inst.config(text=f"t = 0.00 s | x0 = {y_clamped:+.3f} m")
            self.lbl_ku.config(text=f"K = 0.0000 J | U = {u_inst:.4f} J")
        except ValueError:
            pass

        self._dibujar_resorte_vertical(y_clamped)
        self.canvas.draw_idle()

    def _on_release(self, event):
        if not self.is_dragging:
            return
        self.is_dragging = False
        self.actualizar_simulacion()

    def _dibujar_resorte_vertical(self, y_masa):
        techo_y = self.limite_y - 0.06
        tope_bloque = y_masa + 0.065
        n_espiras = 14
        ys = np.linspace(techo_y, tope_bloque, n_espiras)
        xs = np.zeros_like(ys)
        xs[2:-2] = np.where(np.arange(2, n_espiras - 2) % 2 == 0, 0.14, -0.14)

        self.resorte_line.set_data(xs, ys)
        self.bloque_patch.set_x(-0.18)
        self.bloque_patch.set_y(y_masa - 0.065)
        self.masa_texto.set_position((0.0, y_masa))

    def _poblar_tabla_resultados(self, data):
        for item in self.tree.get_children():
            self.tree.delete(item)

        t = data["t"]
        x = data["x"]
        v = data["v"]
        K = data["K"]
        U = data["U"]
        E = data["E"]
        A = data["params"]["A"]
        e_max = data["E_max"]

        n = len(t)
        base_indices = np.linspace(0, n - 1, min(10, n), dtype=int)
        k_max_indices = _encontrar_picos_locales(K)
        u_max_indices = _encontrar_picos_locales(U)

        extremos_a_indices = _encontrar_picos_locales(np.abs(x))

        k_set = set(int(i) for i in k_max_indices[:8])
        u_set = set(int(i) for i in u_max_indices[:8])
        ext_set = set(int(i) for i in extremos_a_indices[:8])

        indices_ordenados = sorted(
            set([0] + [int(i) for i in base_indices]) | k_set | u_set | ext_set
        )

        for idx in indices_ordenados:
            xi = float(x[idx])
            ki = float(K[idx])
            ui = float(U[idx])
            ratio_pct = (abs(xi) / max(A, 1e-9)) * 100.0
            estado = clasificar_estado_fisico(
                xi, ki, ui, A, e_max,
                es_k_max=(idx in k_set),
                es_u_max=(idx in (u_set | ext_set)),
            )
            self.tree.insert(
                "",
                tk.END,
                values=(
                    f"{t[idx]:.2f}",
                    f"{xi:+.3f}",
                    f"{ratio_pct:5.1f} %",
                    f"{v[idx]:+.3f}",
                    f"{ki:.4f}",
                    f"{ui:.4f}",
                    f"{E[idx]:.4f}",
                    estado,
                ),
            )
        self.tree.update_idletasks()

    def _leer_parametros(self):
        try:
            return {
                "m": float(self.vars["m"].get()),
                "k": float(self.vars["k"].get()),
                "A": float(self.vars["A"].get()),
                "phi": float(self.vars["phi"].get()),
                "t_max": float(self.vars["t_max"].get()),
                "dt": 0.02,
            }
        except ValueError as exc:
            raise ValueError("Ingresa valores numéricos válidos para m, k, A, φ y t_max.") from exc

    def actualizar_simulacion(self):
        try:
            params = self._leer_parametros()
            data = run_simulation(params)
        except ValueError as err:
            messagebox.showerror("Parámetros inválidos", str(err))
            return

        p = self.PALETA
        self.current_data = data
        self.is_paused = False
        self._last_ui_update = -1
        if self.btn_pausa is not None:
            self.btn_pausa.config(text="Pausar Animación")

        self.lbl_emax.config(text=f"E_máx = 1/2·k·A²: {data['E_max']:.4f} J")
        self.lbl_vmax.config(text=f"v_máx (en x=0): {data['v_max']:.3f} m/s")
        self.lbl_amax.config(text=f"a_máx (en ±A): {data['a_max']:.3f} m/s²")
        self.lbl_cons.config(
            text=f"Conservación E: {data['conservacion_pct']:.2f} % | ΔE_máx: {data['max_error_E']:.1e} J"
        )

        self._poblar_tabla_resultados(data)

        if self.anim is not None and self.anim.event_source is not None:
            self.anim.event_source.stop()

        t = data["t"]
        x = data["x"]
        K = data["K"]
        U = data["U"]
        E = data["E"]
        A = data["params"]["A"]
        e_max = data["E_max"]

        self.ax_anim.clear()
        self._estilizar_ejes()
        self.limite_y = max(A * 1.45, self.MAX_DRAG_A + 0.16)
        self.ax_anim.set_xlim(-0.65, 0.65)
        self.ax_anim.set_ylim(-self.limite_y, self.limite_y)
        self.ax_anim.set_xticks([])
        self.ax_anim.set_ylabel("Desplazamiento x [m]")
        self.ax_anim.set_title("Oscilador Vertical (Arrastra y suelta)", fontsize=9, fontweight="bold")

        techo_y = self.limite_y - 0.06
        self.ax_anim.plot([-0.42, 0.42], [techo_y, techo_y], color="#CBD5E1", lw=3.0)

        self.ax_anim.axhline(0.0, color="#64748B", linestyle="--", lw=0.9)
        self.ax_anim.text(0.44, 0.0, "x=0 (K máx)", color=p["text_main"], fontsize=7, va="center")

        self.ax_anim.axhline(A, color=p["x_color"], linestyle=":", lw=0.9, alpha=0.8)
        self.ax_anim.text(0.44, A, "+A (U=E_máx)", color=p["x_color"], fontsize=7, va="center")

        self.ax_anim.axhline(-A, color=p["x_color"], linestyle=":", lw=0.9, alpha=0.8)
        self.ax_anim.text(0.44, -A, "-A (U=E_máx)", color=p["x_color"], fontsize=7, va="center")

        self.resorte_line, = self.ax_anim.plot([], [], color="#CBD5E1", lw=1.8)
        self.bloque_patch = Rectangle(
            (-0.18, x[0] - 0.065), 0.36, 0.13,
            facecolor=p["accent"], edgecolor="#E0F2FE", linewidth=1.3
        )
        self.ax_anim.add_patch(self.bloque_patch)
        self.masa_texto = self.ax_anim.text(
            0.0, x[0], f"{data['params']['m']:.1f} kg",
            color="#0B1120", fontsize=8, fontweight="bold", ha="center", va="center"
        )
        self.current_x_pos = float(x[0])
        self._dibujar_resorte_vertical(self.current_x_pos)

        self.ax_xt.clear()
        self._estilizar_ejes()
        self.ax_xt.plot(t, x, color=p["x_color"], lw=1.6, label="Posición x(t)")
        self.ax_xt.axhline(A, color=p["x_color"], linestyle="--", alpha=0.35, lw=0.8)
        self.ax_xt.axhline(0.0, color="#64748B", linestyle=":", alpha=0.5, lw=0.8)
        self.ax_xt.axhline(-A, color=p["x_color"], linestyle="--", alpha=0.35, lw=0.8)
        self.ax_xt.set_title("Posición sincronizada x(t)", fontsize=9, fontweight="bold")
        self.ax_xt.set_xlabel("Tiempo t [s]")
        self.ax_xt.set_ylabel("x [m]")
        self.ax_xt.grid(True, color="#1E293B", alpha=0.9)
        marker_xt, = self.ax_xt.plot([t[0]], [x[0]], "o", color=p["marker"], markersize=6)

        self.ax_energy.clear()
        self._estilizar_ejes()
        self.ax_energy.plot(t, K, label="Cinética K = 1/2mv² [J]", color=p["k_color"], lw=1.6)
        self.ax_energy.plot(t, U, label="Potencial U = 1/2kx² [J]", color=p["u_color"], lw=1.6)
        self.ax_energy.plot(t, E, label="Total E = K + U [J]", color=p["e_color"], linestyle="--", lw=1.9)
        self.ax_energy.axhline(e_max, color=p["emax_line"], linestyle=":", lw=1.1, label="E_máx = 1/2kA²")
        self.ax_energy.set_ylim(-0.05 * max(e_max, 0.1), max(e_max * 1.24, 0.1))
        self.ax_energy.set_title("Intercambio sincronizado: K(t), U(t) y E constante", fontsize=9, fontweight="bold")
        self.ax_energy.set_xlabel("Tiempo t [s]")
        self.ax_energy.set_ylabel("Energía [J]")
        self.ax_energy.legend(
            loc="upper right", ncol=2, fontsize=7.5,
            facecolor=p["bg_panel"], edgecolor=p["border_soft"], labelcolor=p["text_main"]
        )
        self.ax_energy.grid(True, color="#1E293B", alpha=0.9)
        marker_k, = self.ax_energy.plot([t[0]], [K[0]], "o", color=p["k_color"], markersize=5.5)
        marker_u, = self.ax_energy.plot([t[0]], [U[0]], "o", color=p["u_color"], markersize=5.5)
        marker_e, = self.ax_energy.plot([t[0]], [E[0]], "o", color=p["e_color"], markersize=5.5)

        def _update(idx):
            if self.is_dragging:
                return ()
            xi = float(x[idx])
            self.current_x_pos = xi
            self._dibujar_resorte_vertical(xi)

            marker_xt.set_data([t[idx]], [xi])
            marker_k.set_data([t[idx]], [K[idx]])
            marker_u.set_data([t[idx]], [U[idx]])
            marker_e.set_data([t[idx]], [E[idx]])

            if abs(idx - self._last_ui_update) >= 3 or idx == 0:
                self._last_ui_update = idx
                ratio_pct = (abs(xi) / max(A, 1e-9)) * 100.0
                estado = clasificar_estado_fisico(xi, float(K[idx]), float(U[idx]), A, e_max)
                self.lbl_inst.config(text=f"t = {t[idx]:.2f} s | x = {xi:+.3f} m ({ratio_pct:.0f}% A)")
                self.lbl_ku.config(text=f"K = {K[idx]:.4f} J | U = {U[idx]:.4f} J")
                self.lbl_fase_fisica.config(text=f"Estado: {estado}")

            return (
                self.resorte_line, self.bloque_patch, self.masa_texto,
                marker_xt, marker_k, marker_u, marker_e
            )

        self.anim = FuncAnimation(
            self.fig, _update, frames=len(t), interval=30, blit=False, repeat=True
        )
        self.canvas.draw_idle()

    def toggle_animacion(self):
        if self.anim is None or self.anim.event_source is None:
            return
        if not self.is_paused:
            self.anim.event_source.stop()
            self.is_paused = True
            if self.btn_pausa is not None:
                self.btn_pausa.config(text="Reanudar Animación")
        else:
            self.anim.event_source.start()
            self.is_paused = False
            if self.btn_pausa is not None:
                self.btn_pausa.config(text="Pausar Animación")

    def guardar_csv(self):
        if self.current_data is None:
            return
        carpeta = os.path.dirname(os.path.abspath(__file__))
        ruta = os.path.join(carpeta, "resultados_energia_mas_Jacay.csv")
        exportar_csv(self.current_data, ruta)
        messagebox.showinfo("CSV guardado", f"Datos exportados en:\n{ruta}")


def main():
    root = tk.Tk()
    app = SimuladorMASVertical(root)
    root.mainloop()


if __name__ == "__main__":
    main()
