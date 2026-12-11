"""
ejemplo_primera_corrida.py  -  Primera ejecución del simulador (semana 6).
Ejemplo ilustrativo: voladizo de acero, L = 2 m, F = 1 kN en el extremo libre, b = 0,05 m, h = 0,10 m.
Genera: primera_corrida.png y corridas.csv
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import physics as ph
from simulation import run_simulation, guardar_csv, curva_carga_deflexion

params = dict(support="cantilever", F=1000.0, a=2.0, L=2.0, b=0.05, h=0.10,
              E=ph.MATERIALES["Acero estructural"])
r = run_simulation(params)
guardar_csv(r, "corridas.csv")

print("=== Primera corrida: voladizo de acero ===")
print(f"I          = {r['I']:.4e} m^4")
print(f"delta_max  = {r['delta_max']*1e3:.4f} mm  (en x = {r['x_max']:.2f} m)")
print(f"k          = {r['k']/1e3:.2f} kN/m")
print(f"sigma_max  = {r['sigma_max']/1e6:.2f} MPa")
print(f"U          = {r['U']:.4f} J")
print(f"L/h        = {r['L_over_h']:.1f}")
print(f"error num. = {r['error_pct']:.6f} %")
print("advertencias:", r["warnings"] or "ninguna")

fig, ax = plt.subplots(1, 3, figsize=(13, 3.6))
x = r["x"]
escala = 50
ax[0].plot(x, np.zeros_like(x), color="#1f4e79", lw=6, alpha=0.35, label="viga sin carga")
ax[0].plot(x, -r["delta_analitica"] * escala, "r-", lw=2, label=f"deformada (×{escala})")
ax[0].set_xlabel("x (m)"); ax[0].set_ylabel("posición vertical ampliada (m)")
ax[0].set_title("Deformada de la viga"); ax[0].legend(); ax[0].grid(alpha=.3)

ax[1].plot(x, r["delta_analitica"] * 1e3, "b-", lw=2, label="analítica")
ax[1].plot(x[::25], r["delta_numerica"][::25] * 1e3, "ko", ms=4, label="numérica")
ax[1].set_xlabel("x (m)"); ax[1].set_ylabel("δ (mm), positiva hacia abajo")
ax[1].set_title(f"Analítica vs. numérica (error = {r['error_pct']:.4f} %)"); ax[1].legend(); ax[1].grid(alpha=.3)

Fs, dms, _ = curva_carga_deflexion(params, 20)
ax[2].plot(dms * 1e3, Fs, "g-o", ms=3)
ax[2].set_xlabel("δmax (mm)"); ax[2].set_ylabel("F (N)")
ax[2].set_title("Curva carga–deflexión"); ax[2].grid(alpha=.3)
plt.tight_layout(); plt.savefig("primera_corrida.png", dpi=200)
print("Figura guardada: primera_corrida.png")
