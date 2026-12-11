"""
pruebas_consistencia.py  -  Pruebas de consistencia física del prototipo v1.
Ejecutar:  python pruebas_consistencia.py
"""
import os
import tempfile

import matplotlib
matplotlib.use("Agg")
import numpy as np
from matplotlib.figure import Figure

import graficos as gr
import physics as ph
from simulation import guardar_csv, run_simulation

rng = np.random.default_rng(2026)          # semilla fija: resultados reproducibles
APOYOS = ("cantilever", "simply_supported")
E0 = 200e9
BASE = dict(F=1000.0, L=2.0, b=0.05, h=0.10, E=E0)
resumen = []


def registrar(nombre, ok, detalle=""):
    resumen.append((nombre, ok, detalle))
    print(f"[{'OK ' if ok else 'FALLA'}] {nombre}  {detalle}")
    assert ok, nombre


def caso_aleatorio(apoyo):
    """Parámetros aleatorios dentro del dominio propuesto (Tabla 7)."""
    L = rng.uniform(0.5, 5.0)
    return dict(support=apoyo, F=rng.uniform(10, 5000), L=L, a=rng.uniform(0.05, 0.95) * L,
                b=rng.uniform(0.01, 0.30), h=rng.uniform(0.01, 0.50),
                E=float(rng.choice([10e9, 70e9, 200e9])))


# 1) Condiciones de frontera ---------------------------------------------------
L = BASE["L"]; I0 = ph.momento_inercia(BASE["b"], BASE["h"])
esc = BASE["F"] * L**2 / (E0 * I0)             # escala de giro para comparar
x_e = np.array([0.0, 1e-6 * L])
d = ph.deflexion_analitica(x_e, "cantilever", BASE["F"], 1.2, L, E0, I0)
registrar("Frontera voladizo: δ(0) = 0 y δ'(0) = 0 (analítica)",
          d[0] == 0 and abs((d[1] - d[0]) / (1e-6 * L)) < 1e-4 * esc)
r = run_simulation({**BASE, "support": "cantilever", "a": 1.2})
registrar("Frontera voladizo: δ(0) = 0 y δ'(0) = 0 (numérica)",
          r["delta_numerica"][0] == 0 and abs(r["delta_numerica"][1] / (r["x"][1])) < 1e-2 * esc)   # pendiente del primer paso ~ O(Δx)
r = run_simulation({**BASE, "support": "simply_supported", "a": 0.7})
registrar("Frontera apoyada: δ(0) = δ(L) = 0 (analítica y numérica)",
          abs(r["delta_analitica"][0]) < 1e-15 and abs(r["delta_analitica"][-1]) < 1e-12 * esc * L
          and abs(r["delta_numerica"][0]) < 1e-15 and abs(r["delta_numerica"][-1]) < 1e-12 * esc * L)

# 2) Linealidad: δ(2F) = 2·δ(F) -----------------------------------------------
mx = 0.0
for _ in range(100):
    p = caso_aleatorio(APOYOS[rng.integers(2)])
    d1 = run_simulation(p)["delta_max"]
    d2 = run_simulation({**p, "F": 2 * p["F"]})["delta_max"]
    mx = max(mx, abs(d2 / d1 - 2) / 2 * 100)
registrar("Linealidad: δ(2F) = 2·δ(F) en 100 casos aleatorios", mx < 1e-9, f"(desviación máx. = {mx:.1e} %)")

# 3) Reciprocidad de Maxwell: δ en x=p por carga en q  =  δ en x=q por carga en p
mx = 0.0
for apoyo in APOYOS:
    for _ in range(100):
        p = caso_aleatorio(apoyo); Lp = p["L"]; I = ph.momento_inercia(p["b"], p["h"])
        pp, qq = rng.uniform(0.05, 0.95, 2) * Lp
        d_pq = ph.deflexion_analitica(np.array([pp]), apoyo, p["F"], qq, Lp, p["E"], I)[0]
        d_qp = ph.deflexion_analitica(np.array([qq]), apoyo, p["F"], pp, Lp, p["E"], I)[0]
        mx = max(mx, abs(d_pq - d_qp) / abs(d_pq) * 100)
registrar("Reciprocidad de Maxwell en 200 casos (2 apoyos)", mx < 1e-9, f"(diferencia máx. = {mx:.1e} %)")

# 4) Simetría de la viga simplemente apoyada: δmax(a) = δmax(L − a)
mx = 0.0
for _ in range(100):
    p = caso_aleatorio("simply_supported")
    d1 = run_simulation(p)["delta_max"]
    d2 = run_simulation({**p, "a": p["L"] - p["a"]})["delta_max"]
    mx = max(mx, abs(d1 - d2) / d1 * 100)
