"""
validacion.py  -  Validación preliminar del simulador (semana 8, simulador v2).

Tres contrastes independientes:
  1) Método de los elementos finitos (MEF) con elementos de viga de Hermite,
     programado aquí con matrices de rigidez (método distinto a la integración
     numérica del simulador).
  2) Caso numérico de la literatura: voladizo corto de Lazarević et al. (2024).
  3) Aumento de la flecha por cortante en función de L/h (Tabla 1 del mismo artículo).

Ejecutar:  python validacion.py      (genera validacion_resultados.csv)
"""
import csv

import numpy as np

import physics as ph
from simulation import run_simulation

# ----------------------------------------------------------------------------
# 1) Elementos finitos de viga (Euler-Bernoulli, 2 GDL por nodo: w y giro)
# ----------------------------------------------------------------------------
def mef_viga(apoyo, F, a, L, EI, n_elem=100):
    """Deflexión w(x) en los nodos [m], positiva hacia abajo. La carga cae en un nodo."""
    x = np.linspace(0.0, L, n_elem + 1)
    j = int(np.argmin(np.abs(x - a)))
    if abs(x[j] - a) < 0.25 * (L / n_elem) and 0 < j < n_elem:
        x[j] = a                                   # se mueve el nodo más cercano para evitar elementos diminutos
    elif abs(x[j] - a) > 1e-12 * L:
        x = np.sort(np.append(x, a))               # o se inserta un nodo en x = a
    n = len(x)
    K = np.zeros((2 * n, 2 * n))
    for e in range(n - 1):
        l = x[e + 1] - x[e]
        ke = EI / l**3 * np.array([[12, 6 * l, -12, 6 * l],
                                   [6 * l, 4 * l**2, -6 * l, 2 * l**2],
                                   [-12, -6 * l, 12, -6 * l],
                                   [6 * l, 2 * l**2, -6 * l, 4 * l**2]])
        idx = [2 * e, 2 * e + 1, 2 * e + 2, 2 * e + 3]
        K[np.ix_(idx, idx)] += ke
    f = np.zeros(2 * n)
    f[2 * int(np.argmin(np.abs(x - a)))] = F                     # carga puntual en el nodo x = a
    fijos = [0, 1] if apoyo == "cantilever" else [0, 2 * (n - 1)]  # empotrado / apoyos simples
    libres = [i for i in range(2 * n) if i not in fijos]
    u = np.zeros(2 * n)
    u[libres] = np.linalg.solve(K[np.ix_(libres, libres)], f[libres])
    return x, u[0::2]


def mef_viga_uniforme(apoyo, w, L, EI, n_elem=100):
    """MEF con carga uniforme w [N/m] (vector de cargas consistente: w*l/2 y w*l^2/12 por elemento)."""
    x = np.linspace(0.0, L, n_elem + 1)
    n = len(x)
    K = np.zeros((2 * n, 2 * n)); f = np.zeros(2 * n)
    for e in range(n - 1):
        l = x[e + 1] - x[e]
        ke = EI / l**3 * np.array([[12, 6 * l, -12, 6 * l], [6 * l, 4 * l**2, -6 * l, 2 * l**2],
                                   [-12, -6 * l, 12, -6 * l], [6 * l, 2 * l**2, -6 * l, 4 * l**2]])
        idx = [2 * e, 2 * e + 1, 2 * e + 2, 2 * e + 3]
        K[np.ix_(idx, idx)] += ke
        f[idx] += w * l / 2 * np.array([1, l / 6, 1, -l / 6])
    fijos = [0, 1] if apoyo == "cantilever" else [0, 2 * (n - 1)]
    libres = [i for i in range(2 * n) if i not in fijos]
    u = np.zeros(2 * n)
    u[libres] = np.linalg.solve(K[np.ix_(libres, libres)], f[libres])
    return x, u[0::2]


def comparar_mef_uniforme(n_casos=100, semilla=2026):
    """Simulador con carga uniforme frente al MEF; devuelve (error máx. %, error medio %)."""
    rng = np.random.default_rng(semilla)
    errs = []
    for _ in range(n_casos):
        apoyo = ("cantilever", "simply_supported")[rng.integers(2)]
        p = dict(support=apoyo, load="uniform", w=rng.uniform(100, 5000), L=rng.uniform(0.5, 5.0),
                 b=rng.uniform(0.01, 0.30), h=rng.uniform(0.05, 0.50), E=float(rng.choice([10e9, 70e9, 200e9])),
                 n_points=1001)
        r = run_simulation(p)
        xm, wm = mef_viga_uniforme(apoyo, p["w"], p["L"], p["E"] * r["I"])
        ref = np.interp(xm, r["x"], r["delta_analitica"])
        errs.append(np.max(np.abs(wm - ref)) / r["delta_max"] * 100.0)
    return max(errs), float(np.mean(errs))


