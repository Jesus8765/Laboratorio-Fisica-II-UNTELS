"""ui.py · Interfaz Streamlit del «Laboratorio virtual · Energía elástica».

Ejecutar:   streamlit run ui.py
            python -m streamlit run ui.py
Integración en la app principal:   from ui import render ; render()
"""
from __future__ import annotations

import contextlib
import io
import json
import math
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle

import physics as ph
import simulation as sim
from physics import fmt, gn, nom, pc, sgn

# ───────────────────────────── constantes ───────────────────────────
COL = ["#087f68", "#2563eb", "#b45309", "#7c3aed", "#be185d", "#0e7490"]
AZUL, VERDE, NARANJA, ROJO = "#2563eb", "#087f68", "#b45309", "#be185d"
TEMAS = {True: dict(panel="#111c2e", text="#edf4ff", muted="#9aabc4", accent="#087f68", red="#be185d"),
         False: dict(panel="#ffffff", text="#172338", muted="#62718a", accent="#087f68", red="#d7435c")}
L0_M, MAXF, MINF, BLOCK_W, PAR_DY = 0.50, 1.8, 0.18, 20, 44
K0 = [100.0 + 50 * (i % 6) for i in range(ph.MAX_RESORTES)]
NOMBRES = {"series": "En serie", "parallel": "En paralelo", "individual": "Individual"}
_NUEVO = tuple(int(p) for p in st.__version__.split(".")[:2]) >= (1, 50)
PLANTILLA_ESCENA = (Path(__file__).with_name("escena.html")).read_text(encoding="utf-8")   # animación en HTML
ST = {"width": "stretch"} if _NUEVO else {"use_container_width": True}   # compatibilidad entre versiones


def _oscuro() -> bool:
    """Escena oscura salvo que .streamlit/config.toml declare theme.base = "light"."""
    return st.get_option("theme.base") != "light"


# ─────────────────────────────── estilo ─────────────────────────────
def _css() -> None:
    st.markdown("""<style>
/* Oculta los controles de publicación y el menú de Streamlit. */
[data-testid="stToolbar"], [data-testid="stAppDeployButton"], .stAppDeployButton, #MainMenu{display:none!important}
[data-testid="stHeader"]{display:none!important}
.block-container{max-width:100%!important;padding:12px 1.2rem 1rem}
@media(min-width:992px){
 .st-key-rs_izq,.st-key-rs_med,.st-key-rs_der{height:calc(100vh - 6.5rem);overflow-y:auto;padding-right:6px}
}
.rs-h{font-size:1.5rem;font-weight:800;margin:.2rem 0 .5rem}.rs-h2{font-size:1.1rem;font-weight:800;margin-bottom:.4rem}
.rs-brand{display:flex;align-items:center;gap:14px;width:fit-content;max-width:100%;padding:12px 18px;margin:0 0 12px;background:#ffffff;border:1px solid #cbd5e1;border-radius:14px;color:#172338;box-sizing:border-box}
.rs-logo{display:flex;align-items:center;justify-content:center;flex:0 0 42px;width:42px;height:42px;border-radius:12px;background:linear-gradient(135deg,#adffc9,#89edb1)}
.rs-logo svg{width:34px;height:30px;display:block}
.rs-brand-copy{min-width:0;border-left:1px solid #cbd5e1;padding-left:14px}
.rs-brand h1{color:#172338!important;font-family:system-ui,-apple-system,'Segoe UI',sans-serif;font-size:1.25rem;font-weight:750;line-height:1.25;letter-spacing:-.015em;margin:0;padding:0 0 3px}
.rs-brand p{color:#526176!important;font-size:.8rem;font-weight:400;line-height:1.4;margin:0;padding:0}
@media(max-width:640px){.rs-brand{gap:10px;padding:10px 12px;border-radius:12px}.rs-logo{flex-basis:34px;width:34px;height:34px;border-radius:10px}.rs-logo svg{width:28px;height:25px}.rs-brand-copy{padding-left:10px}.rs-brand h1{font-size:1.05rem}.rs-brand p{font-size:.72rem}}
.rs-muted{opacity:.65;font-weight:600}
.rs-card{border:1px solid rgba(128,128,128,.28);background:rgba(128,128,128,.08);border-radius:14px;padding:12px 14px;height:100%}
.rs-t{font-size:.72rem;opacity:.7;font-weight:700;text-transform:uppercase;letter-spacing:.04em}
.rs-v{font-size:1.45rem;font-weight:800;line-height:1.25}.rs-u{font-size:.78rem;color:#087f68;font-weight:700}
.rs-s{font-size:.72rem;opacity:.65;margin-top:2px}
.rs-leg{font-size:.84rem;line-height:1.55}.rs-leg i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:7px}
.rs-pill{display:inline-block;border:1px solid rgba(128,128,128,.35);border-radius:99px;padding:2px 10px;font-size:.74rem;opacity:.85}
[data-testid="stBaseButton-primary"] p,.stButton button[kind="primary"] p{color:#ffffff!important;font-weight:700}
@media(max-width:991px){.block-container{padding-left:.8rem;padding-right:.8rem}}
@media(max-width:640px){
 .rs-v{font-size:1.15rem}.rs-h{font-size:1.25rem}
 .block-container{padding:12px .55rem 1rem}
 .stTabs [data-baseweb="tab"]{padding:.4rem .65rem;font-size:.84rem}
 .st-key-rs_izq [data-testid="stHorizontalBlock"],.st-key-rs_cards [data-testid="stHorizontalBlock"]{flex-wrap:nowrap!important;gap:.5rem!important}
 .st-key-rs_izq [data-testid="stColumn"],.st-key-rs_izq [data-testid="column"],
 .st-key-rs_cards [data-testid="stColumn"],.st-key-rs_cards [data-testid="column"]{min-width:0!important;flex:1 1 0!important;width:auto!important}
}
</style>""", unsafe_allow_html=True)


