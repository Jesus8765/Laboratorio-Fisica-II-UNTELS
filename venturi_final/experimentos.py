"""Experimentacion numerica: escenarios, corridas sistematicas y base
de resultados del simulador Venturi.

Uso:  py -3.14 experimentos.py
Genera la carpeta resultados_s9 con los CSV de los escenarios E1 a E5, la base
factorial (1728 corridas), el mapa de estados (E6), el resumen y las figuras.
"""
import csv
import itertools
from pathlib import Path

import numpy as np

import physics as ph
from simulation import run_simulation

CARPETA = Path(__file__).resolve().parent / "resultados_s9"

# Caso patron en unidades de entrada de la interfaz (mm, L/s, kPa)
PATRON = {"D1": 50.0, "razon": 0.50, "Q": 2.0, "rho": 1000.0, "P1": 200.0}

# Niveles de la base factorial
NIVELES = {
    "D1": (30.0, 50.0, 75.0, 100.0),                 # mm
    "razon": (0.3, 0.4, 0.5, 0.6, 0.7, 0.8),         # D2 / D1
    "Q": (0.5, 1.0, 2.0, 3.0, 4.0, 5.0),             # L/s
    "rho": (700.0, 1000.0, 1300.0),                  # kg/m^3
    "P1": (100.0, 200.0, 300.0, 500.0),              # kPa
}

CAMPOS = ["D1_mm", "razon", "Q_Ls", "rho", "P1_kPa", "estado", "v1_m_s",
          "v2_m_s", "dP_Pa", "P2_Pa", "h_m", "Re", "margen_Pv_Pa",
          "Q_cav_Ls", "coef_dP", "error_dP_pct", "error_perfil_pct"]

ESCENARIOS = {
    "E1": ("Caudal Q", "Q 0.5 a 5 L/s (10 niveles) para 6 razones D2/D1"),
    "E2": ("Razon D2/D1", "D2/D1 0.30 a 0.80 (11 niveles) para Q = 1, 2 y 3 L/s"),
    "E3": ("Diametro D1", "D1 = 30, 40, 50, 60, 75 y 100 mm con D2/D1 = 0.5"),
    "E4": ("Densidad rho", "rho = 700 a 1300 kg/m3 (5 niveles)"),
    "E5": ("Presion P1", "P1 = 100 a 500 kPa (6 niveles), con y sin cavitacion"),
}


def corrida(d):
    """Ejecuta run_simulation con los datos en mm, L/s y kPa y arma la fila."""
    D1 = d["D1"] / 1000.0
    r = run_simulation({"D1": D1, "D2": d["razon"] * D1, "Q": d["Q"] / 1000.0,
                        "rho": d["rho"], "P1": d["P1"] * 1000.0})
    q = 0.5 * d["rho"] * r["v1"] ** 2
    return {
        "D1_mm": d["D1"], "razon": d["razon"], "Q_Ls": d["Q"],
        "rho": d["rho"], "P1_kPa": d["P1"], "estado": r["estado"],
        "v1_m_s": r["v1"], "v2_m_s": r["v2"], "dP_Pa": r["dP"],
        "P2_Pa": r["P2"], "h_m": r["h"], "Re": r["Re"],
        "margen_Pv_Pa": r["margen_Pv"], "Q_cav_Ls": r["Q_cav"] * 1000.0,
        "coef_dP": r["dP"] / q, "error_dP_pct": r["error_dP_pct"],
        "error_perfil_pct": r["error_max_perfil_pct"],
    }, r


def barrido(base, **variables):
    """Producto cartesiano de las variables indicadas sobre un caso base."""
    nombres = list(variables)
    filas = []
    for valores in itertools.product(*variables.values()):
        d = {**base, **dict(zip(nombres, valores))}
        filas.append(corrida(d)[0])
    return filas