def comparar_mef(n_casos=100, semilla=2026):
    """Compara el simulador con el MEF en casos aleatorios. Devuelve el error máximo (%)."""
    rng = np.random.default_rng(semilla)
    errores = []
    for _ in range(n_casos):
        apoyo = ("cantilever", "simply_supported")[rng.integers(2)]
        L = rng.uniform(0.5, 5.0)
        p = dict(support=apoyo, F=rng.uniform(10, 5000), L=L, a=rng.uniform(0.05, 0.95) * L,
                 b=rng.uniform(0.01, 0.30), h=rng.uniform(0.05, 0.50), E=float(rng.choice([10e9, 70e9, 200e9])))
        r = run_simulation(p)
        xm, wm = mef_viga(apoyo, p["F"], p["a"], p["L"], p["E"] * r["I"])
        # Se evalúa la solución analítica del simulador en los mismos nodos del MEF
        d_sim = ph.deflexion_analitica(xm, apoyo, p["F"], p["a"], p["L"], p["E"], r["I"])
        errores.append(np.max(np.abs(wm - d_sim)) / np.max(np.abs(wm)) * 100.0)
    return max(errores), float(np.mean(errores))


# ----------------------------------------------------------------------------
# 2) Caso de la literatura: Lazarević, Mališ, Šamec y Jerečić (2024)
#    Voladizo de sección rectangular con carga en el extremo libre.
# ----------------------------------------------------------------------------
LAZAREVIC = dict(b=1.0, h=1.8, L=3.0, F=9.0e5, E=8.5e9, nu=0.35)
# Valores reportados en el artículo para el extremo libre [m]
LAZAREVIC_REPORTADO = dict(M1_EB_SAP2000=1.961e-3, M2_Timoshenko_SAP2000=2.533e-3,
                           A2_analitica_plana=2.676e-3)
# Aumento de la flecha por cortante según la Tabla 1 del artículo (nu = 0,35) [%]
LAZAREVIC_TABLA1 = {1: 101, 2: 25, 3: 11, 4: 6, 5: 4}


def caso_lazarevic():
    """Reproduce el ejemplo con el simulador y devuelve las filas de comparación."""
    c = LAZAREVIC
    base = dict(support="cantilever", F=c["F"], a=c["L"], L=c["L"], b=c["b"], h=c["h"], E=c["E"], nu=c["nu"])
    r_eb = run_simulation({**base, "shear": False})
    r_5_6 = run_simulation({**base, "shear": True, "kappa": 5.0 / 6.0})
    r_2_3 = run_simulation({**base, "shear": True, "kappa": 2.0 / 3.0})
    rep = LAZAREVIC_REPORTADO
    filas = [
        ("Euler-Bernoulli (M1)", r_eb["delta_max"], rep["M1_EB_SAP2000"]),
        ("Timoshenko, κ = 5/6 (M2)", r_5_6["delta_max"], rep["M2_Timoshenko_SAP2000"]),
        ("Solución analítica plana, κ = 2/3 (A2)", r_2_3["delta_max"], rep["A2_analitica_plana"]),
    ]
    return [(n, sim, ref, abs(sim - ref) / ref * 100.0) for n, sim, ref in filas], r_eb


def tabla_cortante(nu=0.35, kappa=2.0 / 3.0):
    """Aumento de la flecha por cortante (%) con el simulador para L/h = 1...5."""
    salida = []
    for lh, ref in LAZAREVIC_TABLA1.items():
        h = 1.0
        r = run_simulation(dict(support="cantilever", F=1.0e5, a=lh * h, L=lh * h, b=1.0, h=h,
                                E=8.5e9, nu=nu, shear=True, kappa=kappa))
        salida.append((lh, r["aumento_cortante_pct"], ref))
    return salida


def main():
    print("=== 1) Simulador frente a MEF (100 casos aleatorios) ===")
    emax, emedio = comparar_mef()
    print(f"error máximo = {emax:.2e} %   error medio = {emedio:.2e} %")
    assert emax < 1e-4, "El simulador no coincide con el MEF"

    print("\n=== 2) Caso de la literatura (Lazarević et al., 2024) ===")
    filas, r_eb = caso_lazarevic()
    for nombre, sim, ref, dif in filas:
        print(f"{nombre:42s} simulador = {sim*1e3:.4f} mm   artículo = {ref*1e3:.3f} mm   dif. = {dif:.3f} %")
        assert dif < 0.5, nombre
    print("advertencias del caso:", r_eb["warnings"])

    print("\n=== 3) Aumento de la flecha por cortante vs. L/h (nu = 0,35) ===")
    filas3 = tabla_cortante()
    for lh, sim, ref in filas3:
        print(f"L/h = {lh}: simulador = {sim:.1f} %   Tabla 1 del artículo = {ref} %")
        assert abs(sim - ref) < 1.0, f"L/h = {lh}"

    with open("validacion_resultados.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["contraste", "caso", "simulador", "referencia", "diferencia_pct"])
        w.writerow(["MEF", "100 casos aleatorios (error máx.)", "", "", f"{emax:.3e}"])
        for nombre, sim, ref, dif in filas:
            w.writerow(["literatura", nombre, f"{sim:.6e}", f"{ref:.6e}", f"{dif:.4f}"])
        for lh, sim, ref in filas3:
            w.writerow(["cortante_vs_esbeltez", f"L/h = {lh}", f"{sim:.2f}", ref, f"{abs(sim-ref):.2f}"])
    print("\nResultados guardados en validacion_resultados.csv")


if __name__ == "__main__":
    main()
