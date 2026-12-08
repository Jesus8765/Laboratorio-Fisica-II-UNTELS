"""
ui.py — Interfaz de usuario: panel interactivo, visualización y animación.
Ejecutable:   python ui.py     (abre directamente el panel interactivo)

Solo usa NumPy, Matplotlib y los módulos physics.py / simulation.py.
"""
import os
import math
import numpy as np
import matplotlib
if "MPLBACKEND" not in os.environ:               # respeta backend externo (pruebas)
    try:
        matplotlib.use("TkAgg")
    except Exception:
        pass
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon
from matplotlib.lines import Line2D
from matplotlib.gridspec import GridSpec
from matplotlib.widgets import Slider, CheckButtons, Button, RadioButtons
from matplotlib.animation import FuncAnimation

from physics import MATERIALS, get_material, sigma_of_strain
from simulation import (run_simulation, compare_materials,
                        ensure_results_dir, ELASTICO, PLASTICO, FALLA, _stamp)

# ═══════════════════════════ TEMA VISUAL ═══════════════════════════
C = dict(bg="#0b1020", panel="#141b30", panel2="#1d2748", grid="#2a3556",
         text="#e6eaf5", muted="#8b97b8", accent="#4cc9f0",
         ok="#2ecc71", warn="#f4a261", bad="#ff4d6d")
MAT_COLORS = {"Acero": "#4cc9f0", "Aluminio": "#80ed99", "Cobre": "#f4a261",
              "Titanio": "#b794f6", "Madera": "#f2e394",
              "Hierro fundido": "#9aa5b8"}
STATE_COLORS = {ELASTICO: C["ok"], PLASTICO: C["warn"], FALLA: C["bad"]}
FIG_SIZE = (9, 5.5)
TITLE_FS, LABEL_FS, LINE_W = 12, 11, 2.2

plt.rcParams.update({
    "figure.facecolor": C["bg"], "axes.facecolor": C["panel"],
    "axes.edgecolor": C["grid"], "axes.labelcolor": C["text"],
    "axes.titlecolor": C["text"], "xtick.color": C["muted"],
    "ytick.color": C["muted"], "text.color": C["text"],
    "grid.color": C["grid"], "grid.alpha": 0.6, "grid.linestyle": "--",
    "legend.facecolor": C["panel2"], "legend.edgecolor": C["grid"],
    "legend.labelcolor": C["text"], "font.size": 10,
    "savefig.facecolor": C["bg"], "figure.dpi": 100,
})


def mcolor(name):
    return MAT_COLORS.get(name, C["accent"])


def _style_axes(ax):
    ax.set_facecolor(C["panel"])
    for s in ax.spines.values():
        s.set_color(C["grid"])
    ax.tick_params(colors=C["muted"])


# ═══════════════════════════ FORMATO ═══════════════════════════
def f_mpa(pa):
    return f"{pa / 1e6:,.1f}"


def f_eps_pct(e):
    p = e * 100
    return f"{p:.4f}" if p < 0.1 else (f"{p:.3f}" if p < 1 else f"{p:.2f}")


def f_mm(m):
    mm = m * 1e3
    return f"{mm:.3f}" if abs(mm) < 100 else f"{mm:,.0f}"


def _fig_title(fig, text, sub=None):
    fig.text(0.02, 0.975, text, fontsize=15, fontweight="bold",
             color=C["text"], va="top")
    if sub:
        fig.text(0.02, 0.935, sub, fontsize=9.5, color=C["muted"], va="top")


# ═══════════════════════════ GRÁFICOS COMPARTIDOS ═══════════════════════════
def _zoom_limits(results):
    """Límites del zoom elástico: x (en %), y (Pa)."""
    xs = []
    for r in results:
        m = get_material(r["material"])
        xs.append(1.6 * m["eps_y"] if m["ductil"] else 1.15 * m["eps_f"])
    xmax = max(xs)
    ymax = max(float(sigma_of_strain(r["material"], xmax)[0]) for r in results)
    return xmax * 100, ymax * 1.12


