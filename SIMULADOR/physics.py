"""
physics.py — Núcleo matemático-físico del simulador.

Unidades SI en todo el módulo. Variables y parámetros:
  F      : Fuerza axial de tracción          [N]
  A      : Área transversal inicial (A0)     [m²]
  L      : Longitud inicial (L0)             [m]
  E      : Módulo de Young                   [Pa]
  σy     : Esfuerzo de fluencia              [Pa]
  σuts   : Resistencia máxima a la tracción  [Pa]
  εu     : Deformación al esfuerzo máximo    [-]
  εf     : Deformación a la fractura         [-]
  n      : Exponente de endurecimiento       [-]
  K      : Coeficiente de endurecimiento     [Pa]  (se calcula, no se ingresa)
  σ      : Esfuerzo normal de ingeniería     [Pa]  σ  = F / A
  ε      : Deformación unitaria              [-]   ε  = ΔL / L
  ΔL     : Alargamiento                      [m]   ΔL = ε · L

Modelo constitutivo (curva de INGENIERÍA, tracción uniaxial, T ambiente,
carga cuasi-estática):

  Material dúctil                                       Material frágil
  ───────────────                                       ───────────────
  1) Elástico    0 ≤ ε ≤ εy :  σ = E·ε                  σ = E·ε  hasta εf
  2) Endurecim.  εy < ε ≤ εu :  σ = σy + K·(ε-εy)^n     (rompe en σuts, sin
                                (Ludwik-Hollomon)        región plástica)
  3) Estricción  εu < ε ≤ εf :  σ = σuts - (σuts-σf)·t²,
                                t = (ε-εu)/(εf-εu)

  con  εy = σy/E,   K = (σuts - σy)/(εu - εy)^n,   σf = r_f · σuts.
"""
import math
import numpy as np

# ─── Base de materiales (SI) ────────────────────────────────────────────────
# Valores representativos de la literatura (Callister; Hibbeler; ASM/MatWeb),
# redondeados con fines didácticos. Los parámetros n y r_f son de MODELADO
# (ajuste de forma), no propiedades tabuladas.
MATERIALS = {
    "Acero": {
        "nombre": "Acero estructural A36", "ductil": True,
        "E": 200e9, "sigma_y": 250e6, "sigma_uts": 400e6,
        "eps_u": 0.16, "eps_f": 0.23, "n": 0.5, "r_f": 0.80},
    "Aluminio": {
        "nombre": "Aluminio 6061-T6", "ductil": True,
        "E": 69e9, "sigma_y": 275e6, "sigma_uts": 310e6,
        "eps_u": 0.08, "eps_f": 0.12, "n": 0.5, "r_f": 0.85},
    "Cobre": {
        "nombre": "Cobre recocido", "ductil": True,
        "E": 117e9, "sigma_y": 70e6, "sigma_uts": 220e6,
        "eps_u": 0.35, "eps_f": 0.45, "n": 0.5, "r_f": 0.70},
    "Titanio": {
        "nombre": "Titanio Ti-6Al-4V", "ductil": True,
        "E": 114e9, "sigma_y": 830e6, "sigma_uts": 900e6,
        "eps_u": 0.08, "eps_f": 0.14, "n": 0.5, "r_f": 0.85},
    "Madera": {
        "nombre": "Madera (tracción ∥ fibra)", "ductil": False,
        "E": 10e9, "sigma_y": 40e6, "sigma_uts": 40e6},
    "Hierro fundido": {
        "nombre": "Hierro fundido gris", "ductil": False,
        "E": 100e9, "sigma_y": 215e6, "sigma_uts": 215e6},
}


# ─── Relaciones básicas ─────────────────────────────────────────────────────
def _check_pos(value, name):
    """Valida que un escalar sea finito y > 0 (rechaza nan, inf, ≤ 0)."""
    if not isinstance(value, (int, float, np.integer, np.floating)) \
            or isinstance(value, bool) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} debe ser un número finito > 0 (recibido {value!r})")


def stress(F, A):
    """σ = F / A  [Pa]."""
    _check_pos(A, "Área A")
    if not math.isfinite(F):
        raise ValueError("Fuerza F debe ser finita")
    return F / A


def strain(sigma, E):
    """ε = σ / E  [-]   (válida SOLO en la región elástica, ley de Hooke)."""
    _check_pos(E, "Módulo E")
    return sigma / E


def elongation(epsilon, L):
    """ΔL = ε · L  [m]."""
    _check_pos(L, "Longitud L")
    return epsilon * L