registrar("Simetría: δmax(a) = δmax(L − a) en 100 casos", mx < 0.01, f"(diferencia máx. = {mx:.1e} %)")

# 5) Continuidad de δ en x = a (se evalúa a ambos lados de la carga)
mx = 0.0
for apoyo in APOYOS:
    for _ in range(50):
        p = caso_aleatorio(apoyo); I = ph.momento_inercia(p["b"], p["h"]); e = 1e-9 * p["L"]
        dl = ph.deflexion_analitica(np.array([p["a"] - e]), apoyo, p["F"], p["a"], p["L"], p["E"], I)[0]
        dr = ph.deflexion_analitica(np.array([p["a"] + e]), apoyo, p["F"], p["a"], p["L"], p["E"], I)[0]
        mx = max(mx, abs(dl - dr) / abs(dl) * 100)
registrar("Continuidad de δ en x = a (100 casos)", mx < 1e-4, f"(salto máx. = {mx:.1e} %)")

# 6) Solución numérica frente a analítica en 300 casos aleatorios ---------------
errs = []
for _ in range(300):
    p = caso_aleatorio(APOYOS[rng.integers(2)])
    errs.append(run_simulation(p)["error_pct"])
registrar("Error numérico < 1 % en 300 casos aleatorios", max(errs) < 1.0,
          f"(máximo = {max(errs):.5f} %, media = {np.mean(errs):.5f} %)")

# 7) Máximo del simulador frente a la fórmula cerrada (500 puntos...) --------------
mx = 0.0
for _ in range(200):
    p = caso_aleatorio(APOYOS[rng.integers(2)]); p["n_points"] = 2001
    r = run_simulation(p)
    ref = ph.flecha_maxima_cerrada(p["support"], p["F"], p["a"], p["L"], p["E"], r["I"])
    mx = max(mx, abs(r["delta_max"] - ref) / ref * 100)
registrar("δmax del simulador = fórmula cerrada (200 casos, 2001 puntos)", mx < 0.01, f"(diferencia máx. = {mx:.1e} %)")

# 8) Momento máximo y equilibrio ---------------------------------------------------
mx = 0.0
for apoyo in APOYOS:
    for _ in range(100):
        p = caso_aleatorio(apoyo)
        x = np.unique(np.concatenate([np.linspace(0, p["L"], 4001), [p["a"]]]))
        M = ph.momento_flector(x, apoyo, p["F"], p["a"], p["L"])
        mx = max(mx, abs(np.max(np.abs(M)) - ph.momento_maximo(apoyo, p["F"], p["a"], p["L"])) /
                 ph.momento_maximo(apoyo, p["F"], p["a"], p["L"]) * 100)
registrar("Momento flector máximo del diagrama = F·a (voladizo) y F·a·b'/L (apoyada)", mx < 1e-9,
          f"(diferencia máx. = {mx:.1e} %)")

# 9) Validación de entradas -------------------------------------------------------
invalidos = [
    {**BASE, "support": "cantilever", "F": 0.0},
    {**BASE, "support": "cantilever", "b": -0.05},
    {**BASE, "support": "cantilever", "a": 3.0},
    {**BASE, "support": "simply_supported", "a": BASE["L"]},
    {**BASE, "support": "empotrada_doble"},
    {k: v for k, v in BASE.items() if k != "E"} | {"support": "cantilever"},
    {**BASE, "support": "cantilever", "h": float("nan")},
]
rechazados = 0
for q in invalidos:
    try:
        run_simulation(q)
    except ValueError:
        rechazados += 1
registrar("Validación de entradas: casos inválidos rechazados", rechazados == len(invalidos),
          f"({rechazados} de {len(invalidos)})")

# 10) Advertencias -----------------------------------------------------------------
r_ok = run_simulation({**BASE, "support": "cantilever", "a": 2.0})
r_corta = run_simulation({**BASE, "support": "cantilever", "a": 0.5, "L": 0.5, "h": 0.1})     # L/h = 5
r_grande = run_simulation({**BASE, "support": "cantilever", "a": 2.0, "F": 5e5, "E": 10e9})  # δ/L > 0.05
r_fluye = run_simulation({**BASE, "support": "cantilever", "a": 2.0, "sigma_y": 10e6})       # σ = 24 MPa > 10 MPa
registrar("Advertencias: ninguna en el caso normal; cortante, δ/L y σy se detectan",
          len(r_ok["warnings"]) == 0 and len(r_corta["warnings"]) >= 1
          and any("pequeñas deformaciones" in w for w in r_grande["warnings"])
          and any("fluencia" in w for w in r_fluye["warnings"]))

