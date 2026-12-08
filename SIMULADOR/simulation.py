"""
simulation.py — Motor de simulación, validación, análisis y persistencia (CSV).
No contiene código de interfaz (ni print, ni gráficos).

Funciones principales
  validate_params(p)          valida entradas (tipo, dominio, finitud, material)
  run_simulation(p)           una corrida: σ, ε, ΔL, estado, energía, curva
  sweep(base, var, valores)   barrido automático de F, A o L
  compare_materials(F,A,L)    misma carga sobre varios materiales
  sensitivity(p)              coeficientes de sensibilidad normalizados
  convergence_toughness(mat)  error numérico de la integral vs. nº de puntos
  run_consistency_tests()     pruebas de consistencia física
  list_results()              archivos guardados en resultados/
"""
import os
import csv
import math
import logging
import numbers
from datetime import datetime
import numpy as np
from physics import (MATERIALS, get_material, stress, strain, elongation,
                     stiffness, safety_factor, stress_strain_curve,
                     strain_of_stress, sigma_of_strain, strain_energy_density,
                     resilience, toughness, trapezoid, fit_modulus,
                     yield_offset)

log = logging.getLogger("simulador")

RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "resultados")
REQUIRED = ("material", "F", "A", "L")

ELASTICO, PLASTICO, FALLA = "Elástico", "Plástico", "Falla"


def ensure_results_dir():
    """Crea la carpeta de resultados solo cuando hace falta."""
    os.makedirs(RESULTS_DIR, exist_ok=True)
    return RESULTS_DIR


def _stamp():
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]


# ───────────────────────── Validación ─────────────────────────
def validate_params(p):
    """Verifica tipos, dominios (finitos y > 0) y existencia del material."""
    if not isinstance(p, dict):
        raise ValueError("params debe ser dict")
    for k in REQUIRED:
        if k not in p:
            raise ValueError(f"Falta parámetro '{k}'")
    if not isinstance(p["material"], str) or p["material"] not in MATERIALS:
        raise ValueError(f"Material '{p['material']}' no válido. "
                         f"Use: {list(MATERIALS)}")
    for k in ("F", "A", "L"):
        v = p[k]
        if (isinstance(v, bool) or not isinstance(v, numbers.Real)
                or not math.isfinite(v) or v <= 0):
            raise ValueError(f"{k} debe ser numérico, finito y > 0 "
                             f"(recibido {v!r})")
    return True


# ───────────────────────── Corrida individual ─────────────────────────
def run_simulation(params, save_csv=True):
    """
    Ejecuta una simulación de tracción uniaxial bajo CONTROL DE CARGA.

    params = {"material": str, "F": float[N], "A": float[m²], "L": float[m],
              "overrides": {...}  (opcional: cambia E, sigma_y, n, ...)}

    Lógica de estado (σ = F/A):
      σ ≤ σy        → Elástico : ε = σ/E (Hooke), toda la deformación se recupera
      σy < σ < σuts → Plástico : ε sale de la rama de endurecimiento;
                                  queda una deformación permanente ε_p = ε - σ/E
      σ ≥ σuts      → Falla    : no existe equilibrio estático; se reporta el
                                  último estado estable (σuts, εu).
    """
    validate_params(params)
    m = get_material(params["material"], params.get("overrides"))
    F, A, L = float(params["F"]), float(params["A"]), float(params["L"])
    E, sy, su = m["E"], m["sigma_y"], m["sigma_uts"]

    sigma = stress(F, A)                                   # Pa
    falla = bool(sigma >= su)
    if falla:
        estado, eps = FALLA, m["eps_u"]                    # último estado estable
    elif sigma <= sy:
        estado, eps = ELASTICO, strain(sigma, E)           # Hooke
    else:
        estado = PLASTICO
        eps = float(strain_of_stress(m, sigma)[0])         # rama de endurecimiento
    dL = elongation(eps, L)                                # m
    sigma_op = min(sigma, su)                              # esfuerzo del punto operativo

    eps_rec = sigma_op / E                                 # parte recuperable
    eps_perm = max(eps - eps_rec, 0.0)                     # parte permanente
    eps_c, sig_c = stress_strain_curve(m)

    res = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "material": params["material"], "nombre": m["nombre"],
        "F": F, "A": A, "L": L,
        "E": E, "sigma_y": sy, "sigma_uts": su,
        "eps_y": m["eps_y"], "eps_u": m["eps_u"], "eps_f": m["eps_f"],
        "sigma": sigma, "sigma_op": sigma_op,
        "epsilon": eps, "delta_L": dL,
        "eps_perm": eps_perm, "delta_L_perm": eps_perm * L,
        "estado": estado, "falla": falla,
        "fluencia": bool(sigma >= sy),
        "FS": safety_factor(sy, sigma),
        "FS_ult": safety_factor(su, sigma),
        "k": stiffness(E, A, L),
        "U": strain_energy_density(m, eps),                # J/m³ hasta el punto
        "U_r": resilience(m), "U_T": toughness(m),
        "F_y": sy * A, "F_max": su * A,                    # cargas límite [N]
        "eps_curve": eps_c, "sig_curve": sig_c,
    }
    if save_csv:
        res["csv_path"] = _save_single(res)
    return res