def _tarjeta(t: str, v: str, u: str, sub: str) -> str:
    return f'<div class="rs-card"><div class="rs-t">{t}</div><div class="rs-v">{v}</div><div class="rs-u">{u}</div><div class="rs-s">{sub}</div></div>'


# ───────────────────── escena de resortes (matplotlib) ──────────────
def _png(fig: Figure, dpi: int = 100) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, facecolor=fig.get_facecolor())
    return buf.getvalue()


def escena_png(res: dict, X: float, oscuro: bool = True, t: float | None = None, w: int = 900) -> bytes:
    """Dibuja el sistema con la deformación total X (m) a escala real: L₀ = 0,5 m."""
    C = TEMAS[oscuro]
    ks, n, cfg = res["ks"], len(res["ks"]), res["config"]
    h = max(300, 140 + (n - 1) * PAR_DY) if cfg == "parallel" else 300
    fig = Figure(figsize=(w / 100, h / 100), dpi=100, facecolor=C["panel"])
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(h, 0)
    ax.axis("off")
    P = lambda v: v * 0.72                                   # px → pt a 100 dpi

    def T(x, y, s, size=11, color=None, ha="left", bold=False):
        ax.text(x, y, s, fontsize=P(size), color=color or C["text"], ha=ha, va="baseline", fontweight="bold" if bold else "normal")

    def resorte(x0, x1, y, amp, coils, color):
        L, lead, m = x1 - x0, 0.1 * (x1 - x0), 2 * coils
        xs, ys = [x0, x0 + lead], [y, y]
        for j in range(1, m + 1):
            xs.append(x0 + lead + (L - 2 * lead) * (j - .5) / m)
            ys.append(y + (amp if j % 2 else -amp))
        ax.plot(xs + [x1 - lead, x1], ys + [y, y], color=color, lw=P(2.2), solid_capstyle="round", solid_joinstyle="round")

    def pared(x, y, ww, hh):
        ax.add_patch(Rectangle((x, y), ww, hh, fill=False, hatch="////", edgecolor=C["muted"], lw=P(1.5)))

    def bloque(x, y, ww, hh):
        ax.add_patch(FancyBboxPatch((x, y), ww, hh, boxstyle="round,pad=0,rounding_size=4", fc=C["muted"], ec="none"))

    def flecha(x, y, f):
        if abs(f) < ph.EPS:
            return
        d = 48
        a, b = (x, x + d) if f > 0 else (x + d, x)
        sg = 1 if b > a else -1
        ax.plot([a, b], [y, y], color=C["red"], lw=P(3), solid_capstyle="butt")
        ax.add_patch(Polygon([(b, y), (b - 10 * sg, y - 6), (b - 10 * sg, y + 6)], closed=True, fc=C["red"], ec=C["red"]))
        T(x + 3, y - 12, f"F = {sgn(f)} N", 11, C["red"], bold=True)

    def cota(xa, xb, y, textos):
        x0, x1 = min(xa, xb), max(xa, xb)
        ax.plot([x0, x1], [y, y], color=C["text"], lw=P(1.2))
        for xe in (x0, x1):
            ax.plot([xe, xe], [y - 7, y + 7], color=C["text"], lw=P(1.2))
        if x1 - x0 >= 20:
            for xe, sg in ((x0, 1), (x1, -1)):
                ax.add_patch(Polygon([(xe, y), (xe + 8 * sg, y - 3.5), (xe + 8 * sg, y + 3.5)], closed=True, fc=C["text"], ec=C["text"]))
        s = next((v for v in textos if len(v) * 12 * .6 <= w - 24), textos[-1])
        T(max(90, min(w - 90, (x0 + x1) / 2)), y + 19, s, 12, ha="center", bold=True)

    est = ph.estado_desde_deformacion(ks, cfg, X)
    f_tot, xi = est["F"], est["xi"]
    y_z, area, wall_x = 14, max(60, h - 40 - 14), 26
    avail = max(120, w - wall_x - 92)
    sat = [False]

    def largo(l0p, x):
        l = l0p + (l0p / L0_M) * x
        lim = min(max(l, MINF * l0p), MAXF * l0p)
        sat[0] = sat[0] or abs(lim - l) > 1e-6
        return lim

    if cfg == "parallel":
        L0 = (avail - BLOCK_W) / MAXF
        esc, top_m, pad = L0 / L0_M, 28, 18
        avail_h = area - top_m - 8
        dy = max(8, min(80, (avail_h - 2 * pad) / (n - 1)))
        total = (n - 1) * dy + 2 * pad
        top, amp = y_z + top_m + max(0, (avail_h - total) / 2), max(2.5, min(9, dy * .22))
        plate = wall_x + largo(L0, xi[0])
        pared(wall_x - 14, top, 14, total)
        for j in range(n):
            y = top + pad + j * dy
            resorte(wall_x, plate, y, amp, max(3, min(9, int((plate - wall_x) // 10))), COL[j])
            if dy >= 30:
                T((wall_x + plate) / 2, y - amp - 6, nom("k", j + 1), 11, ha="center", bold=True)
        ax.plot([wall_x + L0] * 2, [top - 6, top + total + 6], color=C["accent"], lw=P(1.2), ls=(0, (4, 4)))
        T(wall_x + L0, top - 10, "equilibrio (L₀)", 10, C["accent"], "center")
        bloque(plate, top, BLOCK_W, total)
        flecha(plate + BLOCK_W, top + total / 2, f_tot)
    else:
        L0 = (avail - BLOCK_W) / (n * MAXF)
        esc = L0 / L0_M
        comp = area < 135
        need, above = (96, 34) if comp else (128, 42)
        y0 = y_z + above + max(0, (area - need) / 2)
        amp = (12 if n <= 3 else 9) * (.8 if comp else 1)
        bob, half, wall_h = (9 if n <= 3 else 6), (18 if comp else 24), (44 if comp else 60)
        pared(wall_x - 14, y0 - wall_h, 14, wall_h * 2)
        largos = [largo(L0, xi[j]) for j in range(n)]
        ini, fins, pos = [], [], wall_x
        for j in range(n):
            fin = pos + largos[j]
            ini.append(pos)
            fins.append(fin)
            resorte(pos, fin, y0, amp, max(3, min(bob, int(largos[j] // 10))), COL[j])
            if n > 1:
                T((pos + fin) / 2, y0 - amp - 8, nom("k", j + 1), 11, ha="center", bold=True)
            if j < n - 1:
                ax.add_patch(matplotlib.patches.Circle((fin, y0), 3, fc=C["muted"], ec="none"))
            pos = fin
        nat_fin, cy = wall_x + n * L0, y0 + (half + 16 if comp else 66)
        ax.plot([nat_fin] * 2, [y0 - half - 10, cy + 8], color=C["accent"], lw=P(1.2), ls=(0, (4, 4)))
        bloque(pos, y0 - half, BLOCK_W, half * 2)
        if not comp:
            by = y0 + 40
            for j in range(n):
                a, b = ini[j] + L0, fins[j]
                ax.plot([a, b], [by, by], color=COL[j], lw=P(2))
                for xe in (a, b):
                    ax.plot([xe, xe], [by - 5, by + 5], color=COL[j], lw=P(2))
                if n <= 8:
                    T((a + b) / 2, by + 16, nom("x", j + 1 if n > 1 else None), 10, COL[j], "center", True)
        st_ = sgn(sum(xi))
        tx = (f"x = {sgn(xi[0])} m" if n == 1 else f"x = {' + '.join(nom('x', i + 1) for i in range(n))} = {st_} m" if n <= 3
              else f"x = Σxᵢ = {st_} m")
        cota(nat_fin, pos, cy, [tx, f"x = {st_} m"])
        T(nat_fin, y0 - half - 14, "equilibrio", 10, C["accent"], "center")
        flecha(pos + BLOCK_W, y0, f_tot)
    l1 = f"x_total = {X:+.4f} m   |   F_elástica = {sgn(-f_tot)} N" + (f"   |   t = {t:.2f} s" if t is not None else "")
    T(12, h - 24, l1, 11, C["muted"])
    l2 = f"Escala real: L₀ = {gn(L0_M)} m ≙ {round(L0)} px  →  1 m = {round(esc)} px" + ("   |   ⚠ la deformación real excede el dibujo (se muestra al límite)" if sat[0] else "")
    T(12, h - 8, l2, 11, C["red"] if sat[0] else C["muted"])
    return _png(fig)


# ───────────────── especificaciones de gráficas (Plotly y PDF) ──────
def _spec_fx(res: dict, tipo: str) -> dict:
    force = tipo == "force"
    ks, keq, x = res["ks"], res["keq"], res["x"]
    sg = -1 if x < 0 else 1                                   # F < 0 → 3.er cuadrante; F > 0 → 1.er cuadrante
    xm = max(max([abs(v) for v in res["xs"]] + [abs(x)]) * 1.2, 1e-3)
    fn = (lambda k, v: k * v) if force else (lambda k, v: .5 * k * v * v)
    pasos = 1 if force else 80
    xs = [sg * xm * i / pasos for i in range(pasos + 1)]
    tr = [dict(x=xs, y=[fn(keq, v) for v in xs], name="k_eq", color="#172338", w=3.4),
          dict(x=[x], y=[res["F"] if force else res["U"]], name="Estado", color=NARANJA, modo="markers", size=11)]
    if len(ks) > 1:
        tr += [dict(x=xs, y=[fn(k, v) for v in xs], name=nom("k", i + 1), color=COL[i], w=1.8) for i, k in enumerate(ks)]
    return dict(xlab="Deformación total x (m)", ylab="Fuerza F (N)" if force else "Energía U (J)", trazas=tr)


def _spec_cmp(ks, s: dict, p: dict, tipo: str) -> dict:
    def lineas(xm, fs, fp, n=60):
        xs = [xm * i / n for i in range(n + 1)]
        return xs, [fs(v) for v in xs], [fp(v) for v in xs]
    pts = lambda sx, sy, px_, py: [dict(x=[sx], y=[sy], name="Estado serie", color=AZUL, modo="markers", size=10, oculto_leyenda=True),
                                    dict(x=[px_], y=[py], name="Estado paralelo", color=VERDE, modo="markers", size=10, oculto_leyenda=True)]
    if tipo == "F":
        xm = max(abs(s["x"]), abs(p["x"])) * 1.1 * (-1 if s["x"] < 0 else 1)
        xs, ys, yp = lineas(xm, lambda v: s["keq"] * v, lambda v: p["keq"] * v, 2)
        tr = [dict(x=xs, y=ys, name="Serie", color=AZUL, w=3.4), dict(x=xs, y=yp, name="Paralelo", color=VERDE, w=3.4)]
        for i, k in enumerate(ks):
            tr.append(dict(x=xs, y=[k * v for v in xs], name="resortes kᵢ", color=COL[i], w=1.2, dash=True, oculto_leyenda=i > 0, grupo="ks"))
        return dict(xlab="Deformación total x (m)", ylab="Fuerza F (N)", trazas=tr + pts(s["x"], s["F"], p["x"], p["F"]))
    if tipo == "U":
        xm = max(abs(s["x"]), abs(p["x"])) * 1.1 * (-1 if s["x"] < 0 else 1)
        xs, ys, yp = lineas(xm, lambda v: .5 * s["keq"] * v * v, lambda v: .5 * p["keq"] * v * v)
        xl, yl, pt = "Deformación total x (m)", "Energía U (J)", pts(s["x"], s["U"], p["x"], p["U"])
    else:
        xm = max(abs(s["F"]), abs(p["F"])) * 1.1 * (-1 if s["F"] < 0 else 1)
        xs, ys, yp = lineas(xm, lambda v: v * v / (2 * s["keq"]), lambda v: v * v / (2 * p["keq"]))
        xl, yl, pt = "Fuerza total F (N)", "Energía U (J)", pts(s["F"], s["U"], p["F"], p["U"])
    return dict(xlab=xl, ylab=yl, trazas=[dict(x=xs, y=ys, name="Serie", color=AZUL, w=3.4), dict(x=xs, y=yp, name="Paralelo", color=VERDE, w=3.4)] + pt)


def _fig_lineas(spec: dict, h: int = 340) -> go.Figure:
    fig = go.Figure()
    for t in spec["trazas"]:
        if t.get("modo") == "markers":
            fig.add_trace(go.Scatter(x=t["x"], y=t["y"], mode="markers", name=t["name"], showlegend=not t.get("oculto_leyenda"),
                                     marker=dict(color=t["color"], size=t.get("size", 8), line=dict(color=NARANJA, width=1.5))))
        else:
            fig.add_trace(go.Scatter(x=t["x"], y=t["y"], mode="lines", name=t["name"], showlegend=not t.get("oculto_leyenda"),
                                     legendgroup=t.get("grupo"), line=dict(color=t["color"], width=t.get("w", 2), dash="dash" if t.get("dash") else "solid")))
    fig.update_layout(height=h, margin=dict(l=8, r=8, t=50, b=8), xaxis_title=spec["xlab"], yaxis_title=spec["ylab"],
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0))
    fig.update_xaxes(rangemode="tozero")
    fig.update_yaxes(rangemode="tozero")
    return fig


def _fig_barras(vals, ylab: str, h: int = 300) -> go.Figure:
    fig = go.Figure(go.Bar(x=[nom("k", i + 1) for i in range(len(vals))], y=vals, marker_color=COL[:len(vals)],
                           text=[gn(v, 4) for v in vals], textposition="outside", cliponaxis=False))
    fig.update_layout(height=h, margin=dict(l=8, r=8, t=24, b=8), yaxis_title=ylab, showlegend=False)
    return fig


def _png_lineas(spec: dict) -> bytes:
    fig = Figure(figsize=(5.4, 3.1), dpi=170)
    ax = fig.add_subplot(111)
    for t in spec["trazas"]:
        lab = None if t.get("oculto_leyenda") else t["name"]
        if t.get("modo") == "markers":
            ax.scatter(t["x"], t["y"], s=t.get("size", 8) ** 2 * .6, color=t["color"], edgecolor=NARANJA, label=lab, zorder=3)
        else:
            ax.plot(t["x"], t["y"], color=t["color"], lw=t.get("w", 2) * .7, ls="--" if t.get("dash") else "-", label=lab)
    ax.set_xlabel(spec["xlab"], fontsize=8)
    ax.set_ylabel(spec["ylab"], fontsize=8)
    ax.tick_params(labelsize=7)
    ax.grid(alpha=.3)
    todo_x = [v for t in spec["trazas"] for v in t["x"]]
    todo_y = [v for t in spec["trazas"] for v in t["y"]]
    ax.set_xlim(right=0) if min(todo_x) < 0 else ax.set_xlim(left=0)
    ax.set_ylim(top=0) if min(todo_y) < 0 else ax.set_ylim(bottom=0)
    ax.legend(fontsize=7, ncol=5, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0))
    fig.tight_layout()
    return _png(fig, 170)


def _png_barras(vals, ylab: str) -> bytes:
    fig = Figure(figsize=(5.4, 3.1), dpi=170)
    ax = fig.add_subplot(111)
    ax.bar([nom("k", i + 1) for i in range(len(vals))], vals, color=COL[:len(vals)])
    for i, v in enumerate(vals):
        ax.text(i, v, gn(v, 4), ha="center", va="bottom" if v >= 0 else "top", fontsize=7)
    ax.set_ylabel(ylab, fontsize=8)
    ax.tick_params(labelsize=7)
    ax.grid(axis="y", alpha=.3)
    ax.margins(y=.15)
    fig.tight_layout()
    return _png(fig, 170)


# ───────────────────────────── estado y controles ───────────────────
def _defaults() -> dict:
    d = {"rs_config": "series", "rs_count": 2, "rs_mode": "force", "rs_in_force": 10.0, "rs_in_deform": 0.5,
         "rs_b0": 1.0, "rs_b1": 100.0, "rs_bn": 10,
         "rs_hist": [], "rs_msg": "", "rs_validado": False}
    d.update({f"rs_k{i}": k for i, k in enumerate(K0)})
    return d


def _restablecer() -> None:
    for k, v in _defaults().items():
        if k not in ("rs_hist", "rs_msg"):
            st.session_state[k] = v
    for k in [k for k in st.session_state if k.endswith("_s")]:
        del st.session_state[k]


def _par(etiqueta: str, clave: str, smin: float, smax: float, paso: float, nmin: float, nmax: float) -> None:
    """Campo numérico + deslizador sincronizados."""
    ss, sk = st.session_state, clave + "_s"
    ss[sk] = min(max(ss[clave], smin), smax)
    st.markdown(f"**{etiqueta}**")
    c1, c2 = st.columns([1, 1.7])
    c1.number_input(etiqueta, nmin, nmax, step=paso, key=clave, format="%g", label_visibility="collapsed",
                    on_change=lambda: ss.__setitem__(sk, min(max(ss[clave], smin), smax)))
    c2.slider(etiqueta, smin, smax, step=paso, key=sk, label_visibility="collapsed",
              on_change=lambda: ss.__setitem__(clave, ss[sk]))


def _controles() -> None:
    ss = st.session_state
    with st.container(border=True):
        st.markdown('<div class="rs-h2">Configuración del sistema</div>', unsafe_allow_html=True)
        st.selectbox("Conexión de resortes", list(NOMBRES), format_func=NOMBRES.get, key="rs_config")
        if ss.rs_config != "individual":
            st.slider("Número de resortes n", 2, ph.MAX_RESORTES, key="rs_count")
            st.caption(f"De 2 a {ph.MAX_RESORTES} resortes en el sistema.")
        st.radio("Variable de entrada", ["force", "deform"], horizontal=True, key="rs_mode",
                 format_func=lambda m: "Fuerza F" if m == "force" else "Deformación x")
        f = ss.rs_mode == "force"
        lim = 100.0 if f else 2.0
        _par("Fuerza aplicada F (N)" if f else "Deformación total x (m)", f"rs_in_{ss.rs_mode}",
             -lim, lim, 0.1 if f else 0.001, -10000.0 if f else -1000.0, 10000.0 if f else 1000.0)
        st.caption("F > 0 estira y F < 0 comprime · el sistema calcula x = F / k_eq." if f
                   else "x > 0 estira y x < 0 comprime · el sistema calcula F = k_eq · x.")
        st.markdown("**Constantes elásticas** <span class='rs-muted'>(N/m)</span>", unsafe_allow_html=True)
        for i in range(1 if ss.rs_config == "individual" else ss.rs_count):
            _par(f"Resorte k{i + 1} (N/m)", f"rs_k{i}", 1.0, 1000.0, 1.0, 0.001, 1e6)
        st.button("↺ Restablecer valores", on_click=_restablecer, **ST)
    with st.expander("Variables y unidades (SI)"):
        _tabla(["Símbolo", "Variable", "Unidad"],
               [["kᵢ", "Constante elástica del resorte i", "N/m"], ["k_eq", "Constante equivalente", "N/m"],
                ["xᵢ", "Deformación del resorte i", "m"], ["x", "Deformación total (x < 0: compresión)", "m"],
                ["Fᵢ", "Fuerza en el resorte i", "N"], ["F", "Fuerza aplicada (F < 0: compresión)", "N"],
                ["Uᵢ", "Energía elástica del resorte i", "J"], ["U", "Energía elástica total = ½·k_eq·x²", "J"],
                ["L₀", "Longitud natural (solo en el dibujo)", "m"], ["Error %", "|simulado − teórico| / |teórico| × 100", "%"],
                ["Diferencia %", "(U_A − U_B) / U_B × 100", "%"]])


def _escena(res: dict, oscuro: bool) -> None:
    """Leyenda (Python) + animación (escena.html). Python resuelve la física; el HTML solo dibuja y anima."""
    st.markdown(f'<span class="rs-pill">{ph.NOMBRE_CFG[res["config"]]}</span>', unsafe_allow_html=True)
    uno = len(res["ks"]) == 1
    st.markdown('<div class="rs-leg">' + "".join(
        f'<div><i style="background:{COL[j]}"></i>{nom("k", None if uno else j + 1)} = {gn(k)} N/m · '
        f'{nom("x", None if uno else j + 1)} = {sgn(res["xs"][j])} m · {nom("F", None if uno else j + 1)} = {sgn(res["forces"][j])} N · '
        f'{nom("U", None if uno else j + 1)} = {gn(res["energies"][j])} J</div>' for j, k in enumerate(res["ks"])) + "</div>", unsafe_allow_html=True)
    datos = {"ks": res["ks"], "config": res["config"], "x": res["x"], "F": res["F"], "xi": res["xs"], "fi": res["forces"], "oscuro": oscuro}
    alto = (max(300, 140 + (len(res["ks"]) - 1) * PAR_DY) if res["config"] == "parallel" else 300) + 46
    html = PLANTILLA_ESCENA.replace("__DATOS__", json.dumps(datos))
    if hasattr(st, "iframe"):                    # Streamlit reciente
        st.iframe(html, height=alto)
    else:                                        # versiones antiguas
        import streamlit.components.v1 as components
        components.html(html, height=alto)


# ───────────────────────────── utilidades de tabla ──────────────────
def _tabla(cab: list[str], filas: list[list]) -> None:
    st.dataframe(pd.DataFrame(filas, columns=cab), hide_index=True, **ST)


tag = lambda ok, a="✔ CUMPLE", b="✘ FALLA": a if ok else b


# ─────────────────────────────── pestañas ───────────────────────────
def _tab_graficas(res: dict) -> None:
    t1, t2 = st.tabs(["F – x", "U – x"])
    with t1:
        st.plotly_chart(_fig_lineas(_spec_fx(res, "force"), 320), key="g_f", **ST)
    with t2:
        st.plotly_chart(_fig_lineas(_spec_fx(res, "energy"), 320), key="g_u", **ST)
    st.caption("Pulsa un elemento de la leyenda para ocultarlo o mostrarlo (k_eq, estado, k₁, k₂…).")


def _tab_barras(res: dict) -> None:
    st.markdown("**Energía por resorte**")
    st.plotly_chart(_fig_barras(res["energies"], "Energía U (J)"), key="g_ub", **ST)


def _tab_comparacion(res: dict, cmp_: dict | None, modo: str) -> None:
    if cmp_ is None:
        st.info("Selecciona 2 o más resortes (serie o paralelo) y una entrada distinta de 0 para comparar configuraciones.")
        return
    ks = res["ks"]
    _tabla(["Configuración", "k_eq (N/m)", "F (N)", "x (m)", "U (J)"],
           [["Serie" if f["cfg"] == "series" else "Paralelo", fmt(f["keq"], 5), fmt(f["F"], 5), fmt(f["x"], 6), fmt(f["U"], 6)] for f in cmp_["filas"]])
    s, p = cmp_["filas"]
    if modo == "force":
        st.info(f"Con la misma fuerza de {gn(s['F'])} N, el sistema en serie almacena más energía porque es menos rígido.")
    else:
        st.info(f"Con la misma deformación de {gn(s['x'])} m, el sistema en paralelo almacena más energía porque es más rígido.")
    with st.expander("Ver explicación"):
        if modo == "force":
            st.latex(r"U = \frac{F^2}{2k_{eq}}")
            st.caption("Al mantener la fuerza, una menor rigidez produce mayor deformación y mayor energía almacenada.")
        else:
            st.latex(r"U = \frac{1}{2}k_{eq}x^2")
            st.caption("Al mantener la deformación, una mayor rigidez requiere más fuerza y almacena más energía.")
    for tipo, tit in (("U", "U – x"), ("UF", "U – F")):
        st.markdown(f"**{tit}**")
        st.plotly_chart(_fig_lineas(_spec_cmp(ks, s, p, tipo), 320), key=f"cmp_{tipo}", **ST)
    st.caption("Azul: serie · verde: paralelo. Los puntos marcan el estado actual.")


def _pdf(res, modo, valor, hist, cmp_) -> bytes:
    imgs = {"escena": escena_png(res, res["x"], False), "fx": _png_lineas(_spec_fx(res, "force")),
            "ux": _png_lineas(_spec_fx(res, "energy")), "ub": _png_barras(res["energies"], "Energía U (J)")}
    if cmp_:
        s, p = cmp_["filas"]
        imgs.update({f"c{i + 1}": _png_lineas(_spec_cmp(res["ks"], s, p, t)) for i, t in enumerate(("U", "UF"))})
    return sim.informe_pdf(res, modo, valor, hist, imgs, cmp_)


def _tab_reportes(res, modo, valor, cmp_) -> None:
    ss = st.session_state
    st.caption("El informe incluye resultados por resorte, gráficas, validación de k_eq y de la energía, caso patrón y la comparación serie vs. paralelo.")
    c1, c2 = st.columns(2)
    c3, c4 = st.columns(2)
    if c1.button("＋ Registrar simulación", **ST):
        ss.rs_hist.append(sim.snapshot(res, modo, valor, cmp_))
        ss.rs_msg = f"Simulación registrada ({len(ss.rs_hist)} en total)."
    if c2.button("Generar PDF", type="primary", **ST):
        with st.spinner("Armando el informe…"):
            ss.rs_pdf = _pdf(res, modo, valor, ss.rs_hist, cmp_)
        ss.rs_msg = "Informe PDF listo para descargar."
    c3.download_button("↓ Descargar CSV", sim.csv_registro(ss.rs_hist or [sim.snapshot(res, modo, valor, cmp_)]),
                       "datos_energia_elastica.csv", "text/csv", type="primary", **ST)
    if c4.button("Vaciar registro", **ST):
        ss.rs_hist, ss.rs_msg = [], "Registro vacío."
    if ss.get("rs_pdf"):
        st.download_button("↓ Descargar PDF generado", ss.rs_pdf, "informe_energia_elastica.pdf", "application/pdf", **ST)
    if ss.rs_msg:
        st.success(ss.rs_msg)
    if ss.rs_hist:
        _tabla(["N.º", "Fecha", "Configuración", "F (N)", "x (m)", "k_eq (N/m)", "U (J)"],
               [[i + 1, q["f"], NOMBRES[q["cfg"]], fmt(q["F"], 3), fmt(q["x"], 4), fmt(q["keq"], 3), fmt(q["U"], 4)] for i, q in enumerate(ss.rs_hist)])
    with st.expander("Barrido automático (una corrida por valor → CSV)"):
        if res["config"] == "individual":
            st.info("El barrido usa serie o paralelo (2 o más resortes).")
            return
        n = len(res["ks"])
        var = st.selectbox("Variable a barrer", ["valor"] + [f"k{i + 1}" for i in range(n)],
                           format_func=lambda v: "Entrada (F o x)" if v == "valor" else f"{v} (N/m)")
        d1, d2, d3 = st.columns(3)
        u = ("N" if modo == "force" else "m") if var == "valor" else "N/m"
        v0 = d1.number_input(f"Desde ({u})", min_value=-1e6 if var == "valor" else 0.001, key="rs_b0")
        v1 = d2.number_input(f"Hasta ({u})", min_value=-1e6 if var == "valor" else 0.001, key="rs_b1")
        pasos = d3.number_input("Pasos", 2, 200, key="rs_bn")
        if st.button("Ejecutar barrido"):
            params = {"k": res["ks"], "config": "serie" if res["config"] == "series" else "paralelo",
                      "modo": "fuerza" if modo == "force" else "deformacion", "valor": valor if valor != 0 else 1.0}
            try:
                ss.rs_barrido = sim.barrido(params, var, v0, v1, int(pasos))
            except ValueError as e:
                ss.rs_barrido = None
                st.error(f"⚠ {e}")
        if ss.get("rs_barrido") is not None:
            st.dataframe(ss.rs_barrido, hide_index=True, **ST)
            st.download_button("↓ Descargar barrido (CSV)", ss.rs_barrido.to_csv(index=False, sep=";", decimal=",", float_format="%.3f").encode("utf-8-sig"),
                               "barrido_energia_elastica.csv", "text/csv")


def _tab_validacion(res: dict) -> None:
    ss = st.session_state
    pat = sim.caso_patron()
    firma = (res["config"], tuple(res["ks"]), res["F"], res["x"])
    st.markdown("**Verificación de cálculos**")
    st.caption("Compara el simulador con las fórmulas teóricas.")
    if st.button("✔ Verificar cálculos", type="primary"):
        ss.rs_validado_firma = firma
    verificado = ss.get("rs_validado_firma") == firma
    nombres = {"N": "Fuerza", "N/m": "Rigidez equivalente", "J": "Energía total almacenada"}
    _tabla(["Comprobación", "Teórico", "Simulado", "Estado"],
           [[nombres.get(c["unidad"], c["comprobacion"]),
             f"{c['esperado']:.3f} {c['unidad']}", f"{c['obtenido']:.3f} {c['unidad']}",
             tag(c["ok"], "✓ Cumple", "✗ Revisar") if verificado else "Pendiente"]
            for i, c in enumerate(res["validacion"])])
    if verificado:
        ok_total = res["validacionOk"] and all(f["ok"] for f in pat)
        if ok_total:
            st.success("✓ Los cálculos coinciden dentro de la tolerancia establecida.")
        else:
            st.error("Hay comprobaciones fuera de tolerancia. Revisa los detalles y el caso de referencia.")
    with st.expander("Ver detalles"):
        st.caption(f"Tolerancia: {ph.exp2(ph.TOL_PCT)} %. Los valores muy pequeños se resumen como ≈ 0 %; el valor completo se conserva en la tabla.")
        st.latex(r"\mathrm{Error}\ (\%) = \frac{|\mathrm{simulado}-\mathrm{teórico}|}{|\mathrm{teórico}|}\times 100")
        st.caption("La fórmula relativa se aplica cuando el valor teórico es distinto de cero.")
        _tabla(["Comprobación / fórmula", "Error (%)", "Valor completo (%)"],
               [[c["comprobacion"].replace("Conservación de la energía", "Energía total almacenada"),
                 "≈ 0" if 0 < abs(c["error_pct"]) < min(0.0005, ph.TOL_PCT) else f"{c['error_pct']:.3g}",
                 repr(c["error_pct"])] for c in res["validacion"]])
    with st.expander("Ver caso de referencia"):
        st.caption("k₁ = 200 N/m · k₂ = 300 N/m · x = 0.05 m")
        _tabla(["Configuración", "k teórico (N/m)", "k simulado (N/m)", "U teórica (J)", "U simulada (J)", "Error k (%)", "Error U (%)"],
               [[f["cfg"], f"{f['k_teo']:.3f}", f"{f['k_sim']:.3f}", f"{f['u_teo']:.3f}", f"{f['u_sim']:.3f}",
                 repr(f["err_k"]), repr(f["err_u"])] for f in pat])


def _tab_porcentajes(res: dict, modo: str, valor: float, cmp_: dict | None) -> None:
    st.markdown("**Comparación de energía**")
    condicion = f"Misma fuerza aplicada: {gn(valor)} N." if modo == "force" else f"Misma deformación: {gn(valor)} m."
    st.caption(condicion)
    if abs(valor) < ph.EPS:
        st.info("Ambos sistemas almacenan 0 J. La diferencia porcentual no está definida con una referencia de 0 J.")
        return
    if cmp_ is None:
        st.info("Selecciona dos o más resortes para comparar serie y paralelo.")
        return
    serie, paralelo = cmp_["filas"]
    dif = cmp_["dif"]
    if not math.isfinite(dif):
        st.info("La energía de referencia es demasiado pequeña para calcular un porcentaje fiable.")
        return
    cambio = "Reducción" if dif < 0 else "Aumento" if dif > 0 else "Diferencia"
    _tabla(["Serie", "Paralelo", f"{cambio} respecto a serie"],
           [[f"{serie['U']:.3f} J", f"{paralelo['U']:.3f} J", f"{abs(dif):.2f} %"]])
    if dif == 0:
        st.success("Ambos sistemas almacenan la misma energía.")
    else:
        st.success(f"El sistema en paralelo almacena un **{abs(dif):.2f} % {'menos' if dif < 0 else 'más'} de energía** que el sistema en serie.")
    with st.expander("Ver explicación"):
        st.caption("La serie es la referencia. Esta diferencia compara configuraciones; no es un error del simulador.")
        st.latex(r"\mathrm{Diferencia}\ (\%) = \frac{U_{paralelo}-U_{serie}}{U_{serie}}\times 100")
        if modo == "force":
            st.markdown("Con la misma fuerza, el sistema menos rígido almacena más energía: **U = F² / (2k_eq)**.")
        else:
            st.markdown("Con la misma deformación, el sistema más rígido almacena más energía: **U = ½k_eq x²**.")


def _tarjetas(res: dict, modo: str) -> None:
    nok = sum(c["ok"] for c in res["validacion"])
    with _contenedor("rs_cards"):
        c1, c2 = st.columns(2)
        c1.markdown(_tarjeta("Energía elástica", fmt(res["U"], 6), "J", f"ΣUᵢ = {fmt(res['sumU'], 6)} J · {'✔' if res['validacionOk'] else '✘'} {nok}/{len(res['validacion'])}"), unsafe_allow_html=True)
        c2.markdown(_tarjeta("Constante equivalente", fmt(res["keq"], 5), "N/m", ph.NOMBRE_CFG[res["config"]]), unsafe_allow_html=True)
        c3, c4 = st.columns(2)
        c3.markdown(_tarjeta("Deformación total", fmt(res["x"], 6), "m", "Calculada: F / k_eq" if modo == "force" else "Entrada definida"), unsafe_allow_html=True)
        c4.markdown(_tarjeta("Fuerza aplicada", fmt(res["F"], 5), "N", f"|F − k_eq·x| = {fmt(abs(res['F'] - res['keq'] * res['x']), 8)} N"), unsafe_allow_html=True)


def _contenedor(clave: str):
    """Contenedor con clase CSS .st-key-<clave> (Streamlit reciente); sin clave en versiones antiguas."""
    try:
        return st.container(key=clave)
    except TypeError:
        return st.container()


# ─────────────────────────────── aplicación ─────────────────────────
def render() -> None:
    ss = st.session_state
    for k, v in _defaults().items():
        ss.setdefault(k, v)
    for k in [k for k in ss if k.startswith("rs_") and not k.endswith("_s") and True]:
        ss[k] = ss[k]                                   # conserva valores de widgets que hoy no se dibujan
    _css()
    st.markdown(
        '<header class="rs-brand">'
        '<div class="rs-logo" aria-hidden="true">'
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 64" fill="none">'
        '<path d="M5 34 C8 60 13 60 18 31 S27 3 31 31 S40 60 44 31 S53 3 57 31 S65 60 69 31 L75 45" '
        'stroke="#071521" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round"/>'
        '</svg></div><div class="rs-brand-copy">'
        '<h1>Energía elástica</h1>'
        '<p>Simulación interactiva de resortes en serie y paralelo</p>'
        '</div></header>', unsafe_allow_html=True)

    # PC: controles | simulación | gráficas (pantalla completa). Celular: se apilan en ese orden.
    izq, med, der = st.columns([1, 1.65, 1.4], gap="medium")
    with izq:
        with _contenedor("rs_izq"):
            st.markdown('<div class="rs-h">Panel de control</div>', unsafe_allow_html=True)
            _controles()
    cfg, modo = ss.rs_config, ss.rs_mode
    valor = float(ss[f"rs_in_{modo}"])
    nvis = 1 if cfg == "individual" else ss.rs_count
    ks = [float(ss[f"rs_k{i}"]) for i in range(nvis)]
    try:
        res = ph.resolver(cfg, ks, modo, valor)
    except ValueError as e:
        med.error(f"⚠ {e}")
        return
    cmp_ = ph.comparar(ks, "fuerza" if modo == "force" else "deformacion", valor) if cfg != "individual" and valor != 0 else None
    with med:
        with _contenedor("rs_med"):
            st.markdown('<div class="rs-h">Simulación animada</div>', unsafe_allow_html=True)
            t1, t2, t3 = st.tabs(["Sistema animado", "Energía por resorte", "Serie vs Paralelo"])
            with t1:
                _escena(res, _oscuro())
                _tarjetas(res, modo)
            with t2:
                _tab_barras(res)
            with t3:
                _tab_comparacion(res, cmp_, modo)
    with der:
        with _contenedor("rs_der"):
            st.markdown('<div class="rs-h">Gráficas</div>', unsafe_allow_html=True)
            _tab_graficas(res)
            # Secciones complementarias debajo de las gráficas, en la misma columna.
            tabs = st.tabs(["Validación", "Porcentajes", "Reportes"])
            with tabs[0]:
                _tab_validacion(res)
            with tabs[1]:
                _tab_porcentajes(res, modo, valor, cmp_)
            with tabs[2]:
                _tab_reportes(res, modo, valor, cmp_)


if __name__ == "__main__":
    st.set_page_config(page_title="Física Lab / Energía elástica", page_icon="∿", layout="wide")
    render()
