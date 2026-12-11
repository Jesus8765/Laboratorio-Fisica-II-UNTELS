"""
analisis.py  -  Análisis de resultados (semana 10).

Lee resultados/base_resultados.csv (semana 9) y calcula:
  A1  Error numérico: estadísticos por escenario y convergencia con el número de puntos
  A2  Tendencias: regresión log-log de delta_max sobre b y h (superficie E2)
  A3  Comparación de escenarios: efecto de un cambio de ±20 % en cada variable y voladizo vs apoyada
  A4  Sensibilidad local (±10 %) y propagación de incertidumbre (fórmula y Monte Carlo)
  A5  Efecto de escala: multiplicar b y h por un mismo factor

Ejecutar:  python analisis.py      (crea resultados/A*.png y resultados/analisis_resumen.csv)
"""
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import experimentos as ex
from simulation import run_simulation

CARPETA = "resultados"
# Incertidumbres relativas SUPUESTAS (desviación típica) para A4: valores de trabajo, no medidos
INCERT = {"F": 0.02, "L": 0.0005, "b": 0.01, "h": 0.005, "E": 0.05}


def leer_base(ruta=os.path.join(CARPETA, "base_resultados.csv")):
    with open(ruta, encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- A1
def estadisticos_error(filas):
    """Error numérico (%) por escenario: n, media, mediana, percentil 95 y máximo."""
    out = {}
    for esc in sorted({f["escenario"].split("_")[0] for f in filas}):
        e = np.array([float(f["error_pct"]) for f in filas if f["escenario"].startswith(esc + "_")])
        out[esc] = dict(n=len(e), media=e.mean(), mediana=np.median(e), p95=np.percentile(e, 95), maximo=e.max())
    e = np.array([float(f["error_pct"]) for f in filas])
    out["Todos"] = dict(n=len(e), media=e.mean(), mediana=np.median(e), p95=np.percentile(e, 95), maximo=e.max())
    return out


def convergencia(apoyo="cantilever", ns=(11, 21, 41, 81, 161, 321, 641, 1281)):
    """Error de la integración numérica frente al número de puntos (caso base)."""
    errs = []
    for n in ns:
        p = {**ex.BASE, "support": apoyo, "a": ex.A_FRAC[apoyo] * ex.BASE["L"], "n_points": n}
        errs.append(run_simulation(p)["error_pct"])
    ns = np.array(ns, float); errs = np.array(errs)
    ok = errs > 1e-12                                     # evita log(0)
    orden = -np.polyfit(np.log(ns[ok] - 1), np.log(errs[ok]), 1)[0]
    return ns, errs, float(orden)


# ---------------------------------------------------------------- A2
def regresion_bh(filas, apoyo="cantilever"):
    """Ajuste log(delta) = c + p·log(b) + q·log(h) sobre la superficie E2 (solo flexión, sin cortante)."""
    sel = [f for f in filas if f["escenario"].startswith(f"E2_{apoyo}")]
    b = np.log([float(f["b_m"]) for f in sel]); h = np.log([float(f["h_m"]) for f in sel])
    d = np.log([float(f["delta_max_m"]) for f in sel])
    X = np.column_stack([np.ones_like(b), b, h])
    coef, *_ = np.linalg.lstsq(X, d, rcond=None)
    pred = X @ coef
    r2 = 1 - np.sum((d - pred) ** 2) / np.sum((d - d.mean()) ** 2)
    return dict(n=len(sel), c=coef[0], p=coef[1], q=coef[2], r2=float(r2), max_dif=float(np.max(np.abs(pred - d))))


# ---------------------------------------------------------------- A3
def efecto_cambio(apoyo, frac=0.20):
    """Cambio relativo de delta_max al aumentar o reducir cada variable un frac (resto en el valor base)."""
    out = {}
    d0 = ex.correr("A3_base", apoyo, ex.A_FRAC[apoyo], ex.BASE)["delta_max"]
    for var in ex.NOMBRES:
        mas = ex.correr(f"A3_{var}", apoyo, ex.A_FRAC[apoyo], ex.BASE, **{var: ex.BASE[var] * (1 + frac)})["delta_max"]
        menos = ex.correr(f"A3_{var}", apoyo, ex.A_FRAC[apoyo], ex.BASE, **{var: ex.BASE[var] * (1 - frac)})["delta_max"]
        out[var] = (100 * (mas / d0 - 1), 100 * (menos / d0 - 1))
    return out


def razon_apoyos():
    """delta_max voladizo / viga apoyada con carga central, mismas dimensiones."""
    c = run_simulation({**ex.BASE, "support": "cantilever", "a": ex.BASE["L"]})["delta_max"]
    s = run_simulation({**ex.BASE, "support": "simply_supported", "a": ex.BASE["L"] / 2})["delta_max"]
    return c, s, c / s


# ---------------------------------------------------------------- A4
def incertidumbre(apoyo="cantilever", n_mc=2000, semilla=2026):
    """Incertidumbre relativa de delta_max: fórmula (suma cuadrática de exponente·u) y Monte Carlo."""
    contrib = {v: abs(ex.TEORICO[v]) * INCERT[v] for v in INCERT}
    u_formula = float(np.sqrt(sum(c ** 2 for c in contrib.values())))
    rng = np.random.default_rng(semilla)
    a_frac = ex.A_FRAC[apoyo]
    d0 = run_simulation({**ex.BASE, "support": apoyo, "a": a_frac * ex.BASE["L"]})["delta_max"]
    muestras = []
    for _ in range(n_mc):
        p = {v: ex.BASE[v] * (1 + INCERT[v] * rng.standard_normal()) for v in INCERT}
        p["support"] = apoyo; p["a"] = a_frac * p["L"]
        muestras.append(run_simulation(p)["delta_max"])
    m = np.array(muestras)
    return dict(contrib=contrib, u_formula=u_formula, u_mc=float(m.std() / d0), sesgo=float(m.mean() / d0 - 1),
                muestras=m / d0)


# ---------------------------------------------------------------- A5
def escala_conjunta(apoyo="cantilever", factores=(0.5, 1.0, 1.5, 2.0)):
    """Multiplica b y h por el mismo factor s: delta ~ s^-4 (= A^-2)."""
    a_frac = ex.A_FRAC[apoyo]
    d = [ex.correr("A5", apoyo, a_frac, ex.BASE, b=ex.BASE["b"] * s, h=ex.BASE["h"] * s)["delta_max"] for s in factores]
    return np.array(factores), np.array(d), float(np.polyfit(np.log(factores), np.log(d), 1)[0])


# ---------------------------------------------------------------- figuras
def fig_convergencia(ns, errs, orden):
    fig, ax = plt.subplots(figsize=(6.4, 4.0), dpi=200)
    ax.loglog(ns - 1, errs, "o-", color="#1f4e79", lw=1.8, label="error del simulador")
    ref = errs[0] * ((ns[0] - 1) / (ns - 1)) ** 2
    ax.loglog(ns - 1, ref, "--", color="#888", label="pendiente −2 (referencia)")
    ax.set_xlabel("Número de intervalos"); ax.set_ylabel("Error máximo respecto de la solución analítica (%)")
    ax.set_title(f"Convergencia de la integración numérica (orden ≈ {orden:.2f})", fontsize=10)
    ax.grid(True, which="both", alpha=.3); ax.legend(fontsize=8)
    fig.tight_layout(); return fig


def fig_tornado(contrib, u_mc, u_formula):
    fig, ax = plt.subplots(figsize=(6.4, 3.6), dpi=200)
    vars_ = sorted(contrib, key=contrib.get)
    ax.barh([f"{v} (±{INCERT[v]*100:.2g} %)" for v in vars_], [contrib[v] * 100 for v in vars_], color="#c55a11")
    ax.axvline(u_formula * 100, color="#1f4e79", ls="--", label=f"combinada: {u_formula*100:.1f} %  (Monte Carlo: {u_mc*100:.1f} %)")
    ax.set_xlabel("Contribución a la incertidumbre relativa de δmax (%)")
    ax.set_title("Contribución de cada variable (incertidumbres supuestas)", fontsize=10)
    ax.legend(fontsize=8); ax.grid(True, axis="x", alpha=.3)
    fig.tight_layout(); return fig


def fig_efecto(efecto):
    fig, ax = plt.subplots(figsize=(6.4, 3.8), dpi=200)
    vs = list(efecto); x = np.arange(len(vs))
    ax.bar(x - .2, [efecto[v][0] for v in vs], .4, color="#c55a11", label="+20 %")
    ax.bar(x + .2, [efecto[v][1] for v in vs], .4, color="#2e75b6", label="−20 %")
    ax.axhline(0, color="k", lw=.8); ax.set_xticks(x); ax.set_xticklabels(vs)
    ax.set_ylabel("Cambio de δmax (%)"); ax.set_title("Efecto de variar cada variable un 20 %", fontsize=10)
    ax.legend(fontsize=8); ax.grid(True, axis="y", alpha=.3)
    fig.tight_layout(); return fig


def ejecutar_todo(carpeta=CARPETA):
    os.makedirs(carpeta, exist_ok=True)
    filas = leer_base(os.path.join(carpeta, "base_resultados.csv"))
    R = {"error": estadisticos_error(filas)}
    ns, errs, orden = convergencia(); R["conv"] = (ns, errs, orden)
    R["reg"] = {ap: regresion_bh(filas, ap) for ap in ex.A_FRAC}
    R["efecto"] = {ap: efecto_cambio(ap) for ap in ex.A_FRAC}
    R["razon"] = razon_apoyos()
    R["inc"] = {ap: incertidumbre(ap) for ap in ex.A_FRAC}
    R["escala"] = {ap: escala_conjunta(ap) for ap in ex.A_FRAC}
    fig_convergencia(ns, errs, orden).savefig(os.path.join(carpeta, "A1_convergencia.png"))
    fig_efecto(R["efecto"]["cantilever"]).savefig(os.path.join(carpeta, "A3_efecto_20pct.png"))
    i = R["inc"]["cantilever"]
    fig_tornado(i["contrib"], i["u_mc"], i["u_formula"]).savefig(os.path.join(carpeta, "A4_incertidumbre.png"))
    plt.close("all")
    return R


if __name__ == "__main__":
    R = ejecutar_todo()
    print("A1 error por escenario (%):")
    for k, v in R["error"].items():
        print(f"  {k:6s} n={v['n']:5d} media={v['media']:.2e} mediana={v['mediana']:.2e} p95={v['p95']:.2e} max={v['maximo']:.2e}")
    print(f"   convergencia: orden = {R['conv'][2]:.2f}")
    for ap, r in R["reg"].items():
        print(f"A2 {ap}: p={r['p']:.4f} q={r['q']:.4f} R2={r['r2']:.6f} max_dif={r['max_dif']:.2e} n={r['n']}")
    for ap, e in R["efecto"].items():
        print("A3", ap, {k: (round(a, 1), round(b, 1)) for k, (a, b) in e.items()})
    print("A3 razón voladizo/apoyada: %.4g / %.4g = %.2f" % R["razon"])
    for ap, i in R["inc"].items():
        print(f"A4 {ap}: u_formula={i['u_formula']*100:.2f}% u_MC={i['u_mc']*100:.2f}% sesgo={i['sesgo']*100:.3f}%",
              {k: round(v * 100, 2) for k, v in i["contrib"].items()})
    for ap, (s, d, p) in R["escala"].items():
        print("A5", ap, np.round(d * 1e3, 4), "exponente", round(p, 3))
