"""
pruebas_experimentos.py  -  Comprobaciones de la experimentación numérica (semana 9).
Ejecutar:  python pruebas_experimentos.py
"""
import csv
import os
import tempfile

import numpy as np

import experimentos as ex
import physics as ph

ok = []


def registrar(nombre, cond, detalle=""):
    ok.append(cond)
    print(f"[{'OK ' if cond else 'FALLA'}] {nombre}  {detalle}")
    assert cond, nombre


# 1) Exponentes de sensibilidad iguales a los de la teoría (en los dos apoyos)
for ap in ex.A_FRAC:
    s = ex.sensibilidad(ap, escenario="T1")
    dif = max(abs(s[v]["exponente"] - ex.TEORICO[v]) for v in s)
    registrar(f"E1 {ap}: exponentes F, L, b, h, E = +1, +3, −1, −3, −1", dif < 1e-9, f"(diferencia máx. = {dif:.1e})")

# 2) Superficie: monotonía (δ baja al aumentar b o h) y razón de extremos = 10 · 15³
b = np.linspace(0.02, 0.20, 19); h = np.linspace(0.02, 0.30, 19)
Z = ex.superficie_bh("cantilever", 1.0, ex.BASE, b, h)
registrar("E2: δ decrece al aumentar b y al aumentar h", np.all(np.diff(Z, axis=1) < 0) and np.all(np.diff(Z, axis=0) < 0))
registrar("E2: razón entre extremos = (200/20)·(300/20)³ = 33 750", abs(Z.max() / Z.min() - 33750) < 1e-6 * 33750)

# 3) Área constante: δ·r = constante y el óptimo coincide con la fórmula cerrada
A0 = ex.BASE["b"] * ex.BASE["h"]
for ap in ex.A_FRAC:
    err = 0.0
    for rm in (1, 2, 3, 4, 6):
        o = ex.optimo_area_constante(ap, ex.A_FRAC[ap], ex.BASE, A0, rm)
        err = max(err, abs(o["delta"] - ex.delta_cerrado_area_cte(ap, ex.BASE, A0, o["r"])) / o["delta"])
        assert o["activa"] == "h/b" and abs(o["r"] - rm) < 1e-9
    registrar(f"E3 {ap}: óptimo = fórmula cerrada y la restricción h/b está activa", err < 1e-9, f"(dif. máx. = {err:.1e})")
o3, o6 = (ex.optimo_area_constante("cantilever", 1.0, ex.BASE, A0, r) for r in (3, 6))
registrar("E3: duplicar r_max reduce δ a la mitad", abs(o6["delta"] / o3["delta"] - 0.5) < 1e-9)
registrar("E3: sin solución si L/h mínimo es incompatible",
          ex.optimo_area_constante("cantilever", 1.0, ex.BASE, A0, 6, lh_min=100.0) is None)

# 4) Posición: voladizo δ(a)/δ(L) = (a/L)²(3 − a/L)/2 ; apoyada simétrica y máxima en el centro
fr = np.array([0.1, 0.3, 0.5, 0.7, 0.9, 1.0])
d = ex.efecto_posicion("cantilever", fr, escenario="T4")
registrar("E4 voladizo: δ(a)/δ(L) = (a/L)²(3 − a/L)/2",
          np.allclose(d / d[-1], fr**2 * (3 - fr) / 2, rtol=1e-9))
fa = np.linspace(0.05, 0.95, 19)
da = ex.efecto_posicion("simply_supported", fa, escenario="T4")
registrar("E4 apoyada: simétrica respecto de a = L/2 y máxima en el centro",
          np.allclose(da, da[::-1], rtol=1e-6) and int(np.argmax(da)) == 9)

# 5) Material: δ inversamente proporcional a E
m = ex.efecto_material("cantilever", escenario="T5")
registrar("E5: δ·E constante entre materiales",
          np.allclose([m[k] * ph.MATERIALES[k] for k in m], m["Acero estructural"] * 200e9, rtol=1e-9))

# 6) Cortante: voladizo, aumento = (1+ν)(h/L)²/(2κ); apoyada con carga central = 4 veces el del voladizo
lhs = (2, 5, 10, 20)
c = dict(ex.cortante_esbeltez("cantilever", lhs, escenario="T6"))
a = dict(ex.cortante_esbeltez("simply_supported", lhs, escenario="T6"))
registrar("E6: aumento del voladizo = (1+ν)/(2κ)·(h/L)²",
          all(abs(c[l] - 100 * 1.3 / (2 * 5 / 6) / l**2) < 1e-6 for l in lhs))
registrar("E6: la viga apoyada con carga central sufre 4 veces más el efecto del cortante",
          all(abs(a[l] / c[l] - 4.0) < 1e-6 for l in lhs))

# 7) Base de resultados: reproducible y con trazabilidad
ex._registro.clear()
ex.sensibilidad("cantilever", escenario="T7")
f1 = [dict(r) for r in ex._registro]
ex._registro.clear()
ex.sensibilidad("cantilever", escenario="T7")
f2 = [dict(r) for r in ex._registro]
igual = all({k: v for k, v in x.items() if k not in ("fecha_hora", "id_corrida")} ==
            {k: v for k, v in y.items() if k not in ("fecha_hora", "id_corrida")} for x, y in zip(f1, f2))
registrar("Base de resultados: corridas reproducibles (mismos parámetros, mismos resultados)", igual and len(f1) == 45)
with tempfile.TemporaryDirectory() as d_:
    ex.guardar_base(os.path.join(d_, "b.csv"))
    filas = list(csv.DictReader(open(os.path.join(d_, "b.csv"), encoding="utf-8")))
    registrar("Base de resultados: CSV con columna 'escenario' y una fila por corrida",
              len(filas) == 45 and "escenario" in filas[0] and filas[0]["escenario"].startswith("T7"))

print(f"\nTodas las pruebas pasaron: {len(ok)} comprobaciones.")