def draw_curves(ax, results, view="Completa", legend=True, title=None):
    """Dibuja las curvas σ-ε (ε en %, σ en MPa) con sus puntos notables."""
    ax.clear()
    _style_axes(ax)
    if not results:
        ax.text(0.5, 0.5, "Seleccione al menos un material", ha="center",
                va="center", color=C["muted"], transform=ax.transAxes)
        return
    handles = []
    for r in results:
        c = mcolor(r["material"])
        e, s = r["eps_curve"] * 100, r["sig_curve"] / 1e6
        ax.plot(e, s, color=c, lw=LINE_W, solid_capstyle="round")
        ax.plot(r["eps_y"] * 100, r["sigma_y"] / 1e6, "o", ms=5, color=c,
                mec="white", mew=0.8, zorder=4)
        if r["eps_u"] != r["eps_f"]:
            ax.plot(r["eps_u"] * 100, r["sigma_uts"] / 1e6, "*", ms=11,
                    color=c, mec="white", mew=0.6, zorder=4)
        ax.plot(e[-1], s[-1], "X", ms=8, color=c, mec="white", mew=0.8,
                zorder=4)
        handles.append(Line2D([0], [0], color=c, lw=LINE_W, label=r["material"]))
    ax.set_xlabel("Deformación unitaria ε [%]", fontsize=LABEL_FS)
    ax.set_ylabel("Esfuerzo σ [MPa]", fontsize=LABEL_FS)
    if title:
        ax.set_title(title, fontsize=TITLE_FS, loc="left", fontweight="bold")
    ax.grid(True)

    emax = max(r["eps_f"] for r in results) * 100
    smax = max(r["sigma_uts"] for r in results) / 1e6
    ax.set_xscale("linear")
    if view == "Zoom elástico":
        xm, ym = _zoom_limits(results)
        ax.set_xlim(0, xm)
        ax.set_ylim(0, ym / 1e6)
    elif view == "Escala log":
        ax.set_xscale("log")
        ax.set_xlim(1e-2, emax * 1.2)
        ax.set_ylim(0, smax * 1.12)
    else:
        ax.set_xlim(0, emax * 1.05)
        ax.set_ylim(0, smax * 1.12)
    if legend:
        ex = [Line2D([0], [0], marker="o", color="none", mfc=C["muted"],
                     mec="white", ms=5, label="σy (fluencia)"),
              Line2D([0], [0], marker="*", color="none", mfc=C["muted"],
                     mec="white", ms=9, label="σuts (máx.)"),
              Line2D([0], [0], marker="X", color="none", mfc=C["muted"],
                     mec="white", ms=7, label="fractura")]
        ax.legend(handles=handles + ex, loc="upper right", fontsize=8,
                  framealpha=0.9, ncol=1)


def draw_overlay(ax, results):
    """Punto de operación, línea de esfuerzo aplicado y descarga elástica.
    Devuelve la lista de artistas creados (para poder borrarlos luego)."""
    art = []
    if not results:
        return art
    sig = results[0]["sigma"] / 1e6
    xl = ax.get_xlim()
    art.append(ax.axhline(sig, color=C["accent"], lw=1.1, ls=(0, (4, 3)),
                          alpha=0.9, zorder=2))
    art.append(ax.text(0.035, sig, f"σ = F/A = {sig:,.1f} MPa",
                       transform=ax.get_yaxis_transform(), fontsize=8.5,
                       color=C["accent"], va="bottom",
                       bbox=dict(fc=C["panel"], ec="none", alpha=0.85, pad=1.5)))
    for r in results:
        c, sc = mcolor(r["material"]), STATE_COLORS[r["estado"]]
        x, y = r["epsilon"] * 100, r["sigma_op"] / 1e6
        if r["estado"] == PLASTICO:                       # descarga paralela a E
            art += ax.plot([x, r["eps_perm"] * 100], [y, 0], color=c, lw=1.4,
                           ls=":", zorder=3)
            art += ax.plot(r["eps_perm"] * 100, 0, "s", ms=5, color=c,
                           mec="white", mew=0.7, zorder=5, clip_on=False)
        if r["estado"] == FALLA:
            art += ax.plot(x, y, "X", ms=13, color=sc, mec="white", mew=1.2,
                           zorder=6)
        else:
            art += ax.plot(x, y, "o", ms=10, color=sc, mec="white", mew=1.6,
                           zorder=6)
    return art


