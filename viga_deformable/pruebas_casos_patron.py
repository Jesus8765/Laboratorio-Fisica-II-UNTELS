"""
pruebas_casos_patron.py  -  Pruebas de consistencia física del primer código.
Ejecutar:  python pruebas_casos_patron.py
"""
import numpy as np
import physics as ph
from simulation import run_simulation, curva_carga_deflexion

E = 200e9
BASE = dict(F=1000.0, L=2.0, b=0.05, h=0.10, E=E)
I0 = ph.momento_inercia(BASE["b"], BASE["h"])
resultados = []


def prueba(nombre, valor, esperado, tol_pct):
    err = abs(valor - esperado) / abs(esperado) * 100
    ok = err <= tol_pct
    resultados.append((nombre, valor, esperado, err, ok))
    print(f"[{'OK ' if ok else 'FALLA'}] {nombre}: obtenido={valor:.6e}  esperado={esperado:.6e}  error={err:.4f} %")
    assert ok, nombre


# 1) Voladizo con carga en el extremo: delta_max = F*L^3/(3*E*I)
r = run_simulation({**BASE, "support": "cantilever", "a": BASE["L"]})
prueba("Voladizo, carga en el extremo (analítica)", r["delta_max"], BASE["F"]*BASE["L"]**3/(3*E*I0), 1e-9)
prueba("Voladizo, carga en el extremo (numérica)", r["delta_max"]*(1+r["error_pct"]/100), BASE["F"]*BASE["L"]**3/(3*E*I0), 1.0)

# 2) Simplemente apoyada con carga central: delta_max = F*L^3/(48*E*I)
r = run_simulation({**BASE, "support": "simply_supported", "a": BASE["L"]/2})
prueba("Apoyada, carga central (analítica)", r["delta_max"], BASE["F"]*BASE["L"]**3/(48*E*I0), 1e-9)
assert r["error_pct"] < 1.0, "error numérico >= 1 %"
print(f"[OK ] Apoyada, carga central: error numérico = {r['error_pct']:.6f} %")

# 3) Voladizo con carga a distancia a < L: delta_max = F*a^2*(3L-a)/(6EI)
a = 1.2
r = run_simulation({**BASE, "support": "cantilever", "a": a})
prueba("Voladizo, carga en a = 1,2 m", r["delta_max"], BASE["F"]*a**2*(3*BASE["L"]-a)/(6*E*I0), 1e-9)
print(f"      error numérico = {r['error_pct']:.6f} %")

# 4) Simplemente apoyada con carga descentrada: fórmula cerrada del máximo
for a in (0.5, 0.8, 1.3, 1.5):
    r = run_simulation({**BASE, "support": "simply_supported", "a": a})
    ref = ph.flecha_maxima_cerrada("simply_supported", BASE["F"], a, BASE["L"], E, I0)
    prueba(f"Apoyada, carga en a = {a} m (máximo vs. fórmula cerrada)", r["delta_max"], ref, 0.01)
    assert r["error_pct"] < 1.0, "error numérico >= 1 %"

# 5) Relaciones de escala (doble altura -> 1/8; doble ancho -> 1/2; doble longitud -> x8; doble E -> 1/2)
base = run_simulation({**BASE, "support": "cantilever", "a": BASE["L"]})["delta_max"]
prueba("Escala: h x 2 => delta/8", run_simulation({**BASE, "h": 0.2, "support": "cantilever", "a": BASE["L"]})["delta_max"], base/8, 1e-9)
prueba("Escala: b x 2 => delta/2", run_simulation({**BASE, "b": 0.1, "support": "cantilever", "a": BASE["L"]})["delta_max"], base/2, 1e-9)
prueba("Escala: L x 2 => delta x 8", run_simulation({**BASE, "L": 4.0, "support": "cantilever", "a": 4.0})["delta_max"], base*8, 1e-9)
prueba("Escala: E x 2 => delta/2", run_simulation({**BASE, "E": 2*E, "support": "cantilever", "a": BASE["L"]})["delta_max"], base/2, 1e-9)

# 6) Linealidad carga-deflexión y energía: U = área bajo la curva F-delta(a)
params = {**BASE, "support": "cantilever", "a": 1.2}
Fs, dms, _ = curva_carga_deflexion(params, n_pasos=50)
ratio = dms[1:] / Fs[1:]
assert np.allclose(ratio, ratio[0]), "la curva F-delta no es lineal"
print("[OK ] Curva carga-deflexión lineal (delta_max/F constante)")
r = run_simulation(params)
d_carga = float(np.interp(params["a"], r["x"], r["delta_analitica"]))
Fgrid = np.linspace(0, params["F"], 101)
area = np.trapezoid(Fgrid * (d_carga / params["F"]), Fgrid) if hasattr(np, "trapezoid") else np.trapz(Fgrid * (d_carga / params["F"]), Fgrid)
prueba("Energía U = 1/2*F*delta(a) vs. área bajo F-delta", r["U"], area, 1e-6)

print("\nTodas las pruebas pasaron:", len(resultados), "comprobaciones numéricas.")