def stiffness(E, A, L):
    """Rigidez axial k = E·A / L  [N/m]  (ΔL = F/k en régimen elástico)."""
    _check_pos(E, "E"); _check_pos(A, "A"); _check_pos(L, "L")
    return E * A / L


def safety_factor(sigma_y, sigma):
    """Factor de seguridad frente a fluencia: FS = σy / σ  [-]."""
    _check_pos(sigma, "σ")
    return sigma_y / sigma


# ─── Material con magnitudes derivadas ──────────────────────────────────────
def get_material(material, overrides=None):
    """Devuelve una COPIA del material (por nombre o dict) con derivadas:
    eps_y, K, sigma_f. 'overrides' permite variar parámetros (sensibilidad)."""
    if isinstance(material, str):
        if material not in MATERIALS:
            raise ValueError(f"Material '{material}' no válido. "
                             f"Use: {list(MATERIALS)}")
        p = dict(MATERIALS[material]); p.setdefault("clave", material)
    elif isinstance(material, dict):
        p = dict(material)
    else:
        raise ValueError("material debe ser str o dict")
    if overrides:
        p.update(overrides)

    for k in ("E", "sigma_y", "sigma_uts"):
        _check_pos(p[k], k)
    if p["sigma_uts"] < p["sigma_y"]:
        raise ValueError("σuts debe ser ≥ σy")
    p["eps_y"] = p["sigma_y"] / p["E"]

    if p.get("ductil", True):
        for k in ("eps_u", "eps_f", "n", "r_f"):
            _check_pos(p[k], k)
        if not p["eps_y"] < p["eps_u"] < p["eps_f"]:
            raise ValueError("Se requiere εy < εu < εf")
        if p["r_f"] > 1:
            raise ValueError("r_f debe estar en (0, 1]")
        p["K"] = (p["sigma_uts"] - p["sigma_y"]) / (p["eps_u"] - p["eps_y"]) ** p["n"]
        p["sigma_f"] = p["r_f"] * p["sigma_uts"]
    else:                                   # frágil: rompe al llegar a σuts
        p["sigma_y"] = p["sigma_uts"]
        p["eps_y"] = p["eps_u"] = p["eps_f"] = p["sigma_uts"] / p["E"]
        p["K"] = 0.0
        p["n"] = float("nan")
        p["sigma_f"] = p["sigma_uts"]
    return p


# ─── Ley constitutiva σ(ε) y su inversa ε(σ) ───────────────────────────────
def sigma_of_strain(material, eps, overrides=None):
    """Esfuerzo de ingeniería σ(ε) [Pa]. Vectorizada. ε > εf → 0 (probeta rota)."""
    m = get_material(material, overrides)
    eps = np.atleast_1d(np.asarray(eps, dtype=float))
    if np.any(eps < 0) or not np.all(np.isfinite(eps)):
        raise ValueError("ε debe ser finita y ≥ 0 (solo tracción)")
    sig = np.zeros_like(eps)

    m1 = eps <= m["eps_y"]
    sig[m1] = m["E"] * eps[m1]
    if m.get("ductil", True):
        m2 = (eps > m["eps_y"]) & (eps <= m["eps_u"])
        sig[m2] = m["sigma_y"] + m["K"] * (eps[m2] - m["eps_y"]) ** m["n"]
        m3 = (eps > m["eps_u"]) & (eps <= m["eps_f"])
        t = (eps[m3] - m["eps_u"]) / (m["eps_f"] - m["eps_u"])
        sig[m3] = m["sigma_uts"] - (m["sigma_uts"] - m["sigma_f"]) * t ** 2
    return sig


def strain_of_stress(material, sigma, overrides=None):
    """Deformación ε(σ) en la rama ASCENDENTE (0 ≤ σ ≤ σuts) [-]. Vectorizada.
    Bajo control de carga no existe equilibrio para σ > σuts."""
    m = get_material(material, overrides)
    sigma = np.atleast_1d(np.asarray(sigma, dtype=float))
    if np.any(sigma < 0):
        raise ValueError("σ debe ser ≥ 0")
    if np.any(sigma > m["sigma_uts"] * (1 + 1e-12)):
        raise ValueError("σ > σuts: no hay equilibrio estático (la probeta falla)")
    eps = sigma / m["E"]
    if m.get("ductil", True):
        pl = sigma > m["sigma_y"]
        eps[pl] = m["eps_y"] + ((sigma[pl] - m["sigma_y"]) / m["K"]) ** (1.0 / m["n"])
    return eps