def escenarios():
    """Devuelve {clave: filas} de los escenarios E1 a E5."""
    return {
        "E1": barrido(PATRON, razon=(0.3, 0.4, 0.5, 0.6, 0.7, 0.8),
                      Q=tuple(np.round(np.arange(0.5, 5.01, 0.5), 1))),
        "E2": barrido(PATRON, Q=(1.0, 2.0, 3.0),
                      razon=tuple(np.round(np.arange(0.30, 0.801, 0.05), 2))),
        "E3": barrido(PATRON, D1=(30.0, 40.0, 50.0, 60.0, 75.0, 100.0)),
        "E4": barrido(PATRON, rho=(700.0, 850.0, 1000.0, 1150.0, 1300.0)),
        # E5 usa un caso exigente (razon 0.3, Q 3 L/s) para que P1 importe
        "E5": barrido({**PATRON, "razon": 0.3, "Q": 3.0},
                      P1=(100.0, 150.0, 200.0, 300.0, 400.0, 500.0)),
    }


def base_factorial():
    """1728 corridas: todas las combinaciones de los niveles de NIVELES."""
    return barrido({}, **NIVELES)


def mapa_estados(P1_kPa, nQ=46, nR=51):
    """E6: estado del flujo en la malla (Q, D2/D1) para un P1 dado."""
    Qs = np.linspace(0.5, 5.0, nQ)
    Rs = np.linspace(0.30, 0.80, nR)
    codigo = np.zeros((nR, nQ), dtype=int)  # 0 ok, 1 cavitacion, 2 no valido
    P2 = np.zeros((nR, nQ))
    for i, razon in enumerate(Rs):
        for j, q in enumerate(Qs):
            fila, _ = corrida({**PATRON, "razon": razon, "Q": q,
                               "P1": P1_kPa})
            codigo[i, j] = {"ok": 0, "cavitacion": 1, "no_valido": 2}[
                fila["estado"]]
            P2[i, j] = fila["P2_Pa"]
    return Qs, Rs, codigo, P2


def guardar_csv(ruta, filas, campos=CAMPOS):
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)


def resumen(base, esc):
    """Cifras globales de la base factorial (para el articulo)."""
    n = len(base)
    estados = {k: sum(f["estado"] == k for f in base)
               for k in ("ok", "cavitacion", "no_valido")}
    col = lambda k: np.array([f[k] for f in base])
    coef = col("coef_dP")
    teorico = 1.0 / col("razon") ** 4 - 1.0
    return {
        "corridas": n,
        "estados": estados,
        "Re_min": col("Re").min(), "Re_max": col("Re").max(),
        "v2_max": col("v2_m_s").max(),
        "dP_min": col("dP_Pa").min(), "dP_max": col("dP_Pa").max(),
        "error_dP_max": col("error_dP_pct").max(),
        "error_dP_medio": col("error_dP_pct").mean(),
        "error_perfil_max": col("error_perfil_pct").max(),
        "colapso_dif_max": float(np.max(np.abs(coef - teorico) / teorico)),
        "corridas_escenarios": sum(len(v) for v in esc.values()),
    }


def main():
    CARPETA.mkdir(exist_ok=True)
    print("Experimentacion numerica")
    esc = escenarios()
    for clave, filas in esc.items():
        guardar_csv(CARPETA / f"escenario_{clave}.csv", filas)
        print(f"  {clave} {ESCENARIOS[clave][0]:14s} {len(filas):3d} corridas")
    base = base_factorial()
    guardar_csv(CARPETA / "base_factorial.csv", base)
    res = resumen(base, esc)
    print(f"  Base factorial: {res['corridas']} corridas -> {res['estados']}")
    print(f"  Error numerico maximo en dP: {res['error_dP_max']:.4f} %")
    print(f"  Re de {res['Re_min']:.0f} a {res['Re_max']:.0f}")
    for P1 in (100.0, 150.0, 200.0):
        Qs, Rs, cod, P2 = mapa_estados(P1)
        with open(CARPETA / f"mapa_estados_P1_{int(P1)}kPa.csv", "w",
                  newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["razon \\ Q (L/s)"] + [f"{q:.2f}" for q in Qs])
            for razon, fila in zip(Rs, cod):
                w.writerow([f"{razon:.2f}"] + list(fila))
    with open(CARPETA / "resumen.txt", "w", encoding="utf-8") as f:
        for k, v in res.items():
            f.write(f"{k}: {v}\n")
    try:
        import figuras_s9
        figuras_s9.generar(CARPETA)
        print("  Figuras guardadas en", CARPETA)
    except ImportError:
        print("  (figuras_s9.py no encontrado: se omiten las figuras)")
    print("Listo. Carpeta:", CARPETA)


if __name__ == "__main__":
    main()
