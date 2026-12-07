"""Interfaz del simulador Venturi interactivo: conducto coloreado por presion, particulas
animadas, comparacion de dos escenarios (A y actual), alertas de cavitacion,
botones de casos, lectura con el cursor y exportacion CSV."""
import csv
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Polygon
from matplotlib.widgets import Button, Slider

import physics as ph
from simulation import run_simulation

CARPETA = Path(__file__).resolve().parent / "resultados"
CAUDALES = (1.0, 2.0, 3.0)  # L/s, curvas de dP frente a D2/D1
N_PARTICULAS = 60          # particulas animadas dentro del conducto
FACTOR_VISUAL = 0.12       # la animacion avanza 0.12 m por cada m/s y por s

# nombre: (etiqueta, minimo, maximo, valor inicial, paso)
CONTROLES = {
    "D1": (r"$D_1$ (mm)", 30, 100, 50, 1),
    "razon": (r"$D_2 / D_1$", 0.30, 0.80, 0.50, 0.01),
    "Q": (r"$Q$ (L/s)", 0.5, 5.0, 2.0, 0.1),
    "rho": (r"$\rho$ (kg/m$^3$)", 700, 1300, 1000, 10),
    "P1": (r"$P_1$ (kPa)", 100, 500, 200, 5),
}

# casos predefinidos: valores de los cinco controles
CASOS = {
    "patron": {"D1": 50, "razon": 0.50, "Q": 2.0, "rho": 1000, "P1": 200},
    "cavitacion": {"D1": 50, "razon": 0.30, "Q": 3.0, "rho": 1000, "P1": 145},
    "no_valido": {"D1": 50, "razon": 0.30, "Q": 5.0, "rho": 1000, "P1": 200},
}

COLOR = {
    "fondo": "#eef1f5", "panel": "#ffffff", "texto": "#1f2933",
    "azul": "#1f77b4", "rojo": "#c0392b", "gris": "#7b8794",
    "ok": ("#d4edda", "#1e6b34"),
    "cavitacion": ("#fff3cd", "#8a5a00"),
    "no_valido": ("#f8d7da", "#9b1c1c"),
}
MENSAJES = {
    "ok": "FLUJO IDEAL VALIDO",
    "cavitacion": "ALERTA: P2 <= Pv, hay cavitacion",
    "no_valido": "RESULTADO NO VALIDO: P2 <= 0",
}


def exportar_csv(params, r, carpeta=CARPETA):
    """Agrega la corrida a corridas.csv y guarda su perfil en otro CSV."""
    carpeta = Path(carpeta)
    carpeta.mkdir(exist_ok=True)
    marca = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

    fila = {
        "corrida": marca,
        "D1_m": params["D1"], "D2_m": params["D2"], "Q_m3_s": params["Q"],
        "rho_kg_m3": params["rho"], "P1_Pa": params["P1"],
        "valido": r["valido"], "estado": r["estado"],
        "v1_m_s": r["v1"], "v2_m_s": r["v2"],
        "P2_Pa": r["P2"], "dP_Pa": r["dP"], "h_m": r["h"],
        "Re": r["Re"], "Pv_Pa": r["Pv"], "margen_Pv_Pa": r["margen_Pv"],
        "Q_cavitacion_m3_s": r["Q_cav"], "error_dP_pct": r["error_dP_pct"],
    }
    resumen = carpeta / "corridas.csv"
    nuevo = not resumen.exists()
    with open(resumen, "a", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=fila.keys())
        if nuevo:
            escritor.writeheader()
        escritor.writerow(fila)

    perfil = carpeta / f"perfil_{marca}.csv"
    p = r["perfil"]
    with open(perfil, "w", newline="", encoding="utf-8") as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow(["x_m", "D_m", "v_m_s", "P_analitica_Pa",
                           "P_numerica_Pa"])
        escritor.writerows(zip(p["x"], p["D"], p["v"], p["P_analitica"],
                               p["P_numerica"]))
    return resumen, perfil


def estilo_eje(eje):
    eje.set_facecolor(COLOR["panel"])
    for lado in ("top", "right"):
        eje.spines[lado].set_visible(False)
    for lado in ("left", "bottom"):
        eje.spines[lado].set_color(COLOR["gris"])
    eje.tick_params(colors=COLOR["texto"], labelsize=8)


