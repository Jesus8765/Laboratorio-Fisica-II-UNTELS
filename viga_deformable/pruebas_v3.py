"""pruebas_v3.py - Comprobaciones de las funciones nuevas del simulador v3 (semana 11). Ejecutar: python pruebas_v3.py"""
import numpy as np

import physics as ph
import validacion as va
from simulation import run_simulation

n = 0
def ok(nombre, cond, det=""):
    global n; n += 1
    print(f"[{'OK ' if cond else 'FALLA'}] {nombre} {det}"); assert cond, nombre

B = dict(L=2.0, b=0.05, h=0.10, E=200e9)
I = ph.momento_inercia(B["b"], B["h"]); EI = B["E"] * I
w = 500.0; W = w * B["L"]

# 1) Carga uniforme: valores de libro
for ap, k in (("cantilever", 1 / 8), ("simply_supported", 5 / 384)):
    r = run_simulation({**B, "support": ap, "load": "uniform", "w": w})
    ok(f"Uniforme {ap}: δmax = {'wL⁴/8EI' if ap == 'cantilever' else '5wL⁴/384EI'}",
       abs(r["delta_max"] - k * w * B["L"]**4 / EI) < 1e-12 * r["delta_max"])
    ok(f"Uniforme {ap}: curva numérica = analítica (< 0,001 %)",
       np.max(np.abs(r["delta_numerica"] - r["delta_analitica"])) / r["delta_max"] < 1e-5)
    ok(f"Uniforme {ap}: la resultante es F = wL", abs(r["params"]["F"] - W) < 1e-9)

# 2) Cociente carga uniforme / carga puntual equivalente (misma resultante)
c_u = run_simulation({**B, "support": "cantilever", "load": "uniform", "w": w})["delta_max"]
c_p = run_simulation({**B, "support": "cantilever", "F": W, "a": B["L"]})["delta_max"]
s_u = run_simulation({**B, "support": "simply_supported", "load": "uniform", "w": w})["delta_max"]
s_p = run_simulation({**B, "support": "simply_supported", "F": W, "a": B["L"] / 2})["delta_max"]
ok("Cociente uniforme/puntual: voladizo 3/8 y apoyada 5/8", abs(c_u / c_p - 3 / 8) < 1e-12 and abs(s_u / s_p - 5 / 8) < 1e-12)

# 3) Momentos y esfuerzos
r = run_simulation({**B, "support": "simply_supported", "load": "uniform", "w": w})
ok("Uniforme apoyada: Mmax = wL²/8 y σ = M/S", abs(np.max(r["M"]) - w * B["L"]**2 / 8) < 1e-6 and
   abs(r["sigma_max"] - w * B["L"]**2 / 8 / r["S"]) < 1e-3)
# 4) Cortante con carga uniforme
G = ph.modulo_cortante(B["E"], 0.30)
r = run_simulation({**B, "support": "simply_supported", "load": "uniform", "w": w, "shear": True, "nu": 0.30, "kappa": 5 / 6})
ok("Uniforme apoyada: δs(L/2) = wL²/(8κGA)", abs(r["delta_cortante"][np.argmax(r["delta_analitica"])] - w * B["L"]**2 / (8 * 5 / 6 * G * B["b"] * B["h"])) < 1e-12)
# 5) Energía: U = 1/2 ∫ w δ dx
r = run_simulation({**B, "support": "cantilever", "load": "uniform", "w": w, "n_points": 2001})
ok("Uniforme voladizo: U = w²L⁵/(40EI)", abs(r["U"] - w**2 * B["L"]**5 / (40 * EI)) < 1e-6 * r["U"])
# 6) MEF independiente con carga uniforme
emax, emed = va.comparar_mef_uniforme()
ok("Uniforme frente a MEF (100 casos): diferencia máx. < 0,01 %", emax < 1e-2, f"({emax:.1e} %)")
# 7) Estabilidad lateral
base = np.sqrt(B["E"] * (B["h"] * B["b"]**3 / 12) * ph.modulo_cortante(B["E"], 0.30) * ph.constante_torsion(B["b"], B["h"]))
r = run_simulation({**B, "support": "cantilever", "F": 1000.0, "a": 2.0})
ok("Lateral voladizo: λ = 4,013·√(EIyGJ)/(L²F)", abs(r["factor_lateral"] - 4.013 * base / 4 / 1000) < 1e-9)
ok("Lateral: J de una sección muy esbelta tiende a h·b³/3", abs(ph.constante_torsion(0.001, 0.1) / (0.1 * 0.001**3 / 3) - 1) < 0.01)
ok("Lateral: sección con b ≥ h no aplica (None)", run_simulation({**B, "b": 0.1, "h": 0.1, "support": "cantilever", "F": 1000.0, "a": 2.0})["factor_lateral"] is None)
# λ ∝ 1/L² (voladizo, carga en el extremo) y ∝ 1/F
r2 = run_simulation({**B, "L": 4.0, "support": "cantilever", "F": 1000.0, "a": 4.0})
ok("Lateral: duplicar L divide λ entre 4", abs(r["factor_lateral"] / r2["factor_lateral"] - 4) < 1e-9)
# Advertencia
rs = run_simulation({"support": "cantilever", "F": 2000.0, "a": 5.0, "L": 5.0, "b": 0.01, "h": 0.30, "E": 200e9})
ok("Lateral: una sección muy esbelta (h/b = 30, L = 5 m) genera advertencia", any("lateral" in s.lower() for s in rs["warnings"]), f"(λ = {rs['factor_lateral']:.2f})")
# Compatibilidad con v2
ok("Compatibilidad: carga puntual sin 'load' da el mismo resultado que antes", abs(r["delta_max"] - 1000 * 8 / (3 * EI)) < 1e-12)
print(f"\nTodas las pruebas pasaron: {n} comprobaciones.")
