"""SIMULADOR DE RESONANCIA - sistema masa-resorte-amortiguador con excitación periódica.
Archivo principal: main.py   |   Ejecutar:  python main.py
Interfaz: CustomTkinter + Matplotlib. Todos los cálculos están en fisica.py."""
import csv
import math
from collections import deque
from time import perf_counter
from tkinter import filedialog, messagebox
import tkinter as tk

import customtkinter as ctk
import numpy as np
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

import fisica as fs

BG, PAN, PAN2, LN = "#060b1c", "#0d1630", "#121d3d", "#21305a"
TX, MUT, CY, BL, VI = "#e8edff", "#8fa1cc", "#22d3ee", "#3b82f6", "#a78bfa"
OK, WARN, BAD = "#34d399", "#fbbf24", "#f87171"
COLS = [CY, VI, "#60a5fa", OK, WARN, "#f472b6", "#fb923c", "#e2e8f0"]
# clave, etiqueta, unidad, mínimo, máximo, decimales
CT = [("m", "Masa m", "kg", 0.1, 50, 1), ("k", "Constante del resorte k", "N/m", 0.1, 200, 1),
      ("b", "Amortiguamiento b", "N·s/m", 0.01, 30, 2), ("F0", "Fuerza externa F₀", "N", 0.1, 50, 1),
      ("w", "Frecuencia de excitación ω", "rad/s", 0.01, 30, 2)]
DEF = dict(m=10, k=10, b=0.8, F0=7, w=0.8)
EX = dict(m=10, k=10, b=4, F0=7, w=1)
FONT = "Segoe UI"