def draw_bars(ax, results, exag, show_force=True):
    """Barras original (punteada) vs. deformada (rellena), exageración común."""
    ax.clear()
    _style_axes(ax)
    n = len(results)
    if n == 0:
        return
    Lref = max(r["L"] for r in results)
    ytop = 1.72 * Lref
    for i, r in enumerate(results):
        L, dL = r["L"], r["delta_L"]
        Ld_raw = L + dL * exag
        clipped = Ld_raw > 1.4 * Lref
        Ld = min(Ld_raw, 1.4 * Lref)
        c, sc = mcolor(r["material"]), STATE_COLORS[r["estado"]]
        x, w = i, 0.5
        ax.add_patch(Rectangle((x - w / 2, -0.07 * Lref), w + 0.14,
                               0.07 * Lref, fc=C["grid"], ec="none"))
        ax.add_patch(Rectangle((x - w / 2, 0), w, L, fill=False, ls="--",
                               ec=C["muted"], lw=1.0))
        if r["estado"] == FALLA:
            h1 = 0.46 * Ld
            gap = 0.10 * Lref
            ax.add_patch(Rectangle((x - w / 2, 0), w, h1, fc=c, ec=sc,
                                   lw=1.4, alpha=0.9, hatch="//"))
            ax.add_patch(Rectangle((x - w / 2, h1 + gap), w, Ld - h1, fc=c,
                                   ec=sc, lw=1.4, alpha=0.9, hatch="//"))
            zz = [(x - w / 2, h1), (x - w / 4, h1 + gap * .45),
                  (x, h1 + gap * .1), (x + w / 4, h1 + gap * .55),
                  (x + w / 2, h1 + gap * .2), (x + w / 2, h1 + gap),
                  (x - w / 2, h1 + gap)]
            ax.add_patch(Polygon(zz, closed=True, fc=C["panel"], ec=sc, lw=1))
            top = Ld + gap
        else:
            ax.add_patch(Rectangle((x - w / 2, 0), w, Ld, fc=c, alpha=0.88,
                                   ec=sc, lw=2.8 if r["estado"] == PLASTICO else 1))
            top = Ld
        if show_force:
            ax.annotate("", xy=(x, top + 0.13 * Lref), xytext=(x, top + 0.01 * Lref),
                        arrowprops=dict(arrowstyle="-|>", color=C["accent"], lw=2))
        if clipped:
            ax.text(x, top + 0.16 * Lref, "recortado", ha="center",
                    fontsize=6.5, color=C["muted"], va="bottom")
        lbl = "ROTURA" if r["estado"] == FALLA else f"{f_mm(dL)} mm"
        ax.text(x, -0.11 * Lref, r["material"].replace(" ", "\n"), ha="center",
                va="top", fontsize=8 if n > 4 else 9, color=C["text"],
                fontweight="bold", linespacing=1.0)
        ax.text(x, -0.38 * Lref, lbl, ha="center", va="top",
                fontsize=7.5 if n > 4 else 8.5, color=sc)
    ax.set_xlim(-0.7, n - 0.3)
    ax.set_ylim(-0.48 * Lref, ytop)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title(f"ΔL con exageración visual ×{exag:,.0f}", fontsize=9.5,
                 loc="left", color=C["muted"])


