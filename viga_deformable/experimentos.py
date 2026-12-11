"""
experimentos.py  -  Experimentación numérica (semana 9).

Define los escenarios, los ejecuta de forma sistemática con run_simulation() y
guarda la base de resultados (CSV) y las figuras.

  E1  Sensibilidad: una variable a la vez (L, b, h, E, F)
  E2  Superficie de respuesta delta_max(b, h)
  E3  Área de sección constante: configuración de menor deformación con restricciones
  E4  Influencia de la posición de la carga
  E5  Influencia del material
  E6  Efecto del cortante según la esbeltez
  E7  Estabilidad lateral a área constante (semana 11, simulador v3)
  E8  Carga uniforme frente a carga puntual con la misma resultante (semana 11)

Ejecutar:  python experimentos.py      (crea la carpeta resultados/)
"""
import csv
import os

import numpy as np

import physics as ph
from simulation import CAMPOS_CSV, fila_resultado, run_simulation

# Caso base (acero, F = 1 kN, L = 2 m, sección 50 x 100 mm)
BASE = dict(F=1000.0, L=2.0, b=0.05, h=0.10, E=ph.MATERIALES["Acero estructural"])
A_FRAC = {"cantilever": 1.0, "simply_supported": 0.5}      # posición relativa de la carga en el caso base
FACTORES = (0.5, 0.6, 0.75, 0.9, 1.0, 1.1, 1.25, 1.5, 2.0)
NOMBRES = {"F": "Fuerza F", "L": "Longitud L", "b": "Ancho b", "h": "Altura h", "E": "Módulo E"}
TEORICO = {"F": 1, "L": 3, "b": -1, "h": -3, "E": -1}      # exponentes de la teoría: delta ~ F^1 L^3 b^-1 h^-3 E^-1

_registro = []     # filas de la base de resultados


def correr(escenario, apoyo, a_frac, base, **cambios):
    """Ejecuta una simulación, la registra en la base de resultados y devuelve el resultado."""
    p = {**base, **cambios}
    p["support"] = apoyo
    p["a"] = a_frac * p["L"]
    r = run_simulation(p)
    fila = fila_resultado(r, len(_registro) + 1)
    fila["escenario"] = escenario
    _registro.append(fila)
    return r


# ----------------------------------------------------------------------------
# E1  Sensibilidad (una variable a la vez)
# ----------------------------------------------------------------------------
def sensibilidad(apoyo, a_frac=None, base=BASE, factores=FACTORES, escenario="E1"):
    a_frac = A_FRAC[apoyo] if a_frac is None else a_frac
    out = {}
    for var in NOMBRES:
        d = [correr(f"{escenario}_{apoyo}_{var}", apoyo, a_frac, base, **{var: base[var] * f})["delta_max"]
             for f in factores]
        pendiente = np.polyfit(np.log(factores), np.log(d), 1)[0]      # exponente de sensibilidad
        out[var] = dict(factores=np.array(factores), delta=np.array(d), exponente=float(pendiente))
    return out


# ----------------------------------------------------------------------------
# E2  Superficie de respuesta delta_max(b, h)
# ----------------------------------------------------------------------------
def superficie_bh(apoyo, a_frac, base, b_vals, h_vals, escenario=None, **extra):
    Z = np.zeros((len(h_vals), len(b_vals)))
    for i, h in enumerate(h_vals):
        for j, b in enumerate(b_vals):
            if escenario:
                Z[i, j] = correr(escenario, apoyo, a_frac, base, b=b, h=h, **extra)["delta_max"]
            else:
                p = {**base, "b": b, "h": h, "support": apoyo, "a": a_frac * base["L"], **extra}
                Z[i, j] = run_simulation(p)["delta_max"]
    return Z