def mix(a, b, t):
    """Mezcla de colores hex (t=0 -> a, t=1 -> b)."""
    t = max(0.0, min(1.0, t))
    pa, pb = [[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b)]
    return "#%02x%02x%02x" % tuple(int(pa[i] + (pb[i] - pa[i]) * t) for i in range(3))


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.title("Simulador de Resonancia")
        self.geometry("1380x880")
        self.minsize(1120, 740)
        self.configure(fg_color=BG)
        self.P = dict(DEF)
        self.C = None
        self.playing, self.rest, self.t = True, False, 0.0
        self.last = perf_counter()
        self.trail = deque(maxlen=10)
        self.sc = []          # escenarios guardados
        self.sel = {}         # escenario -> BooleanVar
        self._job = None
        for i, b in enumerate((0.2, 0.4, 0.8, 1.6)):
            self.sc.append(dict(id="ABCD"[i], m=10, k=10, F0=7, b=b))
        self.build()
        self.refresh()
        self.tick()

    # ------------------------------------------------------------------ construcción
    def build(self):
        h = ctk.CTkFrame(self, fg_color="transparent")
        h.pack(fill="x", padx=18, pady=(12, 2))
        ctk.CTkLabel(h, text="SIMULADOR DE RESONANCIA", font=(FONT, 30, "bold"), text_color=CY).pack(anchor="w")
        ctk.CTkLabel(h, text="Sistema masa–resorte–amortiguador con excitación periódica",
                     font=(FONT, 14), text_color=TX).pack(anchor="w")
        ctk.CTkLabel(h, text="Explora cómo la frecuencia de excitación y el amortiguamiento modifican la respuesta de un sistema vibratorio.",
                     font=(FONT, 12), text_color=MUT).pack(anchor="w")
        self.tabs = ctk.CTkTabview(self, fg_color=PAN, segmented_button_selected_color=BL,
                                   segmented_button_selected_hover_color=BL, segmented_button_unselected_color=PAN2,
                                   command=self.on_tab)
        self.tabs.pack(fill="both", expand=True, padx=14, pady=(4, 12))
        for n in ("Simulador", "Experimento", "Comparación", "Fundamento"):
            self.tabs.add(n)
        self.build_sim(self.tabs.tab("Simulador"))
        self.build_exp(self.tabs.tab("Experimento"))
        self.build_cmp(self.tabs.tab("Comparación"))
        self.build_fun(self.tabs.tab("Fundamento"))

    def mpl(self, parent):
        fig = Figure(facecolor=PAN, layout="constrained")
        ax = fig.add_subplot(111)
        cv = FigureCanvasTkAgg(fig, master=parent)
        cv.get_tk_widget().configure(bg=PAN, highlightthickness=0)
        return fig, ax, cv

    def style(self, ax, xl, yl):
        ax.set_facecolor("#0a1229")
        for s in ax.spines.values():
            s.set_color(LN)
        ax.tick_params(colors=MUT, labelsize=9)
        ax.grid(color="#1c2a52", lw=0.7)
        ax.set_xlabel(xl, color=MUT, fontsize=10)
        ax.set_ylabel(yl, color=MUT, fontsize=10)

    def btn(self, p, text, cmd, pri=False, **kw):
        return ctk.CTkButton(p, text=text, command=cmd, height=34, corner_radius=9, font=(FONT, 13, "bold" if pri else "normal"),
                             fg_color=BL if pri else PAN2, hover_color=CY if pri else LN,
                             text_color="#04101f" if pri else TX, border_width=0 if pri else 1, border_color=LN, **kw)

    def build_sim(self, tab):
        tab.grid_columnconfigure(1, weight=1)
        tab.grid_rowconfigure(0, weight=1)
        side = ctk.CTkScrollableFrame(tab, width=285, fg_color=PAN2, corner_radius=14, label_text="Parámetros del sistema",
                                      label_font=(FONT, 15, "bold"), label_fg_color=PAN2)
        side.grid(row=0, column=0, sticky="ns", padx=(0, 10))
        self.ent, self.sld, self.err = {}, {}, {}
        for k, lab, u, lo, hi, d in CT:
            ctk.CTkLabel(side, text=lab, font=(FONT, 12), text_color=MUT).pack(anchor="w", pady=(8, 0))
            r = ctk.CTkFrame(side, fg_color="transparent")
            r.pack(fill="x")
            v = tk.StringVar()
            e = ctk.CTkEntry(r, textvariable=v, width=100, fg_color="#0a1229", border_color=LN)
            e.pack(side="left")
            e.bind("<Return>", lambda ev, k=k: self.on_entry(k))
            e.bind("<FocusOut>", lambda ev, k=k: self.on_entry(k))
            ctk.CTkLabel(r, text=u, text_color=MUT, font=(FONT, 12)).pack(side="left", padx=8)
            s = ctk.CTkSlider(side, from_=lo, to=hi, button_color=CY, progress_color=BL,
                              command=lambda val, k=k: self.on_slider(k, val))
            s.pack(fill="x", pady=(4, 0))
            er = ctk.CTkLabel(side, text="", text_color=BAD, font=(FONT, 11), wraplength=250, justify="left")
            er.pack(anchor="w")
            self.ent[k], self.sld[k], self.err[k] = v, s, er
        for txt, cmd, pri in (("Cargar valores de ejemplo", lambda: self.set_all(EX), True), ("Restablecer", lambda: self.set_all(DEF), False),
                              ("Guardar escenario", self.save_sc, False), ("Comparar escenarios", lambda: self.tabs.set("Comparación") or self.on_tab(), False)):
            self.btn(side, txt, cmd, pri).pack(fill="x", pady=4)

        main = ctk.CTkFrame(tab, fg_color="transparent")
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_columnconfigure((0, 1), weight=1)
        main.grid_rowconfigure(3, weight=3)
        main.grid_rowconfigure(4, weight=2)
        kp = ctk.CTkFrame(main, fg_color="transparent")
        kp.grid(row=0, column=0, columnspan=2, sticky="ew")
        kp.grid_columnconfigure(tuple(range(5)), weight=1, uniform="k")
        self.kpi = []
        for i, (t, c) in enumerate((("Frecuencia natural", TX), ("Razón de amortiguamiento", VI), ("Frecuencia resonante", CY),
                                    ("Amplitud máxima", TX), ("Ancho de banda", TX))):
            fr = ctk.CTkFrame(kp, fg_color=PAN2, corner_radius=12)
            fr.grid(row=0, column=i, sticky="ew", padx=3, pady=3)
            ctk.CTkLabel(fr, text=t, font=(FONT, 11), text_color=MUT).pack(anchor="w", padx=10, pady=(6, 0))
            big = ctk.CTkLabel(fr, text="", font=(FONT, 21, "bold"), text_color=c)
            big.pack(anchor="w", padx=10)
            sm = ctk.CTkLabel(fr, text="", font=(FONT, 10), text_color=MUT)
            sm.pack(anchor="w", padx=10, pady=(0, 6))
            self.kpi.append((big, sm))
        self.warn = ctk.CTkLabel(main, text="", text_color=WARN, font=(FONT, 12), anchor="w", justify="left", wraplength=900)
        self.warn.grid(row=1, column=0, columnspan=2, sticky="w", padx=6)
        st = ctk.CTkFrame(main, fg_color=PAN2, corner_radius=12)
        st.grid(row=2, column=0, columnspan=2, sticky="ew", padx=3, pady=3)
        ctk.CTkLabel(st, text="Estado del sistema", font=(FONT, 12, "bold"), text_color=MUT).pack(side="left", padx=12, pady=6)
        self.badge = ctk.CTkLabel(st, text="", font=(FONT, 15, "bold"), corner_radius=14, padx=14)
        self.badge.pack(side="left", padx=6)
        self.stinfo = ctk.CTkLabel(st, text="", font=(FONT, 12), text_color=MUT)
        self.stinfo.pack(side="left", padx=12)
        # animación
        an = ctk.CTkFrame(main, fg_color=PAN2, corner_radius=12)
        an.grid(row=3, column=0, columnspan=2, sticky="nsew", padx=3, pady=3)
        bar = ctk.CTkFrame(an, fg_color="transparent")
        bar.pack(fill="x", padx=8, pady=(6, 0))
        for txt, cmd, pri in (("▶ Iniciar movimiento", self.play, True), ("⏸ Pausar", self.pause, False),
                              ("■ Detener", self.stop, False), ("↻ Reiniciar", self.restart, False)):
            self.btn(bar, txt, cmd, pri, width=150 if pri else 100).pack(side="left", padx=3)
        self.scale = ctk.CTkOptionMenu(bar, values=["Escala: ajustada al pico", "Escala: fija (comparar b)"], width=210,
                                       fg_color=PAN, button_color=LN)
        self.scale.pack(side="right", padx=3)
        self.cv = tk.Canvas(an, bg="#070d1f", highlightthickness=0, height=300)
        self.cv.pack(fill="both", expand=True, padx=8, pady=8)
        # curva de resonancia y respuesta temporal
        rf = ctk.CTkFrame(main, fg_color=PAN2, corner_radius=12)
        rf.grid(row=4, column=0, sticky="nsew", padx=3, pady=3)
        ctk.CTkLabel(rf, text="Curva de resonancia A(ω)  (clic para fijar ω)", font=(FONT, 12, "bold"), text_color=MUT).pack(anchor="w", padx=10, pady=(6, 0))
        self.figr, self.axr, self.cvr = self.mpl(rf)
        self.cvr.get_tk_widget().pack(fill="both", expand=True, padx=4, pady=4)
        self.cvr.mpl_connect("button_press_event", self.click_res)
        self.cvr.mpl_connect("motion_notify_event", lambda e: e.button == 1 and self.click_res(e))
        tf = ctk.CTkFrame(main, fg_color=PAN2, corner_radius=12)
        tf.grid(row=4, column=1, sticky="nsew", padx=3, pady=3)
        th = ctk.CTkFrame(tf, fg_color="transparent")
        th.pack(fill="x")
        ctk.CTkLabel(th, text="Respuesta del sistema en el tiempo  x(t) — F(t)", font=(FONT, 12, "bold"), text_color=MUT).pack(side="left", padx=10, pady=(6, 0))
        self.Tsel = ctk.CTkOptionMenu(th, values=["5", "10", "20", "30"], width=70, fg_color=PAN, button_color=LN)
        self.Tsel.set("10")
        self.Tsel.pack(side="right", padx=8, pady=(6, 0))
        ctk.CTkLabel(th, text="Ventana (s)", font=(FONT, 11), text_color=MUT).pack(side="right")
        self.sco = tk.Canvas(tf, bg="#070d1f", highlightthickness=0)
        self.sco.pack(fill="both", expand=True, padx=8, pady=8)
        self.sync_params()

    def build_exp(self, tab):
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(3, weight=1)
        ctk.CTkLabel(tab, text="Se mantienen constantes m, k y F₀ (del Simulador) y varía solo b.",
                     font=(FONT, 13), text_color=MUT).grid(row=0, column=0, sticky="w", padx=8, pady=(6, 0))
        r = ctk.CTkFrame(tab, fg_color="transparent")
        r.grid(row=1, column=0, sticky="w", padx=8, pady=6)
        self.eb = []
        for i, b in enumerate((0.2, 0.4, 0.8, 1.6)):
            ctk.CTkLabel(r, text=f"b {'ABCD'[i]}:", text_color=MUT).pack(side="left", padx=(8, 2))
            v = tk.StringVar(value=str(b))
            ctk.CTkEntry(r, textvariable=v, width=70, fg_color="#0a1229", border_color=LN).pack(side="left")
            self.eb.append(v)
        self.btn(r, "Ejecutar experimento", self.run_exp, True, width=170).pack(side="left", padx=14)
        self.expmsg = ctk.CTkLabel(r, text="", text_color=BAD)
        self.expmsg.pack(side="left")
        ctk.CTkLabel(tab, text="Resultados", font=(FONT, 14, "bold"), text_color=CY).grid(row=2, column=0, sticky="w", padx=8)
        self.exptab = ctk.CTkTextbox(tab, font=("Consolas", 13), fg_color="#0a1229", wrap="none")
        self.exptab.grid(row=3, column=0, sticky="nsew", padx=8, pady=4)
        ctk.CTkLabel(tab, text="Interpretación de la simulación y validación", font=(FONT, 14, "bold"), text_color=VI).grid(row=4, column=0, sticky="w", padx=8)
        self.expint = ctk.CTkTextbox(tab, font=(FONT, 13), fg_color="#0a1229", height=210, wrap="word")
        self.expint.grid(row=5, column=0, sticky="ew", padx=8, pady=4)
        ex = ctk.CTkFrame(tab, fg_color="transparent")
        ex.grid(row=6, column=0, sticky="w", padx=8, pady=6)
        self.btn(ex, "Exportar CSV", self.export_csv, width=130).pack(side="left", padx=3)
        self.btn(ex, "Copiar tabla", self.copy_tab, width=130).pack(side="left", padx=3)
        self.btn(ex, "Ver curvas comparadas", lambda: self.tabs.set("Comparación") or self.on_tab(), width=190).pack(side="left", padx=3)
        self.exp_rows = []

    def build_cmp(self, tab):
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(1, weight=3)
        tab.grid_rowconfigure(2, weight=1)
        self.chips = ctk.CTkFrame(tab, fg_color="transparent")
        self.chips.grid(row=0, column=0, sticky="ew", padx=8, pady=4)
        self.figc, self.axc, self.cvc = self.mpl(tab)
        self.cvc.get_tk_widget().grid(row=1, column=0, sticky="nsew", padx=8, pady=4)
        self.cmptab = ctk.CTkTextbox(tab, font=("Consolas", 12), fg_color="#0a1229", height=150, wrap="none")
        self.cmptab.grid(row=2, column=0, sticky="nsew", padx=8, pady=4)

    def build_fun(self, tab):
        t = ctk.CTkTextbox(tab, font=(FONT, 15), fg_color="#0a1229", wrap="word")
        t.pack(fill="both", expand=True, padx=8, pady=8)
        t.insert("1.0", """Ecuación gobernante
    m x'' + b x' + k x = F₀ cos(ωt)
Segunda ley de Newton: la fuerza externa se reparte entre inercia, amortiguamiento (proporcional a la velocidad) y resorte (proporcional al desplazamiento).

Frecuencia natural
    ωn = √(k/m)
Frecuencia a la que oscilaría libremente el sistema sin amortiguamiento ni fuerza externa.

Razón de amortiguamiento
    ζ = b / (2√(km))
Compara b con el amortiguamiento crítico. Solo si ζ < 1/√2 aparece un pico de resonancia.

Amplitud de respuesta
    A(ω) = F₀ / √[(k − mω²)² + (bω)²]
Amplitud del movimiento estacionario para cada frecuencia de excitación: es la curva de resonancia.

Frecuencia resonante (caso subamortiguado)
    ωr = √(k/m − b²/(2m²))
Frecuencia donde A(ω) es máxima. Siempre es menor que ωn y se aleja de ella al aumentar b. Si el radicando es negativo, no hay pico.

Ancho de banda
    A(ω₁) = A(ω₂) = Amax/√2   →   Δω = ω₂ − ω₁
Intervalo entre los puntos de potencia mitad. Se resuelve de forma exacta (cuadrática en ω²).

Respuesta temporal estacionaria
    x(t) = A cos(ωt − φ),   φ = atan2(bω, k − mω²)
La masa oscila a la frecuencia de la fuerza, con amplitud A y un retraso de fase φ. Es la x(t) que usan la animación, la gráfica temporal y la tabla.
""")
        t.configure(state="disabled")

    # ------------------------------------------------------------------ parámetros
    def sync_params(self):
        for k, lab, u, lo, hi, d in CT:
            self.ent[k].set(f"{self.P[k]:.{d}f}")
            self.sld[k].set(self.P[k])
            self.err[k].configure(text="")

    def on_slider(self, k, val):
        d = next(c[5] for c in CT if c[0] == k)
        self.P[k] = float(val)
        self.ent[k].set(f"{self.P[k]:.{d}f}")
        self.err[k].configure(text="")
        self.refresh()

    def on_entry(self, k):
        _, lab, u, lo, hi, d = next(c for c in CT if c[0] == k)
        try:
            v = float(self.ent[k].get().replace(",", "."))
            if not (lo <= v <= hi) or not math.isfinite(v):
                raise ValueError
        except ValueError:
            self.err[k].configure(text=f"{lab} debe ser un número entre {lo} y {hi} {u}.")
            return
        self.err[k].configure(text="")
        if abs(v - self.P[k]) > 1e-12:
            self.P[k] = v
            self.sld[k].set(v)
            self.refresh()

    def set_all(self, d):
        self.P = dict(d)
        self.sync_params()
        self.refresh()

    def cur(self):
        p = self.P
        return fs.calcular(p["m"], p["k"], p["b"], p["F0"])

    def refresh(self):
        self.C = C = self.cur()
        p = self.P
        v = [(f"ωn = {fs.f(C['wn'])}", "rad/s · √(k/m)"), (f"ζ = {fs.f(C['z'])}", "subamortiguado" if C["z"] < 1 else "crítico / sobreamortiguado"),
             (f"ωr = {fs.f(C['wr'])}", "rad/s" if C["pico"] else "sin pico"),
             (f"Amax = {fs.f(C['Amax'])}", "m" if C["pico"] else "m (en ω→0)"),
             (f"Δω = {fs.f(C['bw'])}", "rad/s" if C["bw"] is not None else "no definido")]
        for (big, sm), (a, b) in zip(self.kpi, v):
            big.configure(text=a)
            sm.configure(text=b)
        w = []
        if not C["pico"]:
            w.append(f"⚠ ζ = {fs.f(C['z'])} ≥ 0.707: ωr no es real y la curva no tiene pico. Se muestra Amax = F₀/k y Δω no está definido.")
        if C["z"] >= 1:
            w.append("⚠ Sistema crítico o sobreamortiguado: no oscila libremente.")
        self.warn.configure(text="\n".join(w))
        txt, lvl = fs.estado(C, p["w"])
        col = (MUT, BL, WARN, OK)[lvl]
        self.badge.configure(text=txt, text_color=col, fg_color=mix(PAN2, col, 0.18))
        ref = C["wr"] if C["pico"] else C["wn"]
        A = float(fs.amplitud(p["w"], p["m"], p["k"], p["b"], p["F0"]))
        self.stinfo.configure(text=f"ω/{'ωr' if C['pico'] else 'ωn'} = {p['w'] / ref:.3f}    A(ω) = {fs.f(A)} m    φ = {math.degrees(fs.fase(p['w'], p['m'], p['k'], p['b'])):.1f}°")
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(30, self.plot_res)

    # ------------------------------------------------------------------ curva de resonancia
    def plot_res(self):
        self._job = None
        ax, C, p = self.axr, self.C, self.P
        ax.clear()
        self.style(ax, "Frecuencia angular ω (rad/s)", "Amplitud A(ω) (m)")
        xm = max(2 * C["wn"], p["w"] * 1.15, (C["wr"] or 0) * 1.5)
        w = np.linspace(0, xm, 1500)
        a = fs.amplitud(w, p["m"], p["k"], p["b"], p["F0"])
        ym = C["Amax"] * 1.15
        ax.plot(w, a, color=CY, lw=2.4)
        ax.fill_between(w, a, color=CY, alpha=0.14)
        ax.axvline(C["wn"], color=VI, ls="--", lw=1.1)
        ax.text(C["wn"], ym * 0.96, " ωn", color=VI, fontsize=9, va="top")
        if C["bw"] is not None:
            ax.axvspan(C["lo"], C["hi"], color=VI, alpha=0.2)
            ax.hlines(C["Amax"] / math.sqrt(2), C["lo"], C["hi"], colors=VI, ls="--", lw=1.1)
            ax.text((C["lo"] + C["hi"]) / 2, C["Amax"] / math.sqrt(2), f"Δω={fs.f(C['bw'], 3)}", color=VI, fontsize=8, ha="center", va="bottom")
        if C["pico"]:
            ax.axvline(C["wr"], color=CY, ls=":", lw=1.1)
            ax.plot(C["wr"], C["Amax"], "o", color=CY, ms=9, mec="white")
            left = C["wr"] > xm * 0.7
            ax.annotate(f"Amplitud máxima\n{fs.f(C['Amax'])} m", (C["wr"], C["Amax"]), xytext=(-10 if left else 10, -26), textcoords="offset points",
                        color=TX, fontsize=9, ha="right" if left else "left")
            ax.text(C["wr"], ym * 0.02, " Frecuencia resonante", color=CY, fontsize=8, rotation=90, va="bottom", ha="right" if left else "left")
        ax.axvline(p["w"], color="white", lw=1.4)
        ax.plot(p["w"], float(fs.amplitud(p["w"], p["m"], p["k"], p["b"], p["F0"])), "o", color="white", ms=7)
        ax.set_xlim(0, xm)
        ax.set_ylim(0, ym)
        self.cvr.draw_idle()

    def click_res(self, e):
        if e.inaxes is self.axr and e.xdata is not None:
            lo, hi = 0.01, 30
            self.P["w"] = max(lo, min(hi, float(e.xdata)))
            self.sync_params()
            self.refresh()

    # ------------------------------------------------------------------ control de animación
    def play(self):
        if self.rest:
            self.t = 0.0
        self.rest, self.playing = False, True

    def pause(self):
        self.playing = False

    def stop(self):
        self.playing, self.rest, self.t = False, True, 0.0
        self.trail.clear()

    def restart(self):
        self.t, self.rest, self.playing = 0.0, False, True
        self.trail.clear()

    # ------------------------------------------------------------------ bucle de animación
    def tick(self):
        now = perf_counter()
        dt = min(0.05, now - self.last)
        self.last = now
        if self.playing and not self.rest:
            self.t += dt
        if self.tabs.get() == "Simulador":
            self.draw_anim()
            self.draw_scope()
        self.after(16, self.tick)

    def motion(self):
        p = self.P
        A = float(fs.amplitud(p["w"], p["m"], p["k"], p["b"], p["F0"]))
        return A, fs.fase(p["w"], p["m"], p["k"], p["b"])

    def draw_anim(self):
        c = self.cv
        W, H = c.winfo_width(), c.winfo_height()
        if W < 80 or H < 80:
            return
        c.delete("all")
        p, C, t = self.P, self.C, self.t
        A, ph = self.motion()
        w = p["w"]
        xt = 0 if self.rest else A * math.cos(w * t - ph)
        sn = 0 if self.rest else math.sin(w * t - ph)
        Ft = 0 if self.rest else p["F0"] * math.cos(w * t)
        wall, cy, half = 34, H * 0.50, 36
        Mx = min(190, W * 0.27)
        eq = wall + (W - wall) * 0.52
        if self.scale.get().startswith("Escala: ajustada"):
            px = Mx * xt / C["Amax"]
        else:
            px = Mx * math.tanh(xt / (6 * p["F0"] / p["k"]))
        px = max(-Mx, min(Mx, px))
        bx = eq + px
        xl = bx - half
        lvl = fs.estado(C, w)[1]
        # fondo: cuadrícula tenue
        for gx in range(0, W, 40):
            c.create_line(gx, 0, gx, H, fill="#0b1530")
        for gy in range(0, H, 40):
            c.create_line(0, gy, W, gy, fill="#0b1530")
        # pared
        c.create_rectangle(0, cy - 110, wall - 8, cy + 110, fill="#16244a", outline="")
        for y in range(int(cy - 110), int(cy + 110), 14):
            c.create_line(wall - 8, y, wall - 22, y + 14, fill="#3b4f8a")
        c.create_line(wall - 8, cy + half + 10, W, cy + half + 10, fill="#2a3b6b", width=2)
        # equilibrio
        c.create_line(eq, cy - 100, eq, cy + half + 56, fill="#4a5f9a", dash=(5, 4))
        c.create_text(eq, cy - 108, text="equilibrio (x = 0)", fill=MUT, font=(FONT, 9))
        # anillos de resonancia (pulso)
        if lvl >= 2 and not self.rest:
            for i in range(3):
                ph_r = ((t * 0.9) + i / 3) % 1.0
                r = half + 10 + ph_r * 70
                col = mix("#070d1f", OK if lvl == 3 else WARN, (1 - ph_r) * 0.8)
                c.create_oval(bx - r, cy - r, bx + r, cy + r, outline=col, width=2)
        # estela
        self.trail.append(px)
        n = len(self.trail)
        for i, tp in enumerate(self.trail):
            if i < n - 1:
                c.create_rectangle(eq + tp - half, cy - half, eq + tp + half, cy + half, outline=mix("#070d1f", BL, (i / n) * 0.45), width=2)
        # resorte (color según deformación)
        strain = abs(px) / Mx
        col = mix(CY, WARN, strain)
        ys, nz = cy - 20, 16
        a0, b0 = wall - 8 + 14, xl - 14
        pts = [wall - 8, ys, a0, ys]
        for i in range(nz):
            pts += [a0 + (b0 - a0) * (i + 0.5) / nz, ys + (11 if i % 2 else -11)]
        pts += [b0, ys, xl, ys]
        c.create_line(*pts, fill=mix(col, "#070d1f", 0.65), width=7)
        c.create_line(*pts, fill=col, width=2.5, joinstyle="round")
        # amortiguador (brilla con la velocidad)
        yd = cy + 20
        xc = wall - 8 + (xl - wall + 8) * 0.55
        xp = wall - 8 + (xc - wall + 8) * 0.6
        heat = abs(sn)
        dc = mix("#5b3fb8", "#f5d0fe", heat)
        c.create_rectangle(wall - 8, yd - 11, xc, yd + 11, outline=dc, width=3)
        c.create_line(xc, yd, xl, yd, fill=dc, width=3)
        c.create_line(xp, yd - 8, xp, yd + 8, fill=dc, width=4)
        c.create_text(wall + 18, cy - 38, text="k", fill=MUT, font=(FONT, 10, "italic"))
        c.create_text(wall + 18, cy + 46, text="b", fill=MUT, font=(FONT, 10, "italic"))
        # masa con halo
        for i in range(4, 0, -1):
            c.create_rectangle(xl - i * 3, cy - half - i * 3, bx + half + i * 3, cy + half + i * 3,
                               outline=mix("#070d1f", CY, 0.12 + (0.12 * (4 - i)) + 0.3 * strain), width=1)
        c.create_rectangle(xl, cy - half, bx + half, cy + half, fill="#1d4ed8", outline="#93c5fd", width=2)
        c.create_rectangle(xl + 4, cy - half + 4, bx + half - 4, cy - half + 16, fill="#3b82f6", outline="")
        c.create_text(bx, cy + 4, text=f"m = {p['m']:.1f} kg", fill="white", font=(FONT, 11, "bold"))
        # fuerza externa
        ln = 110 * math.sqrt(p["F0"] / 50) * (0 if self.rest else math.cos(w * t))
        fy = cy - half - 30
        if abs(ln) > 2:
            c.create_line(bx, fy, bx + ln, fy, fill="#c4b5fd", width=4, arrow=tk.LAST, arrowshape=(12, 14, 6))
        c.create_text(bx, fy - 16, text=f"F(t) = {Ft:.2f} N", fill="#c4b5fd", font=(FONT, 10, "bold"))
        # desplazamiento
        dy = cy + half + 36
        c.create_line(eq, dy, bx, dy, fill=CY, width=2, arrow=tk.LAST)
        c.create_text((eq + bx) / 2, dy + 14, text=f"x(t) = {fs.f(xt)} m", fill=CY, font=(FONT, 10, "bold"))
        estado = "detenido" if self.rest else ("en movimiento" if self.playing else "pausado")
        c.create_text(wall + 4, H - 10, anchor="w", fill=MUT, font=(FONT, 9), text=f"t = {t:.2f} s  ·  {estado}")
        if self.scale.get().startswith("Escala: fija") and abs(px) >= Mx - 1:
            c.create_text(W - 10, H - 10, anchor="e", fill=WARN, font=(FONT, 9), text="fuera de escala")

    def draw_scope(self):
        c = self.sco
        W, H = c.winfo_width(), c.winfo_height()
        if W < 120 or H < 80:
            return
        c.delete("all")
        p, t = self.P, self.t
        A, ph = self.motion()
        T = float(self.Tsel.get())
        L, R, Tp, B = 54, 12, 12, 26
        pw, phh = W - L - R, H - Tp - B
        ym = max(A * 1.3, 1e-12)
        yy = lambda v: Tp + phh * (1 - (v + ym) / (2 * ym))
        for i in range(5):
            gy = Tp + phh * i / 4
            c.create_line(L, gy, L + pw, gy, fill="#13204a")
            c.create_text(L - 5, gy, text=f"{ym - 2 * ym * i / 4:.2g}", anchor="e", fill=MUT, font=(FONT, 8))
        for i in range(6):
            gx = L + pw * i / 5
            c.create_line(gx, Tp, gx, Tp + phh, fill="#13204a")
            c.create_text(gx, Tp + phh + 12, text=f"{t - T + T * i / 5:.1f}", fill=MUT, font=(FONT, 8))
        c.create_text(L + pw / 2, H - 4, text="Tiempo (s)", fill=MUT, font=(FONT, 8))
        c.create_text(10, Tp + phh / 2, text="x (m)", fill=MUT, font=(FONT, 8), angle=90)
        for s in (A, -A):
            c.create_line(L, yy(s), L + pw, yy(s), fill="#4c3d8f", dash=(4, 4))
        if self.rest:
            c.create_line(L, yy(0), L + pw, yy(0), fill=CY, width=2)
            return
        t0 = t - T
        ts = np.linspace(max(0.0, t0), t, 320)
        if len(ts) < 2:
            return
        X = lambda tt: L + (tt - t0) / T * pw
        xs = A * np.cos(p["w"] * ts - ph)
        Fs = A * 0.9 * np.cos(p["w"] * ts)
        fl, xl_ = [], []
        for tt, a_, f_ in zip(ts, xs, Fs):
            fl += [X(tt), yy(f_)]
            xl_ += [X(tt), yy(a_)]
        c.create_line(*fl, fill="#7c6bd6", width=1.5)
        c.create_line(*xl_, fill="#0e7490", width=6)
        c.create_line(*xl_, fill=CY, width=2.5)
        c.create_oval(xl_[-2] - 5, xl_[-1] - 5, xl_[-2] + 5, xl_[-1] + 5, fill="white", outline=CY, width=2)
        c.create_text(L + 8, Tp + 6, anchor="w", text="— x(t)", fill=CY, font=(FONT, 9, "bold"))
        c.create_text(L + 70, Tp + 6, anchor="w", text="— F(t) (escala relativa)", fill="#9a8cf0", font=(FONT, 9))

    # ------------------------------------------------------------------ escenarios / experimento
    def save_sc(self):
        ids = [s["id"] for s in self.sc]
        nid = next((c for c in "ABCDEFGH" if c not in ids), None)
        if nid is None:
            messagebox.showinfo("Escenarios", "Máximo 8 escenarios. Elimina uno en la pestaña Comparación.")
            return
        p = self.P
        self.sc.append(dict(id=nid, m=p["m"], k=p["k"], F0=p["F0"], b=p["b"]))
        messagebox.showinfo("Escenarios", f"Escenario {nid} guardado (b = {p['b']:.2f} N·s/m).")

    def run_exp(self):
        try:
            bs = [float(v.get().replace(",", ".")) for v in self.eb]
            if any(not (0.01 <= b <= 30) for b in bs):
                raise ValueError
        except ValueError:
            self.expmsg.configure(text="Cada b debe ser un número entre 0.01 y 30 N·s/m.")
            return
        self.expmsg.configure(text="")
        p = self.P
        self.sc = [dict(id="ABCD"[i], m=p["m"], k=p["k"], F0=p["F0"], b=b) for i, b in enumerate(bs)] + [s for s in self.sc if s["id"] not in "ABCD"]
        self.exp_rows = [fs.calcular(s["m"], s["k"], s["b"], s["F0"], f"Escenario {s['id']}") for s in self.sc[:4]]
        val = ["Validación (frecuencia teórica vs. pico de la curva A(ω), 30 000 puntos):"]
        for r in self.exp_rows:
            o = fs.pico_numerico(r["m"], r["k"], r["b"], r["F0"], r["wn"])
            ref = r["wr"]
            d = f"{abs(o - ref) / ref * 100:.3f} %" if (o and ref) else "—"
            dn = f"{abs(o - r['wn']) / r['wn'] * 100:.3f} %" if o else "—"
            val.append(f"  {r['name']}: ωn = {fs.f(r['wn'])}, ωr = {fs.f(ref)}, pico numérico = {fs.f(o)}  (dif. vs ωr: {d}; vs ωn: {dn})")
        self.fill(self.exptab, f"m = {p['m']} kg   k = {p['k']} N/m   F₀ = {p['F0']} N\n\n" + fs.tabla(self.exp_rows))
        self.fill(self.expint, fs.interpretacion(self.exp_rows) + "\n\n" + "\n".join(val))

    @staticmethod
    def fill(box, text):
        box.configure(state="normal")
        box.delete("1.0", "end")
        box.insert("1.0", text)
        box.configure(state="disabled")

    def export_csv(self):
        rows = [fs.calcular(s["m"], s["k"], s["b"], s["F0"], f"Escenario {s['id']}") for s in self.sc]
        if not rows:
            messagebox.showinfo("Exportar", "No hay escenarios para exportar.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", initialfile="resultados_resonancia.csv", filetypes=[("CSV", "*.csv")])
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:
            wr = csv.writer(fh)
            wr.writerow(["Escenario", "m (kg)", "k (N/m)", "F0 (N)", "b (N·s/m)", "wn (rad/s)", "zeta", "wr (rad/s)", "Amax (m)", "dw (rad/s)"])
            for r in rows:
                wr.writerow([r["name"], r["m"], r["k"], r["F0"], r["b"], r["wn"], r["z"], r["wr"] if r["wr"] is not None else "",
                             r["Amax"], r["bw"] if r["bw"] is not None else ""])
        messagebox.showinfo("Exportar", "Archivo guardado.")

    def copy_tab(self):
        rows = [fs.calcular(s["m"], s["k"], s["b"], s["F0"], f"Escenario {s['id']}") for s in self.sc]
        self.clipboard_clear()
        self.clipboard_append(fs.tabla(rows))
        messagebox.showinfo("Copiar", "Tabla copiada al portapapeles.")

    # ------------------------------------------------------------------ comparación
    def on_tab(self):
        if self.tabs.get() == "Comparación":
            self.render_cmp()
        elif self.tabs.get() == "Simulador":
            self.plot_res()

    def render_cmp(self):
        for w in self.chips.winfo_children():
            w.destroy()
        for i, s in enumerate(self.sc):
            v = self.sel.setdefault(s["id"], tk.BooleanVar(value=True))
            fr = ctk.CTkFrame(self.chips, fg_color=PAN2, corner_radius=14, border_width=1, border_color=COLS[i % 8])
            fr.pack(side="left", padx=4)
            ctk.CTkCheckBox(fr, text=f"{s['id']}: b = {s['b']:.2f}", variable=v, command=self.plot_cmp, width=110, checkbox_width=18, checkbox_height=18).pack(side="left", padx=(8, 2), pady=4)
            ctk.CTkButton(fr, text="✕", width=26, height=24, fg_color="transparent", hover_color=BAD, command=lambda sid=s["id"]: self.del_sc(sid)).pack(side="left", padx=(0, 4))
        self.plot_cmp()

    def del_sc(self, sid):
        self.sc = [s for s in self.sc if s["id"] != sid]
        self.sel.pop(sid, None)
        self.render_cmp()

    def plot_cmp(self):
        ax = self.axc
        ax.clear()
        self.style(ax, "Frecuencia angular ω (rad/s)", "Amplitud A(ω) (m)")
        rows = []
        for i, s in enumerate(self.sc):
            if self.sel.get(s["id"], tk.BooleanVar(value=True)).get():
                r = fs.calcular(s["m"], s["k"], s["b"], s["F0"], f"Escenario {s['id']}")
                rows.append(r)
                xm = 2 * r["wn"]
                w = np.linspace(0, max(xm, 1e-3), 1500)
                ax.plot(w, fs.amplitud(w, r["m"], r["k"], r["b"], r["F0"]), color=COLS[i % 8], lw=2.2, label=f"{s['id']}: b = {s['b']:.2f}")
                ax.plot(r["wr"] if r["pico"] else 0, r["Amax"], "o", color=COLS[i % 8], mec="white")
        if rows:
            ax.set_xlim(0, max(2 * r["wn"] for r in rows))
            ax.set_ylim(0, max(r["Amax"] for r in rows) * 1.1)
            ax.legend(facecolor=PAN2, edgecolor=LN, labelcolor=TX)
        self.cvc.draw_idle()
        self.fill(self.cmptab, (fs.tabla(rows) + "\n\n" + fs.interpretacion(rows)) if rows else "Selecciona al menos un escenario.")


if __name__ == "__main__":
    App().mainloop()