# 11) Registro CSV ---------------------------------------------------------------------
with tempfile.TemporaryDirectory() as carpeta:
    ruta = os.path.join(carpeta, "c.csv")
    guardar_csv(r_ok, ruta); guardar_csv(r_corta, ruta)
    lineas = open(ruta, encoding="utf-8").read().strip().split("\n")
    registrar("CSV: encabezado + 2 filas con id 1 y 2",
              len(lineas) == 3 and lineas[1].startswith("1,") and lineas[2].startswith("2,"))

# 12) Gráficas ----------------------------------------------------------------------------
r = run_simulation({**BASE, "support": "simply_supported", "a": 0.7})
figs = [gr.fig_deformada(r), gr.fig_deformada(r, fraccion_carga=0.5), gr.fig_momento(r),
        gr.fig_comparacion(r), gr.fig_carga_deflexion({**BASE, "support": "simply_supported", "a": 0.7})]
registrar("Gráficas: 5 figuras generadas sin error", all(isinstance(f, Figure) for f in figs))

# 13) Corrección por cortante (v2) -----------------------------------------------------
G0 = ph.modulo_cortante(E0, 0.30); A0 = BASE["b"] * BASE["h"]
r = run_simulation({**BASE, "support": "cantilever", "a": L, "shear": True, "nu": 0.30, "kappa": 5 / 6})
ref_ve = BASE["F"] * L**3 / (3 * E0 * I0) + BASE["F"] * L / ((5 / 6) * G0 * A0)
r2 = run_simulation({**BASE, "support": "simply_supported", "a": L / 2, "shear": True, "nu": 0.30, "kappa": 5 / 6})
ref_ap = BASE["F"] * L**3 / (48 * E0 * I0) + BASE["F"] * L / (4 * (5 / 6) * G0 * A0)
registrar("Cortante: δ = FL³/3EI + FL/κGA (voladizo) y FL³/48EI + FL/4κGA (apoyada)",
          abs(r["delta_max"] - ref_ve) / ref_ve < 1e-9 and abs(r2["delta_max"] - ref_ap) / ref_ap < 1e-9)

mx = 0.0
for _ in range(100):
    p = caso_aleatorio("cantilever"); p["a"] = p["L"]; nu = rng.uniform(0.1, 0.45); kp = rng.choice([2 / 3, 5 / 6])
    rr = run_simulation({**p, "shear": True, "nu": nu, "kappa": kp})
    previsto = (1 + nu) * (p["h"] / p["L"])**2 / (2 * kp) * 100
    mx = max(mx, abs(rr["aumento_cortante_pct"] - previsto) / previsto * 100)
registrar("Cortante: aumento = (1+ν)(h/L)²/(2κ) en 100 casos (voladizo, carga en el extremo)", mx < 1e-6,
          f"(diferencia máx. = {mx:.1e} %)")

sin = run_simulation({**BASE, "support": "simply_supported", "a": 0.7})
con = run_simulation({**BASE, "support": "simply_supported", "a": 0.7, "shear": True})
registrar("Cortante: desactivado = sin aporte; activado = flecha mayor; error numérico igual",
          np.all(sin["delta_cortante"] == 0) and con["delta_max"] > sin["delta_max"]
          and abs(con["error_pct"] - sin["error_pct"]) < 1e-12)

invalidos_v2 = [{**BASE, "support": "cantilever", "a": L, "shear": True, "nu": 0.6},
                {**BASE, "support": "cantilever", "a": L, "shear": True, "kappa": 1.5}]
rech = 0
for q in invalidos_v2:
    try:
        run_simulation(q)
    except ValueError:
        rech += 1
registrar("Cortante: ν y κ no válidos rechazados", rech == 2, f"({rech} de 2)")

# 14) Advertencia por cortante según el aumento estimado (no según L/h fija) ------------
v15 = run_simulation({**BASE, "support": "cantilever", "a": 1.5, "L": 1.5, "h": 0.1})            # L/h = 15
a15 = run_simulation({**BASE, "support": "simply_supported", "a": 0.75, "L": 1.5, "h": 0.1})     # L/h = 15
registrar("Advertencia por cortante: con L/h = 15 no avisa en voladizo (≈0,35 %) pero sí en viga apoyada (≈1,4 %)",
          len(v15["warnings"]) == 0 and any("cortante" in w for w in a15["warnings"]),
          f"(voladizo {v15['aumento_cortante_est_pct']:.2f} %, apoyada {a15['aumento_cortante_est_pct']:.2f} %)")

print(f"\nTodas las pruebas pasaron: {len(resumen)} grupos de comprobaciones.")
