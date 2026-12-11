"""pruebas_analisis.py - Comprobaciones del análisis de resultados (semana 10). Ejecutar: python pruebas_analisis.py"""
import numpy as np
import analisis as an
import experimentos as ex

n = 0
def ok(nombre, cond, det=""):
    global n; n += 1
    print(f"[{'OK ' if cond else 'FALLA'}] {nombre} {det}"); assert cond, nombre

filas = an.leer_base()
est = an.estadisticos_error(filas)
ok("A1: error máximo de toda la base < 0,002 %", est["Todos"]["maximo"] < 2e-3, f"({est['Todos']['maximo']:.2e} %)")
ns, errs, orden = an.convergencia()
ok("A1: orden de convergencia = 2 (regla del trapecio)", abs(orden - 2) < 0.05, f"(orden = {orden:.3f})")
ok("A1: el error decrece al refinar la malla", np.all(np.diff(errs) < 0))
for ap in ex.A_FRAC:
    r = an.regresion_bh(filas, ap)
    ok(f"A2 {ap}: exponentes de la regresión = (−1, −3), R² = 1", abs(r["p"] + 1) < 1e-9 and abs(r["q"] + 3) < 1e-9 and r["r2"] > 1 - 1e-12)
e = an.efecto_cambio("cantilever")
ok("A3: +20 % en L aumenta δ en 1,2³ − 1 = 72,8 %", abs(e["L"][0] - 72.8) < 1e-6)
ok("A3: −20 % en h aumenta δ en 1/0,8³ − 1 = 95,3 %", abs(e["h"][1] - (1 / 0.8**3 - 1) * 100) < 1e-6)
ok("A3: voladizo / apoyada con carga central = 16", abs(an.razon_apoyos()[2] - 16) < 1e-9)
i = an.incertidumbre("cantilever", n_mc=1000)
ok("A4: Monte Carlo coincide con la fórmula (±0,5 puntos)", abs(i["u_mc"] - i["u_formula"]) < 0.005, f"({i['u_mc']*100:.2f} % vs {i['u_formula']*100:.2f} %)")
i2 = an.incertidumbre("cantilever", n_mc=50); i3 = an.incertidumbre("cantilever", n_mc=50)
ok("A4: Monte Carlo reproducible (semilla fija)", np.allclose(i2["muestras"], i3["muestras"]))
s, d, p = an.escala_conjunta("cantilever")
ok("A5: escalar b y h por s da δ ∝ s⁻⁴", abs(p + 4) < 1e-9)
print(f"\nTodas las pruebas pasaron: {n} comprobaciones.")