def draw_table(ax, results, F=None):
    """Tabla de resultados con colores de estado (texto sobre ejes)."""
    ax.clear()
    ax.set_facecolor(C["panel"])
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_color(C["grid"])
    cols = [("Material", .03), ("σ [MPa]", .22), ("ε [%]", .36),
            ("ΔL [mm]", .50), ("ε perm [%]", .64), ("FS", .78),
            ("Estado", .87)]
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    for t, x in cols:
        ax.text(x, .93, t, fontsize=9, color=C["muted"], fontweight="bold",
                va="center")
    ax.plot([0.02, 0.98], [.86, .86], color=C["grid"], lw=1)
    if not results:
        return
    step = min(.125, .8 / len(results))
    for i, r in enumerate(results):
        y = .78 - i * step
        sc = STATE_COLORS[r["estado"]]
        ax.add_patch(Rectangle((.012, y - step * .35), .008, step * .7,
                               fc=mcolor(r["material"]), ec="none"))
        vals = [r["material"], f_mpa(r["sigma"]), f_eps_pct(r["epsilon"]),
                f_mm(r["delta_L"]), f_eps_pct(r["eps_perm"]),
                f"{r['FS']:.2f}", r["estado"].upper()]
        for (t, x), v in zip(cols, vals):
            ax.text(x, y, v, fontsize=9.5, va="center",
                    color=sc if t == "Estado" else C["text"],
                    fontweight="bold" if t in ("Estado", "Material") else "normal",
                    family="DejaVu Sans")
    if F is not None:
        ax.text(.98, .02, "ε y ΔL en falla = último estado estable (εu)",
                fontsize=7.5, color=C["muted"], ha="right", va="bottom")


def auto_exaggeration(results):
    """Exageración visual: lleva el ΔL mediano a ~15 % de la longitud."""
    d = np.array([abs(r["delta_L"]) for r in results if r["delta_L"] > 0])
    if d.size == 0:
        return 1.0
    return float(np.clip(0.15 * max(r["L"] for r in results) / np.median(d),
                         1.0, 2000.0))