def stress_strain_curve(material, n=400, overrides=None):
    """Curva σ-ε de ingeniería hasta la fractura. Retorna (ε [-], σ [Pa]).
    Malla no uniforme (más puntos donde la curva cambia de pendiente)."""
    m = get_material(material, overrides)
    n = max(int(n), 60)
    if not m.get("ductil", True):
        return (np.linspace(0, m["eps_f"], max(n // 4, 20)),
                np.linspace(0, m["sigma_uts"], max(n // 4, 20)))
    n_el, n_h = max(n // 10, 10), int(n * 0.55)
    n_n = n - n_el - n_h
    e1 = np.linspace(0, m["eps_y"], n_el, endpoint=False)
    x = np.linspace(0, 1, n_h, endpoint=False) ** 2          # denso cerca de εy
    e2 = m["eps_y"] + x * (m["eps_u"] - m["eps_y"])
    e3 = np.linspace(m["eps_u"], m["eps_f"], n_n)
    eps = np.concatenate([e1, e2, e3])
    return eps, sigma_of_strain(m, eps)


def curve_key_points(material, overrides=None):
    """Puntos notables de la curva: fluencia, resistencia máxima y fractura."""
    m = get_material(material, overrides)
    return {"yield": (m["eps_y"], m["sigma_y"]),
            "uts": (m["eps_u"], m["sigma_uts"]),
            "fracture": (m["eps_f"], m["sigma_f"])}


# ─── Energía de deformación (por unidad de volumen) [J/m³] ──────────────────
def strain_energy_density(material, eps, overrides=None):
    """U(ε) = ∫₀^ε σ dε, en forma CERRADA (sin error numérico).  ε ≤ εf."""
    m = get_material(material, overrides)
    eps = float(eps)
    E, sy, ey = m["E"], m["sigma_y"], m["eps_y"]
    if eps <= ey:
        return 0.5 * E * eps ** 2
    U = 0.5 * sy * ey
    if not m.get("ductil", True):
        return U
    K, n, eu, ef = m["K"], m["n"], m["eps_u"], m["eps_f"]
    p = min(eps, eu) - ey
    U += sy * p + K * p ** (n + 1) / (n + 1)
    if eps > eu:
        d, su, sf = min(eps, ef) - eu, m["sigma_uts"], m["sigma_f"]
        t_max = d / (ef - eu)
        U += d * (su - (su - sf) * t_max ** 2 / 3.0)
    return U


def resilience(material, overrides=None):
    """Módulo de resiliencia U_r = σy² / 2E  [J/m³] (energía elástica máxima)."""
    m = get_material(material, overrides)
    return m["sigma_y"] ** 2 / (2 * m["E"])


def toughness(material, overrides=None):
    """Módulo de tenacidad U_T = ∫₀^εf σ dε  [J/m³] (forma cerrada)."""
    m = get_material(material, overrides)
    return strain_energy_density(m, m["eps_f"])


def trapezoid(y, x):
    """Integral trapezoidal ∫y dx (implementación propia, sin depender de la
    versión de NumPy)."""
    y, x = np.asarray(y, float), np.asarray(x, float)
    return float(np.sum(0.5 * (y[1:] + y[:-1]) * np.diff(x)))


# ─── Propiedades extraídas de una curva (verificación inversa) ──────────────
def fit_modulus(eps, sig, sigma_max):
    """Estima E ajustando σ = E·ε (por el origen) a los puntos con σ ≤ σ_max."""
    eps, sig = np.asarray(eps), np.asarray(sig)
    mask = sig <= sigma_max
    if mask.sum() < 2:
        raise ValueError("Muy pocos puntos en la zona lineal")
    return float(np.sum(eps[mask] * sig[mask]) / np.sum(eps[mask] ** 2))


def yield_offset(eps, sig, E, offset=0.002):
    """Esfuerzo de fluencia por el método del 0,2 % de deformación remanente.
    Intersección de la curva con la recta σ = E(ε - offset). None si no cruza."""
    eps, sig = np.asarray(eps), np.asarray(sig)
    g = sig - E * (eps - offset)
    idx = np.where((g[:-1] > 0) & (g[1:] <= 0))[0]
    if idx.size == 0:
        return None
    i = idx[0]
    t = g[i] / (g[i] - g[i + 1])
    return float(sig[i] + t * (sig[i + 1] - sig[i]))