def _save_single(r, filename=None):
    """Guarda cada corrida con marca de tiempo (nunca sobrescribe)."""
    if filename is None:
        filename = os.path.join(ensure_results_dir(),
                                f"corrida_{r['material']}_{_stamp()}.csv")
    rows = [
        ("Timestamp", "-", "-", r["timestamp"]),
        ("Material", "-", "-", r["material"]),
        ("Fuerza", "F", "N", r["F"]),
        ("Área", "A", "m^2", r["A"]),
        ("Longitud", "L", "m", r["L"]),
        ("Módulo Young", "E", "Pa", r["E"]),
        ("Esfuerzo fluencia", "σy", "Pa", r["sigma_y"]),
        ("Resistencia máxima", "σuts", "Pa", r["sigma_uts"]),
        ("Esfuerzo", "σ", "Pa", r["sigma"]),
        ("Deformación", "ε", "-", r["epsilon"]),
        ("Alargamiento", "ΔL", "m", r["delta_L"]),
        ("Deformación permanente", "εp", "-", r["eps_perm"]),
        ("Energía de deformación", "U", "J/m^3", r["U"]),
        ("Factor de seguridad", "FS", "-", r["FS"]),
        ("Rigidez axial", "k", "N/m", r["k"]),
        ("Estado", "-", "-", r["estado"]),
        ("¿Fluencia?", "-", "bool", r["fluencia"]),
    ]
    with open(filename, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Variable", "Símbolo", "Unidad", "Valor"])
        w.writerows(rows)
    return filename


# ───────────────────────── Barrido automático ─────────────────────────
SWEEP_FIELDS = ["material", "F", "A", "L", "sigma", "epsilon", "delta_L",
                "eps_perm", "U", "FS", "estado", "fluencia"]


def sweep(base_params, variable, values, save_csv=True):
    """Barrido automático sobre 'F', 'A' o 'L'. Devuelve lista de resultados.
    Los valores no válidos se omiten y se registran con logging."""
    if variable not in ("F", "A", "L"):
        raise ValueError("variable debe ser 'F', 'A' o 'L'")
    out = []
    for v in values:
        p = dict(base_params)
        p[variable] = float(v)
        try:
            out.append(run_simulation(p, save_csv=False))
        except ValueError as e:
            log.warning("barrido %s=%s omitido: %s", variable, v, e)
    if save_csv and out:
        path = os.path.join(
            ensure_results_dir(),
            f"barrido_{variable}_{base_params['material']}_{_stamp()}.csv")
        _write_dicts(path, out, SWEEP_FIELDS)
        for r in out:
            r["csv_path"] = path
    return out


def _write_dicts(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


# ───────────────────────── Comparación de materiales ─────────────────────────
def compare_materials(F, A, L, materials=None, save_csv=False):
    """Aplica la MISMA carga (F, A, L) a varios materiales."""
    names = list(materials) if materials else list(MATERIALS)
    out = []
    for name in names:
        try:
            out.append(run_simulation(
                {"material": name, "F": F, "A": A, "L": L}, save_csv=False))
        except ValueError as e:
            log.warning("material %s omitido: %s", name, e)
    if save_csv and out:
        path = os.path.join(ensure_results_dir(), f"comparacion_{_stamp()}.csv")
        _write_dicts(path, out, SWEEP_FIELDS)
        for r in out:
            r["csv_path"] = path
    return out


# ───────────────────────── Sensibilidad ─────────────────────────
GEOMETRIC = ("F", "A", "L")
MATERIAL_VARS = ("E", "sigma_y", "sigma_uts", "eps_u", "n")


def sensitivity(base_params, outputs=("sigma", "epsilon", "delta_L"),
                variables=GEOMETRIC + ("E", "sigma_y", "sigma_uts", "n"),
                rel=0.01):
    """Coeficientes de sensibilidad normalizados  S = (∂y/y)/(∂x/x),
    por diferencias centrales con ∂x/x = ±rel.  Devuelve {variable: {salida: S}}.
    Interpretación: S = -1 → si x sube 1 %, y baja 1 %."""
    validate_params(base_params)
    m0 = get_material(base_params["material"], base_params.get("overrides"))
    out = {}

    def run(var, factor):
        p = dict(base_params)
        if var in GEOMETRIC:
            p[var] = base_params[var] * factor
        else:
            ov = dict(base_params.get("overrides") or {})
            ov[var] = m0[var] * factor
            p["overrides"] = ov
        return run_simulation(p, save_csv=False)

    y0 = run("F", 1.0)
    for var in variables:
        if var in MATERIAL_VARS and not m0.get("ductil", True) \
                and var in ("eps_u", "n", "sigma_y"):
            continue
        hi, lo = run(var, 1 + rel), run(var, 1 - rel)
        out[var] = {}
        for k in outputs:
            base = y0[k]
            out[var][k] = ((hi[k] - lo[k]) / base) / (2 * rel) if base else float("nan")
    return out


# ───────────────────────── Convergencia numérica ─────────────────────────
def convergence_toughness(material, Ns=(60, 100, 200, 400, 800, 1600, 3200)):
    """Error relativo de la integral trapezoidal de la curva (tenacidad)
    frente a la solución cerrada. Devuelve lista de (N, error_relativo)."""
    ref = toughness(material)
    rows = []
    for N in Ns:
        e, s = stress_strain_curve(material, n=N)
        rows.append((len(e), abs(trapezoid(s, e) - ref) / ref))
    return rows


# ───────────────────────── Pruebas de consistencia física ─────────────────────────
def run_consistency_tests(materials=None):
    """Ejecuta pruebas de consistencia sobre cada material.
    Devuelve lista de dicts: {material, prueba, valor, tolerancia, ok}."""
    names = list(materials) if materials else list(MATERIALS)
    results = []

    def add(mat, prueba, valor, tol, ok=None):
        ok = (valor <= tol) if ok is None else ok
        results.append({"material": mat, "prueba": prueba,
                        "valor": float(valor), "tolerancia": tol,
                        "ok": bool(ok)})

    for name in names:
        m = get_material(name)
        E, sy, su = m["E"], m["sigma_y"], m["sigma_uts"]
        A, L = 1e-4, 1.0

        # 1) Definición σ·A = F
        F = 0.5 * sy * A
        add(name, "σ·A = F", abs(stress(F, A) * A - F) / F, 1e-12)

        # 2) Hooke y ΔL = F·L/(E·A) en régimen elástico (fórmula independiente)
        r = run_simulation({"material": name, "F": F, "A": A, "L": L}, False)
        add(name, "ΔL = FL/(EA) (elástico)",
            abs(r["delta_L"] - F * L / (E * A)) / r["delta_L"], 1e-12)
        add(name, "σ = E·ε (elástico)",
            abs(r["sigma"] - E * r["epsilon"]) / r["sigma"], 1e-12)

        # 3) Curva: forma y puntos notables
        e, s = stress_strain_curve(name)
        add(name, "σ(ε) no decrece hasta σuts",
            0.0, 0.0, ok=bool(np.all(np.diff(s[: np.argmax(s) + 1]) >= -1e-6)))
        add(name, "máx σ(ε) = σuts", abs(s.max() - su) / su, 1e-12)
        add(name, "pendiente inicial = E",
            abs(fit_modulus(e, s, 0.5 * sy) - E) / E, 1e-9)

        # 4) Inversa ε(σ) ∘ σ(ε) = identidad
        sg = np.linspace(0.05, 0.99, 25) * su
        back = sigma_of_strain(name, strain_of_stress(name, sg))
        add(name, "σ(ε(σ)) = σ", float(np.max(np.abs(back - sg) / sg)), 1e-9)

        # 5) Energía: numérica (trapecios) vs. forma cerrada
        add(name, "U_T numérico vs. cerrado",
            abs(trapezoid(s, e) - toughness(name)) / toughness(name), 1e-3)
        add(name, "U(εy) = σy²/2E",
            abs(strain_energy_density(name, m["eps_y"]) - resilience(name))
            / resilience(name), 1e-12)

        # 6) Descomposición elástica + permanente (solo dúctiles)
        if m["ductil"]:
            Fp = 0.5 * (sy + su) * A
            rp = run_simulation({"material": name, "F": Fp, "A": A, "L": L}, False)
            add(name, "ε = ε_elást + ε_perm",
                abs(rp["epsilon"] - rp["sigma"] / E - rp["eps_perm"]), 1e-12)
            add(name, "ε_perm > 0 tras fluir", 0.0, 0.0, ok=rp["eps_perm"] > 0)
            # 7) Fluencia 0,2 % coherente con σy (debe ser ≥ σy y ≤ 1,25 σy)
            y02 = yield_offset(e, s, E)
            add(name, "σ_y(0,2 %) ∈ [σy; 1,25σy]", 0.0, 0.0,
                ok=(y02 is not None and sy <= y02 <= 1.25 * sy))
        # 8) Falla si F supera la capacidad
        rf = run_simulation({"material": name, "F": 1.05 * su * A, "A": A, "L": L},
                            False)
        add(name, "σ > σuts ⇒ Falla", 0.0, 0.0, ok=rf["estado"] == FALLA)
    return results


# ───────────────────────── Archivos guardados ─────────────────────────
def list_results():
    """Lista (ordenada) de archivos en resultados/. [] si no existe."""
    if not os.path.isdir(RESULTS_DIR):
        return []
    return sorted(os.listdir(RESULTS_DIR))