# ----------------------------------------------------------------------------
# E3  Área de sección constante con restricciones
# ----------------------------------------------------------------------------
def optimo_area_constante(apoyo, a_frac, base, A0, r_max, lh_min=None, h_max=None, n=300, escenario=None, **extra):
    """
    Minimiza delta_max(b, h) con b*h = A0 sujeto a h/b <= r_max, L/h >= lh_min y h <= h_max.
    Devuelve un diccionario con la mejor configuración y la restricción activa.
    """
    L = base["L"]
    h_lo = np.sqrt(A0 / 4.0)                       # relación h/b mínima explorada: 0,25
    topes = {"h/b": np.sqrt(r_max * A0)}
    if lh_min:
        topes["L/h"] = L / lh_min
    if h_max:
        topes["h_max"] = h_max
    activa = min(topes, key=topes.get)
    h_hi = topes[activa]
    if h_hi <= h_lo:
        return None
    hs = np.linspace(h_lo, h_hi, n)
    d = []
    for h in hs:
        if escenario:
            d.append(correr(escenario, apoyo, a_frac, base, b=A0 / h, h=h, **extra)["delta_max"])
        else:
            p = {**base, "b": A0 / h, "h": h, "support": apoyo, "a": a_frac * L, **extra}
            d.append(run_simulation(p)["delta_max"])
    d = np.array(d)
    k = int(np.argmin(d))
    return dict(h=float(hs[k]), b=float(A0 / hs[k]), delta=float(d[k]), r=float(hs[k] ** 2 / A0),
                activa=activa, hs=hs, deltas=d)


def delta_cerrado_area_cte(apoyo, base, A0, r):
    """Fórmula cerrada de delta_max a área constante y relación h/b = r (h^2 = r*A0)."""
    F, L, E = base["F"], base["L"], base["E"]
    c = 4.0 if apoyo == "cantilever" else 0.25      # voladizo (carga en el extremo) / apoyada (carga central)
    return c * F * L**3 / (E * A0**2 * r)


# ----------------------------------------------------------------------------
# E4  Posición de la carga
# ----------------------------------------------------------------------------
def efecto_posicion(apoyo, fracs, base=BASE, escenario="E4"):
    return np.array([correr(f"{escenario}_{apoyo}", apoyo, f, base)["delta_max"] for f in fracs])


# ----------------------------------------------------------------------------
# E5  Material y E6  Cortante
# ----------------------------------------------------------------------------
def efecto_material(apoyo, base=BASE, escenario="E5"):
    return {m: correr(f"{escenario}_{apoyo}", apoyo, A_FRAC[apoyo], base, E=E)["delta_max"]
            for m, E in ph.MATERIALES.items()}


def cortante_esbeltez(apoyo, lhs, nu=0.30, kappa=5 / 6, base=BASE, escenario="E6"):
    filas = []
    for lh in lhs:
        r = correr(f"{escenario}_{apoyo}", apoyo, A_FRAC[apoyo], base, L=lh * base["h"],
                   shear=True, nu=nu, kappa=kappa)
        filas.append((lh, r["aumento_cortante_pct"]))
    return filas


# ----------------------------------------------------------------------------
# E7  Estabilidad lateral a área constante (v3)  y  E8  Carga uniforme frente a puntual (v3)
# ----------------------------------------------------------------------------
R_LATERAL = (2, 3, 4, 6, 8, 10, 15, 20)       # h/b ensayados (r = 1 es cuadrada: no aplica)
L_LATERAL = (2.0, 4.0, 6.0)                   # luces ensayadas [m]


def estabilidad_area_constante(apoyo, A0, rs=R_LATERAL, Ls=L_LATERAL, base=BASE, escenario="E7"):
    """Factor lateral lambda = carga crítica / carga aplicada para secciones de área A0 y h/b = r."""
    out = {}
    for L in Ls:
        lam = []
        for r in rs:
            h = float(np.sqrt(r * A0)); b = h / r
            res = correr(f"{escenario}_{apoyo}_L{L:g}", apoyo, A_FRAC[apoyo], base, L=L, b=b, h=h)
            lam.append(res["factor_lateral"])
        out[L] = np.array(lam, dtype=float)
    return out


def r_limite_lateral(apoyo, A0, L, lam_min=3.0, base=BASE, r_max=60.0):
    """Mayor h/b (a área constante) con lambda >= lam_min; None si ni h/b = 1,05 lo cumple."""
    from simulation import run_simulation
    mejor = None
    for r in np.arange(1.05, r_max, 0.05):
        h = float(np.sqrt(r * A0)); b = h / r
        lam = run_simulation({**base, "support": apoyo, "a": A_FRAC[apoyo] * L, "L": L, "b": b, "h": h})["factor_lateral"]
        if lam is not None and lam >= lam_min:
            mejor = float(r)
    return mejor


