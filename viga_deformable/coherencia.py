"""
coherencia.py  -  Verificación de coherencia entre el documento y el código (semana 12).

Vuelve a calcular con el simulador las cifras clave que aparecen en el documento y las compara
con el valor impreso (con los decimales con que está impreso). Escribe coherencia_resultados.csv.

Ejecutar:  python coherencia.py
"""
import csv
import os

import numpy as np

import analisis as an
import experimentos as ex
import physics as ph
import validacion as va
from simulation import run_simulation

FILAS = []   # (capítulo/tabla, descripción, valor impreso, valor recalculado, decimales, coincide)


def comprobar(donde, descripcion, impreso, recalculado, dec):
    ok = round(float(recalculado), dec) == round(float(impreso), dec)
    FILAS.append((donde, descripcion, impreso, round(float(recalculado), max(dec, 0) + 2), dec, "sí" if ok else "NO"))


def main(ruta_csv="coherencia_resultados.csv"):
    B = ex.BASE
    ex._registro.clear()
    # Caso base (cap. VII, Tabla 28)
    c = run_simulation({**B, "support": "cantilever", "a": B["L"]})
    s = run_simulation({**B, "support": "simply_supported", "a": B["L"] / 2})
    comprobar("Tabla 28", "δmax voladizo, caso base (mm)", 3.2, c["delta_max"] * 1e3, 1)
    comprobar("Tabla 28", "δmax viga apoyada, caso base (mm)", 0.2, s["delta_max"] * 1e3, 1)
    # Exponentes (Tabla 28 / cap. VIII)
    sens = ex.sensibilidad("cantilever")
    for v, e in ex.TEORICO.items():
        comprobar("Tabla 28", f"exponente de {v}", e, sens[v]["exponente"], 3)
    # Efecto de ±20 % (Tabla 38)
    ef = an.efecto_cambio("cantilever")
    comprobar("Tabla 38", "h −20 % (+%)", 95.3, ef["h"][1], 1)
    comprobar("Tabla 38", "L +20 % (+%)", 72.8, ef["L"][0], 1)
    # Superficie E2 (Tabla 29)
    b_v = np.linspace(0.02, 0.20, 19); h_v = np.linspace(0.02, 0.30, 19)
    Zc = ex.superficie_bh("cantilever", 1.0, B, b_v, h_v); Zs = ex.superficie_bh("simply_supported", 0.5, B, b_v, h_v)
    comprobar("Tabla 29", "δmax mínima voladizo (mm)", 0.0296, Zc.min() * 1e3, 4)
    comprobar("Tabla 29", "δmax máxima voladizo (mm)", 1000.0, Zc.max() * 1e3, 1)
    comprobar("Tabla 29", "δmax mínima apoyada (mm)", 0.00185, Zs.min() * 1e3, 5)
    comprobar("Tabla 29", "δmax máxima apoyada (mm)", 62.5, Zs.max() * 1e3, 1)
    comprobar("Tabla 29", "razón máxima/mínima", 33750, Zc.max() / Zc.min(), 0)
    # E3 (Tabla 30)
    A0 = B["b"] * B["h"]
    for rm, h_, d_ in ((1, 70.71, 6.4), (2, 100.0, 3.2), (3, 122.47, 2.1333), (4, 141.42, 1.6), (6, 173.21, 1.0667)):
        o = ex.optimo_area_constante("cantilever", 1.0, B, A0, rm)
        comprobar("Tabla 30", f"h* con h/b ≤ {rm} (mm)", h_, o["h"] * 1e3, 2)
        comprobar("Tabla 30", f"δ voladizo con h/b ≤ {rm} (mm)", d_, o["delta"] * 1e3, 4)
    # E4 (Tabla 31)
    fr = [0.1, 0.3, 0.5, 0.7, 0.9, 1.0]
    d4 = ex.efecto_posicion("cantilever", fr)
    for f_, v_ in zip(fr, (0.0145, 0.1215, 0.3125, 0.5635, 0.8505, 1.0)):
        comprobar("Tabla 31", f"δ(a)/δ(L), a/L = {f_}", v_, d4[fr.index(f_)] / d4[-1], 4)
    # E5 (Tabla 32)
    m = ex.efecto_material("cantilever")
    comprobar("Tabla 32", "aluminio, voladizo (mm)", 9.143, m["Aluminio"] * 1e3, 3)
    comprobar("Tabla 32", "madera, voladizo (mm)", 64.0, m["Madera (referencial)"] * 1e3, 3)
    # E6 (Tabla 33)
    e6c = dict(ex.cortante_esbeltez("cantilever", (2, 10, 15)))
    e6s = dict(ex.cortante_esbeltez("simply_supported", (2, 10, 15)))
    comprobar("Tabla 33", "voladizo L/h = 2 (%)", 19.5, e6c[2], 1)
    comprobar("Tabla 33", "voladizo L/h = 15 (%)", 0.35, e6c[15], 2)
    comprobar("Tabla 33", "apoyada L/h = 2 (%)", 78.0, e6s[2], 1)
    comprobar("Tabla 33", "apoyada L/h = 15 (%)", 1.39, e6s[15], 2)
    # Validación (cap. VI)
    filas, _ = va.caso_lazarevic()
    for (nombre, sim, ref, dif), imp in zip(filas, (1.9608, 2.5325, 2.6755)):
        comprobar("Tabla 22", f"{nombre} (mm)", imp, sim * 1e3, 4)
    for lh, aumento, ref in va.tabla_cortante():
        comprobar("Tabla 23", f"aumento por cortante, L/h = {lh} (%)", {1: 101.2, 2: 25.3, 3: 11.3, 4: 6.3, 5: 4.0}[lh], aumento, 1)
    emax, _ = va.comparar_mef()
    comprobar("Tabla 21", "MEF: diferencia máxima < 1e-4 % (1 = cumple)", 1, 1 if emax < 1e-4 else 0, 0)
    # Análisis (cap. VIII)
    _, _, orden = an.convergencia()
    comprobar("Sección 2.2 cap. VIII", "orden de convergencia", 2.00, orden, 2)
    comprobar("Tabla 41", "incertidumbre combinada de δmax (%)", 5.68, an.incertidumbre("cantilever", n_mc=10)["u_formula"] * 100, 2)
    sc, dsc, pe = an.escala_conjunta("cantilever")
    comprobar("Tabla 39", "s = 2: δ voladizo (mm)", 0.2, dsc[-1] * 1e3, 3)
    comprobar("Tabla 39", "exponente de escala", -4.0, pe, 3)
    # v3 (cap. IX)
    for ap, imp in (("cantilever", 1.2), ("simply_supported", 0.125)):
        u = run_simulation({**B, "support": ap, "load": "uniform", "w": B["F"] / B["L"]})
        comprobar("Tabla 50", f"δ con carga uniforme, {ap} (mm)", imp, u["delta_max"] * 1e3, 3)
    comprobar("Sección 3.3 cap. IX", "λ lateral del voladizo base", 215, c["factor_lateral"], 0)
    for ap, lh, imp in (("cantilever", 10, 1.04), ("simply_supported", 10, 2.50)):
        r = run_simulation(dict(support=ap, load="uniform", w=500.0, L=lh * 0.1, b=0.05, h=0.1, E=200e9, shear=True, nu=0.3, kappa=5 / 6))
        comprobar("Tabla 47", f"cortante con carga uniforme, {ap}, L/h = 10 (%)", imp, r["aumento_cortante_pct"], 2)
    r_lim = ex.r_limite_lateral("cantilever", A0, 6.0)
    comprobar("Tabla 49", "h/b límite del voladizo de 6 m", 18.9, r_lim, 1)
    # Base de resultados
    if os.path.exists("resultados/base_resultados.csv"):
        filas_b = list(csv.DictReader(open("resultados/base_resultados.csv", encoding="utf-8")))
        e16 = [f for f in filas_b if f["escenario"][:2] in ("E1", "E2", "E3", "E4", "E5", "E6")]
        comprobar("Cap. VII/IX", "corridas E1–E6", 3873, len(e16), 0)
        comprobar("Cap. VII/IX", "corridas con advertencia en E1–E6", 613, sum(1 for f in e16 if f["advertencias"]), 0)
        comprobar("Cap. IX", "corridas en la base completa", 3925, len(filas_b), 0)

    with open(ruta_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["donde", "descripcion", "valor_impreso", "valor_recalculado", "decimales", "coincide"])
        w.writerows(FILAS)
    n_ok = sum(1 for x in FILAS if x[-1] == "sí")
    for x in FILAS:
        if x[-1] != "sí":
            print("NO COINCIDE:", x)
    print(f"Coherencia: {n_ok} de {len(FILAS)} cifras clave coinciden con el documento.")
    return FILAS


if __name__ == "__main__":
    main()