# ═══════════════════════════ PANEL INTERACTIVO ═══════════════════════════
class Dashboard:
    """Panel interactivo: deslizadores de F, A, L; selección de materiales;
    vista de la curva; animación de carga; guardado de CSV y PNG."""

    DEFAULTS = dict(F=20.0, A=100.0, L=1.0, exag_log=1.75)
    VIEWS = ["Completa", "Zoom elástico", "Escala log"]

    def __init__(self, F_kN=None, A_mm2=None, L_m=None, materials=None,
                 autostart=False):
        d = self.DEFAULTS
        self.names = list(MATERIALS)
        self.selected = set(materials) if materials else set(self.names)
        self.view = "Completa"
        self.anim = None
        self.results = []
        self.fig = plt.figure(figsize=(14.2, 8.4))
        try:
            self.fig.canvas.manager.set_window_title(
                "Simulador de curvas esfuerzo-deformación")
        except Exception:
            pass
        _fig_title(self.fig, "Simulador de curvas esfuerzo-deformación",
                   "Tracción uniaxial · control de carga · unidades SI "
                   "· comparación de materiales")
        self._build_axes()
        self._build_controls(F_kN or d["F"], A_mm2 or d["A"], L_m or d["L"])
        self._build_static()
        self.update()
        if autostart:
            self.start_animation()

    # ── construcción ──
    def _build_axes(self):
        f = self.fig
        self.ax_curve = f.add_axes([0.318, 0.47, 0.372, 0.385])
        self.ax_bars = f.add_axes([0.715, 0.47, 0.268, 0.385])
        self.ax_tab = f.add_axes([0.295, 0.06, 0.688, 0.34])
        self.ax_side = f.add_axes([0.015, 0.03, 0.245, 0.865])
        self.ax_side.set_facecolor(C["panel"])
        self.ax_side.set_zorder(-1)
        self.ax_side.set_xticks([]); self.ax_side.set_yticks([])
        for sp in self.ax_side.spines.values():
            sp.set_color(C["grid"])
        self.status = f.text(0.285, 0.015, "", fontsize=8.5, color=C["muted"])

    def _slider(self, rect, label, vmin, vmax, vinit, step, color):
        ax = self.fig.add_axes(rect, facecolor=C["panel2"])
        try:
            s = Slider(ax, "", vmin, vmax, valinit=vinit, valstep=step,
                       color=color, initcolor="none", track_color=C["grid"])
        except TypeError:
            s = Slider(ax, "", vmin, vmax, valinit=vinit, valstep=step,
                       color=color)
        try:
            s.poly.set_edgecolor("none")
            s.vline.set_visible(False)
            s.valtext.set_color(C["text"])
            s.valtext.set_fontsize(9)
        except Exception:
            pass
        s.title_txt = self.fig.text(rect[0], rect[1] + rect[3] + 0.006, label,
                                    fontsize=9, color=C["muted"],
                                    fontweight="bold")
        return s

    def _build_controls(self, F, A, L):
        f = self.fig
        f.text(0.03, 0.874, "MATERIALES", fontsize=9, color=C["muted"],
               fontweight="bold")
        ax = f.add_axes([0.025, 0.665, 0.215, 0.205], facecolor=C["panel"])
        ax.axis("off")
        cols = [mcolor(n) for n in self.names]
        try:
            self.chk = CheckButtons(
                ax, self.names, [n in self.selected for n in self.names],
                label_props={"color": cols, "fontsize": [10] * len(cols)},
                frame_props={"edgecolor": cols, "facecolor": [C["panel2"]] * len(cols)},
                check_props={"facecolor": cols})
        except TypeError:                       # Matplotlib antiguo
            self.chk = CheckButtons(ax, self.names,
                                    [n in self.selected for n in self.names])
            for lab, col in zip(self.chk.labels, cols):
                lab.set_color(col)
        self.chk.on_clicked(self._on_material)

        f.text(0.03, 0.645, "CARGA Y GEOMETRÍA", fontsize=9, color=C["muted"],
               fontweight="bold")
        self.s_F = self._slider([0.035, 0.585, 0.19, 0.022], "Fuerza F [kN]",
                                1, 600, F, 1, C["accent"])
        self.s_A = self._slider([0.035, 0.515, 0.19, 0.022], "Área A [mm²]",
                                10, 2000, A, 10, "#80ed99")
        self.s_L = self._slider([0.035, 0.445, 0.19, 0.022], "Longitud L [m]",
                                0.2, 5.0, L, 0.1, "#f4a261")
        self.s_X = self._slider([0.035, 0.375, 0.19, 0.022],
                                "Exageración visual (log)", 0, 3,
                                self.DEFAULTS["exag_log"], 0.25, "#b794f6")
        for s in (self.s_F, self.s_A, self.s_L, self.s_X):
            s.on_changed(self._on_slider)

        f.text(0.03, 0.335, "VISTA DE LA CURVA", fontsize=9, color=C["muted"],
               fontweight="bold")
        ax = f.add_axes([0.025, 0.225, 0.215, 0.105], facecolor=C["panel"])
        ax.axis("off")
        try:
            self.radio = RadioButtons(
                ax, self.VIEWS, active=0,
                label_props={"color": [C["text"]] * 3, "fontsize": [10] * 3},
                radio_props={"facecolor": [C["accent"]] * 3,
                             "edgecolor": [C["accent"]] * 3})
        except TypeError:
            self.radio = RadioButtons(ax, self.VIEWS, active=0)
            for lab in self.radio.labels:
                lab.set_color(C["text"])
        self.radio.on_clicked(self._on_view)

        def btn(rect, text, color, cb):
            b = Button(f.add_axes(rect), text, color=color, hovercolor=C["grid"])
            b.label.set_color("white"); b.label.set_fontweight("bold")
            b.label.set_fontsize(10)
            b.on_clicked(cb)
            return b
        self.b_anim = btn([0.03, 0.155, 0.205, 0.045], "▶  Animar carga",
                          "#2563eb", self.toggle_animation)
        self.b_save = btn([0.03, 0.098, 0.205, 0.045], "Guardar CSV + PNG",
                          "#0f766e", self.save)
        self.b_reset = btn([0.03, 0.041, 0.205, 0.045], "↺  Reiniciar",
                           "#475569", self.reset)

    # ── cálculo ──
    def _params(self):
        return (self.s_F.val * 1e3, self.s_A.val * 1e-6, self.s_L.val)

    def _compute(self, scale=1.0):
        F, A, L = self._params()
        sel = [n for n in self.names if n in self.selected]
        return [run_simulation({"material": n, "F": max(F * scale, 1e-6),
                                "A": A, "L": L}, save_csv=False) for n in sel]

    # ── dibujo ──
    def _build_static(self):
        self.results = self._compute()
        draw_curves(self.ax_curve, self.results, self.view,
                    title="Curva esfuerzo-deformación")
        self._overlay = []

    def _redraw_overlay(self, results):
        for a in self._overlay:
            try:
                a.remove()
            except Exception:
                pass
        self._overlay = draw_overlay(self.ax_curve, results)

    def _side_info(self, scale):
        """Actualiza la etiqueta del área con el diámetro equivalente."""
        F, A, L = self._params()
        d = math.sqrt(4 * A / math.pi) * 1e3
        self.s_A.title_txt.set_text(f"Área A [mm²]   ·   Ø equivalente ≈ {d:.1f} mm")
        self.s_F.title_txt.set_text(
            f"Fuerza F [kN]   ·   aplicada: {F * scale / 1e3:,.0f} kN")

    def update(self, scale=1.0):
        """Recalcula y redibuja lo dinámico (punto, barras, tabla)."""
        self.results = self._compute(scale)
        self._redraw_overlay(self.results)
        exag = 10 ** self.s_X.val
        draw_bars(self.ax_bars, self.results, exag)
        draw_table(self.ax_tab, self.results, F=True)
        self._side_info(scale)
        F, A, L = self._params()
        self.status.set_text(
            f"F = {F * scale / 1e3:,.1f} kN   ·   A = {A * 1e6:,.0f} mm²   ·   "
            f"L = {L:.2f} m   ·   σ = {F * scale / A / 1e6:,.1f} MPa")
        self.fig.canvas.draw_idle()

    # ── eventos ──
    def _stop_anim(self):
        if self.anim is not None:
            try:
                self.anim.event_source.stop()
            except Exception:
                pass
            self.anim = None
        self.b_anim.label.set_text("▶  Animar carga")

    def _on_slider(self, _):
        self._stop_anim()
        self.update()

    def _on_material(self, label):
        self._stop_anim()
        self.selected ^= {label}
        self.results = self._compute()
        draw_curves(self.ax_curve, self.results, self.view,
                    title="Curva esfuerzo-deformación")
        self._overlay = []
        self.update()

    def _on_view(self, label):
        self._stop_anim()
        self.view = label
        draw_curves(self.ax_curve, self.results, self.view,
                    title="Curva esfuerzo-deformación")
        self._overlay = []
        self.update()

    def start_animation(self):
        self._stop_anim()
        self.b_anim.label.set_text("■  Detener")
        n = 80

        def step(i):
            self.update(scale=max(i / n, 1e-4))
            if i >= n:
                self._stop_anim()
        self.anim = FuncAnimation(self.fig, step, frames=n + 1, interval=45,
                                  repeat=False, blit=False)
        self.fig.canvas.draw_idle()

    def toggle_animation(self, _=None):
        if self.anim is None:
            self.start_animation()
        else:
            self._stop_anim()
            self.update()

    def reset(self, _=None):
        self._stop_anim()
        d = self.DEFAULTS
        for s, v in ((self.s_F, d["F"]), (self.s_A, d["A"]),
                     (self.s_L, d["L"]), (self.s_X, d["exag_log"])):
            s.eventson = False
            s.set_val(v)
            s.eventson = True
        self.update()

    def save(self, _=None):
        self._stop_anim()
        self.update()
        folder = ensure_results_dir()
        F, A, L = self._params()
        sel = [n for n in self.names if n in self.selected]
        if not sel:
            self.status.set_text("Nada que guardar: seleccione un material.")
            return
        ts = _stamp()
        rs = compare_materials(F, A, L, sel, save_csv=True)
        png = os.path.join(folder, f"panel_{ts}.png")
        self.fig.savefig(png, dpi=150)
        self.status.set_text(
            f"Guardado: {os.path.basename(rs[0]['csv_path'])} y "
            f"{os.path.basename(png)} en resultados/")
        self.fig.canvas.draw_idle()


def launch_dashboard(**kw):
    """Abre el panel interactivo y espera a que el usuario lo cierre."""
    dash = Dashboard(**kw)
    plt.show()
    return dash



# ═══════════════════════════ MAIN ═══════════════════════════
def main():
    launch_dashboard()


if __name__ == "__main__":
    main()