def carga_uniforme_vs_puntual(base=BASE, escenario="E8"):
    """Misma resultante W = F: carga puntual (extremo / centro) frente a carga uniforme w = W/L."""
    out = {}
    for ap in A_FRAC:
        p = correr(f"{escenario}_{ap}_puntual", ap, A_FRAC[ap], base)
        u = correr(f"{escenario}_{ap}_uniforme", ap, A_FRAC[ap], base, load="uniform", w=base["F"] / base["L"])
        out[ap] = dict(delta_p=p["delta_max"], delta_u=u["delta_max"], sigma_p=p["sigma_max"], sigma_u=u["sigma_max"])
    return out


# ----------------------------------------------------------------------------
# Ejecución completa
# ----------------------------------------------------------------------------
def guardar_base(ruta):
    campos = ["escenario"] + CAMPOS_CSV
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(_registro)


def ejecutar_todo(carpeta="resultados"):
    import graficos as gr        # importación tardía: las figuras solo se generan al ejecutar todo
    os.makedirs(carpeta, exist_ok=True)
    _registro.clear()
    R = {}

    # E1
    R["E1"] = {ap: sensibilidad(ap) for ap in A_FRAC}
    gr.fig_sensibilidad(R["E1"]["cantilever"]).savefig(f"{carpeta}/E1_sensibilidad.png", dpi=200)

    # E2: b de 20 a 200 mm y h de 20 a 300 mm (19 x 19 puntos)
    b_vals = np.linspace(0.02, 0.20, 19)
    h_vals = np.linspace(0.02, 0.30, 19)
    R["E2_ejes"] = (b_vals, h_vals)
    R["E2"] = {ap: superficie_bh(ap, A_FRAC[ap], BASE, b_vals, h_vals, escenario=f"E2_{ap}") for ap in A_FRAC}
    A0 = BASE["b"] * BASE["h"]
    gr.fig_superficie(b_vals, h_vals, R["E2"]["cantilever"], A0=A0, punto=(BASE["b"], BASE["h"])
                      ).savefig(f"{carpeta}/E2_superficie_voladizo.png", dpi=200)
    gr.fig_superficie(b_vals, h_vals, R["E2"]["simply_supported"], A0=A0, punto=(BASE["b"], BASE["h"]),
                      titulo="Viga simplemente apoyada (carga central)"
                      ).savefig(f"{carpeta}/E2_superficie_apoyada.png", dpi=200)

    # E3: área constante A0 = 5000 mm2; se prueban varios valores de r_max
    R["E3"] = {}
    for ap in A_FRAC:
        R["E3"][ap] = {rm: optimo_area_constante(ap, A_FRAC[ap], BASE, A0, rm, escenario=f"E3_{ap}_r{rm:g}")
                       for rm in (1, 2, 3, 4, 6)}
    gr.fig_area_constante(R["E3"]["cantilever"], BASE, A0, "cantilever").savefig(f"{carpeta}/E3_area_constante.png", dpi=200)

    # E4
    fracs = np.linspace(0.05, 0.95, 19)
    R["E4_fracs"] = fracs
    R["E4"] = {ap: efecto_posicion(ap, np.append(fracs, 1.0) if ap == "cantilever" else fracs) for ap in A_FRAC}
    gr.fig_posicion(fracs, R["E4"]).savefig(f"{carpeta}/E4_posicion.png", dpi=200)

    # E5, E6
    R["E5"] = {ap: efecto_material(ap) for ap in A_FRAC}
    lhs = (2, 3, 5, 8, 10, 15, 20, 30)
    R["E6"] = {ap: cortante_esbeltez(ap, lhs) for ap in A_FRAC}

    # E7 y E8 (simulador v3)
    R["E7"] = {ap: estabilidad_area_constante(ap, A0) for ap in A_FRAC}
    R["E7_rlim"] = {ap: {L: r_limite_lateral(ap, A0, L) for L in L_LATERAL} for ap in A_FRAC}
    gr.fig_estabilidad(R["E7"]["cantilever"]).savefig(f"{carpeta}/E7_estabilidad.png", dpi=200)
    R["E8"] = carga_uniforme_vs_puntual()

    guardar_base(f"{carpeta}/base_resultados.csv")
    return R


if __name__ == "__main__":
    R = ejecutar_todo()
    print(f"Corridas registradas: {len(_registro)}  ->  resultados/base_resultados.csv")