class Interfaz:
    def __init__(self):
        self.fig = plt.figure(figsize=(14, 8.6), facecolor=COLOR["fondo"])
        try:
            self.fig.canvas.manager.set_window_title(
                "Venturi interactivo")
        except AttributeError:
            pass
        rejilla = self.fig.add_gridspec(
            3, 3, left=0.055, right=0.985, top=0.885, bottom=0.33,
            width_ratios=(2.4, 0.9, 1.5), height_ratios=(1.5, 1, 1),
            hspace=0.55, wspace=0.40)
        self.ax_d = self.fig.add_subplot(rejilla[0, 0])
        self.ax_v = self.fig.add_subplot(rejilla[1, 0], sharex=self.ax_d)
        self.ax_p = self.fig.add_subplot(rejilla[2, 0], sharex=self.ax_d)
        self.ax_h = self.fig.add_subplot(rejilla[:2, 1])
        self.ax_c = self.fig.add_subplot(rejilla[:2, 2])
        self.ax_r = self.fig.add_subplot(rejilla[2, 1:])
        pos = self.ax_d.get_position()
        self.ax_cb = self.fig.add_axes(
            [pos.x1 + 0.006, pos.y0, 0.009, pos.height])

        self.fig.text(0.055, 0.955, "Venturi interactivo",
                      fontsize=18, fontweight="bold", color=COLOR["texto"])
        self.fig.text(0.055, 0.925, "Efecto Venturi en un conducto "
                      "(modelo ideal, unidimensional, sin friccion)",
                      fontsize=10, color=COLOR["gris"])
        self.alerta = self.fig.text(
            0.985, 0.945, "", ha="right", va="center", fontsize=11,
            fontweight="bold")

        self._lote = False
        self.cursores = []
        self.sliders = {}
        self.fig.text(0.055, 0.255, "Parametros de entrada", fontsize=11,
                      fontweight="bold", color=COLOR["texto"])
        for i, (nombre, datos) in enumerate(CONTROLES.items()):
            etiqueta, minimo, maximo, inicial, paso = datos
            eje = self.fig.add_axes([0.14, 0.205 - 0.040 * i, 0.36, 0.024])
            control = Slider(eje, etiqueta, minimo, maximo, valinit=inicial,
                             valstep=paso, color=COLOR["azul"],
                             initcolor="none")
            control.label.set_fontsize(10)
            control.valtext.set_fontsize(9)
            control.on_changed(self.actualizar)
            self.sliders[nombre] = control

        self.fig.text(0.58, 0.255, "Casos y acciones", fontsize=11,
                      fontweight="bold", color=COLOR["texto"])
        self.botones = {}
        disp = (("patron", "Caso patron", 0.58, 0.200),
                ("cavitacion", "Ver cavitacion", 0.73, 0.200),
                ("no_valido", "Ver no valido", 0.58, 0.145),
                ("csv", "Exportar CSV", 0.73, 0.145),
                ("animar", "Pausar particulas", 0.58, 0.090),
                ("comparar", "Guardar como A", 0.73, 0.090))
        for clave, texto, x, y in disp:
            boton = Button(self.fig.add_axes([x, y, 0.135, 0.045]), texto,
                           color="#dbe4ee", hovercolor="#c3d3e5")
            boton.label.set_fontsize(10)
            if clave == "csv":
                boton.on_clicked(self.exportar)
            elif clave == "animar":
                boton.on_clicked(self.alternar_animacion)
            elif clave == "comparar":
                boton.on_clicked(self.alternar_A)
            else:
                boton.on_clicked(lambda _, c=clave: self.cargar_caso(c))
            self.botones[clave] = boton
        self.estado = self.fig.text(0.58, 0.060, "", fontsize=9,
                                    color=COLOR["gris"])
        self.lectura = self.fig.text(
            0.58, 0.012, "Pase el cursor sobre el conducto o las graficas "
            "para leer D, v y P.", fontsize=9.5, family="monospace",
            color=COLOR["texto"], va="bottom")

        self.fig.canvas.mpl_connect("motion_notify_event", self.al_mover)
        self.A = None            # escenario A guardado: (params, resultado)
        self.animando = True
        rng = np.random.default_rng(7)
        self.pos = rng.uniform(0.0, 0.5, N_PARTICULAS)        # x (m)
        self.frac = rng.uniform(-0.85, 0.85, N_PARTICULAS)    # y / radio
        self.puntos = None
        self.temporizador = self.fig.canvas.new_timer(interval=60)
        self.temporizador.add_callback(self._paso)
        self.temporizador.start()
        self.fig.canvas.mpl_connect(
            "close_event", lambda _: self.temporizador.stop())
        self.actualizar()

    # ---------------- datos ----------------
    def parametros(self):
        """Lee los controles y convierte a unidades del SI."""
        s = {nombre: c.val for nombre, c in self.sliders.items()}
        D1 = s["D1"] / 1000.0
        return {"D1": D1, "D2": s["razon"] * D1, "Q": s["Q"] / 1000.0,
                "rho": float(s["rho"]), "P1": s["P1"] * 1000.0}

    def cargar_caso(self, clave):
        """Pone los cinco controles en un caso predefinido y redibuja una vez."""
        self._lote = True
        try:
            for nombre, valor in CASOS[clave].items():
                self.sliders[nombre].set_val(valor)
        finally:
            self._lote = False
        self.estado.set_text(f"Caso cargado: {clave.replace('_', ' ')}")
        self.actualizar()

    def actualizar(self, _=None):
        if self._lote:
            return
        self.params = self.parametros()
        self.r = run_simulation(self.params)
        for eje in (self.ax_d, self.ax_v, self.ax_p, self.ax_h, self.ax_c,
                    self.ax_r, self.ax_cb):
            eje.clear()
        self.cursores = []
        self.dibujar_alerta()
        self.dibujar_conducto()
        self.dibujar_perfiles()
        self.dibujar_manometro()
        self.dibujar_curvas()
        self.dibujar_A()
        self.dibujar_particulas()
        self.escribir_resultados()
        self.fig.canvas.draw_idle()

    # ---------------- comparacion y animacion ----------------
    def alternar_A(self, _=None):
        """Guarda la corrida actual como escenario A o la quita."""
        if self.A is None:
            self.A = (dict(self.params), self.r)
            self.botones["comparar"].label.set_text("Quitar A")
            self.estado.set_text("Escenario A guardado: cambie los controles "
                                 "para comparar")
        else:
            self.A = None
            self.botones["comparar"].label.set_text("Guardar como A")
            self.estado.set_text("Escenario A eliminado")
        self.actualizar()

    def dibujar_A(self):
        """Superpone el escenario A (gris, discontinuo) en las graficas."""
        if self.A is None:
            return
        pA, rA = self.A
        p = rA["perfil"]
        self.ax_v.plot(p["x"], p["v"], color=COLOR["gris"], lw=1.6, ls="--",
                       label="A")
        if rA["valido"]:
            self.ax_p.plot(p["x"], p["P_analitica"] / 1000.0,
                           color=COLOR["gris"], lw=1.6, ls="--")
            self.ax_c.plot(rA["razon_D"], rA["dP"] / 1000.0, "o", ms=8,
                           mfc="none", mec=COLOR["gris"], mew=1.5,
                           label="Escenario A", zorder=5)
            self.ax_c.legend(fontsize=7, loc="lower left", frameon=False)
        self.ax_v.legend(fontsize=7, loc="upper right", frameon=False)

    def dibujar_particulas(self):
        """Crea las particulas; se mueven con v(x) (continuidad: mas rapidas
        en la garganta)."""
        self.puntos = None
        if not self.r["valido"]:
            return
        self.puntos = self.ax_d.scatter(
            [], [], s=9, color="#10222f", alpha=0.85, zorder=6)
        self._paso(dibujar=False)

    def _paso(self, dibujar=True):
        """Avanza las particulas un instante y las reubica dentro del conducto."""
        if self.puntos is None or not hasattr(self, "r"):
            return
        if not self.r["valido"]:
            return
        p = self.r["perfil"]
        L = p["x"][-1]
        if self.animando and dibujar:
            v = np.interp(self.pos, p["x"], p["v"])
            self.pos = (self.pos + FACTOR_VISUAL * v * 0.06) % L
        radio = np.interp(self.pos, p["x"], p["D"]) * 500.0   # mm
        self.puntos.set_offsets(np.column_stack([self.pos,
                                                 self.frac * radio]))
        if dibujar:
            self.fig.canvas.draw_idle()

    def alternar_animacion(self, _=None):
        self.animando = not self.animando
        self.botones["animar"].label.set_text(
            "Pausar particulas" if self.animando else "Animar particulas")
        self.fig.canvas.draw_idle()

    # ---------------- dibujo ----------------
    def dibujar_alerta(self):
        fondo, texto = COLOR[self.r["estado"]]
        self.alerta.set_text(MENSAJES[self.r["estado"]])
        self.alerta.set_color(texto)
        self.alerta.set_bbox(dict(boxstyle="round,pad=0.5", fc=fondo,
                                  ec=texto, lw=1.2))

    def dibujar_conducto(self):
        p, r = self.r["perfil"], self.r
        ax = self.ax_d
        estilo_eje(ax)
        radio = p["D"] * 1000.0 / 2.0
        L = p["x"][-1]
        forma = Polygon(np.column_stack([
            np.concatenate([p["x"], p["x"][::-1]]),
            np.concatenate([radio, -radio[::-1]])]),
            closed=True, facecolor="none", edgecolor=COLOR["texto"], lw=1.6)
        ax.add_patch(forma)
        if r["valido"]:
            lo, hi = p["P_analitica"].min(), p["P_analitica"].max()
            hi = hi if hi > lo else lo + 1.0
            imagen = ax.imshow(p["P_analitica"][None, :] / 1000.0,
                               extent=(0, L, -55, 55), aspect="auto",
                               cmap="RdYlBu", vmin=lo / 1000.0,
                               vmax=hi / 1000.0, zorder=1)
            imagen.set_clip_path(forma)
            self.dibujar_barra(lo / 1000.0, hi / 1000.0)
        else:
            ax.add_patch(Polygon(forma.get_xy(), closed=True, fc="#d9dde2",
                                 ec="none", hatch="///"))
            ax.text(L / 2, -38, "Sin perfil de presion", ha="center",
                    va="center", color=COLOR["rojo"], fontsize=10,
                    fontweight="bold")
            self.ax_cb.set_axis_off()
        if r["estado"] == "cavitacion":
            ax.axvspan(0.20, 0.25, color=COLOR["rojo"], alpha=0.25, zorder=2)
        x_fin = np.cumsum((0.0,) + ph.TRAMOS)
        for x in x_fin[1:-1]:
            ax.axvline(x, color="white", lw=0.8, ls=":", zorder=3)
        for x, texto in ((0.05, "Entrada"), (0.225, "Garganta"),
                         (0.45, "Salida")):
            ax.text(x, 50, texto, ha="center", va="top", fontsize=8,
                    color=COLOR["texto"], zorder=4)
        ax.annotate("", xy=(0.12, 0), xytext=(0.02, 0), zorder=4,
                    arrowprops=dict(arrowstyle="->", color="#33415c", lw=1.8))
        ax.set_xlim(0, L)
        ax.set_ylim(-55, 55)
        ax.set_ylabel("Radio (mm)", fontsize=9)
        ax.set_title("Conducto coloreado segun la presion", fontsize=10,
                     loc="left", color=COLOR["texto"])
        ax.tick_params(labelbottom=False)

    def dibujar_barra(self, lo, hi):
        cb = self.ax_cb
        cb.imshow(np.linspace(hi, lo, 64)[:, None], aspect="auto",
                  cmap="RdYlBu", vmin=lo, vmax=hi, extent=(0, 1, lo, hi))
        cb.set_xticks([])
        cb.yaxis.tick_right()
        cb.tick_params(labelsize=7)
        cb.set_ylabel("P (kPa)", fontsize=8, rotation=270, labelpad=10)
        cb.yaxis.set_label_position("right")

    def dibujar_perfiles(self):
        p = self.r["perfil"]
        estilo_eje(self.ax_v)
        estilo_eje(self.ax_p)
        self.ax_v.plot(p["x"], p["v"], color=COLOR["azul"], lw=2)
        self.ax_v.set_ylabel("v (m/s)", fontsize=9)
        self.ax_v.set_title("Velocidad v(x)", fontsize=10, loc="left")
        self.ax_v.grid(alpha=0.3)
        self.ax_v.tick_params(labelbottom=False)

        self.ax_p.set_title("Presion P(x)", fontsize=10, loc="left")
        self.ax_p.set_ylabel("P (kPa)", fontsize=9)
        self.ax_p.set_xlabel("x (m)", fontsize=9)
        self.ax_p.grid(alpha=0.3)
        if self.r["valido"]:
            self.ax_p.plot(p["x"], p["P_analitica"] / 1000.0,
                           color=COLOR["rojo"], lw=2, label="Analitica")
            self.ax_p.plot(p["x"][::20], p["P_numerica"][::20] / 1000.0,
                           "k.", ms=4, label="Numerica")
            self.ax_p.axhline(self.r["Pv"] / 1000.0, color="#8a5a00", lw=1,
                              ls="--", label="Pv (vapor)")
            self.ax_p.legend(fontsize=7, loc="lower right", ncol=3,
                             frameon=False)
        else:
            self.aviso(self.ax_p, "No valido: P2 <= 0")
        self.ax_v.set_xlim(0, p["x"][-1])
        for eje in (self.ax_v, self.ax_p):
            self.cursores.append(eje.axvline(0, color="#33415c", lw=1,
                                             visible=False))
        self.cursores.append(self.ax_d.axvline(0, color="#33415c", lw=1,
                                               visible=False, zorder=5))

    def aviso(self, eje, mensaje):
        eje.text(0.5, 0.5, mensaje, color=COLOR["rojo"], ha="center",
                 va="center", transform=eje.transAxes, fontweight="bold")

    def dibujar_manometro(self):
        ax = self.ax_h
        ax.set_title("Manometro", fontsize=10, loc="left")
        if not self.r["valido"]:
            ax.set_axis_off()
            self.aviso(ax, "Sin lectura")
            return
        estilo_eje(ax)
        h = self.r["h"]
        tope = next(t for t in (0.1, 0.5, 1, 2, 5, 10, 20, 50, 100, 500)
                    if t >= 1.1 * h)
        base = 0.08 * tope  # altura de referencia de la columna 2
        ax.bar([0, 1], [base + h, base], width=0.5, color="#4c9ed9",
               edgecolor=COLOR["texto"])
        ax.annotate("", xy=(0.62, base + h), xytext=(0.62, base),
                    arrowprops=dict(arrowstyle="<->", color=COLOR["rojo"],
                                    lw=1.5))
        ax.text(0.7, base + h / 2, "h", color=COLOR["rojo"], fontsize=11,
                fontweight="bold", va="center")
        ax.set_xlim(-0.5, 1.5)
        ax.set_ylim(0, tope + base)
        ax.set_xticks([0, 1], ["1", "2"])
        ax.set_yticks([base, base + h], ["0", f"{h:.3f}"])
        ax.set_xlabel("columna (h en m)", fontsize=8)

    def dibujar_curvas(self):
        ax, p = self.ax_c, self.params
        estilo_eje(ax)
        razones = np.linspace(0.30, 0.80, 101)
        limite = (p["P1"] - self.r["Pv"]) / 1000.0  # dP maximo sin cavitacion
        minimo = np.inf
        for litros in CAUDALES:
            v1 = ph.velocidad(litros / 1000.0, p["D1"])
            dP = ph.caida_presion(p["rho"], v1, p["D1"], razones * p["D1"])
            ax.plot(razones, dP / 1000.0, lw=1.6, label=f"Q = {litros} L/s")
            minimo = min(minimo, dP.min() / 1000.0)
        v1 = self.r["v1"]
        dP_act = ph.caida_presion(p["rho"], v1, p["D1"], razones * p["D1"])
        ax.plot(razones, dP_act / 1000.0, color="k", lw=1, ls=":",
                label=f"Q actual = {p['Q'] * 1000:.1f}")
        minimo = min(minimo, dP_act.min() / 1000.0)
        ax.axhspan(limite, 1e6, color=COLOR["rojo"], alpha=0.12)
        ax.axhline(limite, color=COLOR["rojo"], lw=1, ls="--")
        ax.text(0.31, limite * 1.15, "zona de cavitacion", ha="left",
                fontsize=7.5, color=COLOR["rojo"])
        if self.r["valido"]:
            ax.plot(self.r["razon_D"], self.r["dP"] / 1000.0, "ko", ms=7,
                    label="Corrida actual", zorder=5)
        ax.set_yscale("log")
        ax.set_ylim(minimo / 1.5, limite * 4)
        ax.set_xlim(0.30, 0.80)
        ax.set_title(r"$\Delta P$ frente a $D_2/D_1$", fontsize=10,
                     loc="left")
        ax.set_xlabel(r"$D_2 / D_1$", fontsize=9)
        ax.set_ylabel(r"$\Delta P$ (kPa), escala log", fontsize=9)
        ax.grid(alpha=0.3, which="both")
        ax.legend(fontsize=7, loc="lower left", frameon=False)

    def escribir_resultados(self):
        r, ax = self.r, self.ax_r
        ax.set_axis_off()
        ax.set_facecolor(COLOR["panel"])
        ax.add_patch(plt.Rectangle((0, 0), 1, 1, transform=ax.transAxes,
                                   fc=COLOR["panel"], ec=COLOR["gris"],
                                   lw=0.8))
        lineas = [
            f"D2 = {self.params['D2'] * 1000:6.1f} mm      "
            f"Re = {r['Re']:.0f} (mu del agua)",
            f"v1 = {r['v1']:6.3f} m/s      v2 = {r['v2']:6.3f} m/s",
        ]
        if r["valido"]:
            lineas += [
                f"dP = {r['dP'] / 1000:6.3f} kPa    h  = {r['h']:6.3f} m",
                f"P2 = {r['P2'] / 1000:6.3f} kPa    "
                f"P2 - Pv = {r['margen_Pv'] / 1000:.3f} kPa",
                f"Q de cavitacion = {r['Q_cav'] * 1000:.2f} L/s   "
                f"error num. = {r['error_dP_pct']:.4f} %",
            ]
        else:
            lineas += ["P2 no es una presion posible; reduzca Q o aumente "
                       "D2/D1 o P1."]
        if self.A is not None:
            pA, rA = self.A
            lineas.append(
                f"A: dP = {rA['dP'] / 1000:.3f} kPa, v2 = {rA['v2']:.2f} m/s"
                f"  | actual/A: dP x{r['dP'] / rA['dP']:.2f}")
        ax.text(0.03, 0.95, "\n".join(lineas), va="top", fontsize=8.5,
                family="monospace", color=COLOR["texto"],
                transform=ax.transAxes, linespacing=1.35)

    # ---------------- eventos ----------------
    def al_mover(self, evento):
        ejes = (self.ax_d, self.ax_v, self.ax_p)
        p = self.r["perfil"]
        dentro = (evento.inaxes in ejes and evento.xdata is not None
                  and 0 <= evento.xdata <= p["x"][-1])
        for linea in self.cursores:
            linea.set_visible(dentro)
        if dentro:
            x = evento.xdata
            for linea in self.cursores:
                linea.set_xdata([x, x])
            D = np.interp(x, p["x"], p["D"]) * 1000.0
            v = np.interp(x, p["x"], p["v"])
            texto = f"x = {x:.3f} m   D = {D:.1f} mm   v = {v:.3f} m/s"
            if self.r["valido"]:
                P = np.interp(x, p["x"], p["P_analitica"]) / 1000.0
                texto += f"\nP = {P:.3f} kPa"
            self.lectura.set_text(texto)
        self.fig.canvas.draw_idle()

    def exportar(self, _=None):
        try:
            resumen, _perfil = exportar_csv(self.params, self.r)
            self.estado.set_text(f"Guardado en {resumen.parent.name}/")
            print("Corrida guardada en", resumen.parent)
        except OSError as error:
            self.estado.set_text("No se pudo guardar el CSV")
            print("No se pudo guardar el CSV:", error)
        self.fig.canvas.draw_idle()


if __name__ == "__main__":
    app = Interfaz()
    plt.show()
