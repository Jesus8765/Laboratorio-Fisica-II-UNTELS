"""
motor.py - Motor físico del simulador de ensayos de acero.

Toda la lógica y las fórmulas están aquí, en Python puro (numpy).
app.py solo dibuja lo que este módulo calcula.

MODO 1 - TRACCIÓN (curva esfuerzo-deformación de ingeniería, por tramos)
    elástico      : σ = E·ε                      (ε ≤ εy)
    fluencia      : σ = σy                       (εy < ε ≤ εsh)
    endurecimiento: σ = σu - (σu-σy)·((εu-ε)/(εu-εsh))²   (εsh < ε ≤ εu)
    estricción    : σ cae de σu a σf = 0.8·σu    (εu < ε ≤ εf)  -> rotura en εf
    F = σ·A ; ΔL = ε·L ; U = A·L·∫σ dε ; Fy = σy·A ; Fu = σu·A ; FS = Fy/Ftrab

MODO 2 - FLEXIÓN (viga simplemente apoyada, cargas puntuales, Euler-Bernoulli)
    RA = Σ P(1-a/L) ; RB = Σ P·a/L
    V(x), M(x) por equilibrio ; I = π d⁴/64 ; c = d/2
    σmax = Mmax·c/I ; My = σy·I/c ; Mp = σy·d³/6 (rótula plástica, sección circular)
    v(x) por superposición:
        x ≤ a : v = P·b·x·(L²-b²-x²) / (6·E·I·L)
        x > a : v = P·a·(L-x)·(2Lx-x²-a²) / (6·E·I·L)
"""

from dataclasses import dataclass
import math

import numpy as np

E = 200e9                      # módulo de Young del acero (Pa)
SIGMA_F = 0.80                 # σ de ingeniería en la rotura = 0.8·σu

# Valores TÍPICOS de referencia (los ensayos reales varían entre lotes).
ACEROS = {
    "ASTM A36":             dict(sy=250e6, su=400e6, e_sh=0.020, e_u=0.18, e_f=0.23),
    "AISI 1045 (laminado)": dict(sy=310e6, su=565e6, e_sh=0.008, e_u=0.10, e_f=0.16),
    "ASTM A572 Gr.50":      dict(sy=345e6, su=450e6, e_sh=0.020, e_u=0.16, e_f=0.21),
}

# Malla de deformaciones: puntos por tramo (el índice de cada hito es fijo)
_N_EL, _N_PL, _N_EN, _N_ES = 40, 30, 80, 60
I_Y = _N_EL                    # paso donde empieza la fluencia (ε = εy)
I_SH = I_Y + _N_PL             # fin de la meseta
I_U = I_SH + _N_EN             # carga máxima (ε = εu)
N_PASOS = I_U + _N_ES          # rotura (ε = εf)


# ------------------------------------------------------------- geometría
def area_m2(d_mm: float) -> float:
    return math.pi * (d_mm / 1000.0) ** 2 / 4.0


def inercia_m4(d_mm: float) -> float:
    return math.pi * (d_mm / 1000.0) ** 4 / 64.0


# ---------------------------------------------------------------- tracción
@dataclass
class Tension:
    nombre: str
    sy: float
    su: float
    e_u: float
    e_f: float
    area_mm2: float
    Fy_kN: float
    Fu_kN: float
    eps_y: float
    rigidez_kN_m: float
    FS_trabajo: float
    paso: np.ndarray
    eps: np.ndarray
    sigma_MPa: np.ndarray
    F_kN: np.ndarray
    dL_mm: np.ndarray
    U_J: np.ndarray


def sigma_tension(eps, m):
    """σ de ingeniería (Pa) para el acero m, según el modelo por tramos."""
    eps = np.asarray(eps, dtype=float)
    sy, su, e_sh, e_u, e_f = m["sy"], m["su"], m["e_sh"], m["e_u"], m["e_f"]
    e_y = sy / E
    sf = SIGMA_F * su
    s_el = E * eps
    s_pl = np.full_like(eps, sy)
    s_en = su - (su - sy) * ((e_u - eps) / (e_u - e_sh)) ** 2
    s_es = su - (su - sf) * ((eps - e_u) / (e_f - e_u)) ** 2
    return np.select([eps <= e_y, eps <= e_sh, eps <= e_u], [s_el, s_pl, s_en], default=s_es)


def validar_tension(d_mm, L_m, F_trab_kN):
    err = []
    if not d_mm > 0:
        err.append("El diámetro debe ser mayor que cero.")
    if not L_m > 0:
        err.append("La longitud debe ser mayor que cero.")
    if F_trab_kN < 0:
        err.append("La carga de trabajo no puede ser negativa.")
    return err


def tension(acero: str, d_mm: float, L_m: float, F_trab_kN: float = 0.0) -> Tension:
    err = validar_tension(d_mm, L_m, F_trab_kN)
    if err:
        raise ValueError(" ".join(err))
    m = ACEROS[acero]
    e_y = m["sy"] / E
    eps = np.concatenate([
        np.linspace(0, e_y, _N_EL + 1),
        np.linspace(e_y, m["e_sh"], _N_PL + 1)[1:],
        np.linspace(m["e_sh"], m["e_u"], _N_EN + 1)[1:],
        np.linspace(m["e_u"], m["e_f"], _N_ES + 1)[1:],
    ])
    sigma = sigma_tension(eps, m)
    A = area_m2(d_mm)
    U = np.concatenate([[0.0], np.cumsum(0.5 * (sigma[1:] + sigma[:-1]) * np.diff(eps))]) * A * L_m
    Fy = m["sy"] * A
    return Tension(
        nombre=acero, sy=m["sy"], su=m["su"], e_u=m["e_u"], e_f=m["e_f"],
        area_mm2=A * 1e6, Fy_kN=Fy / 1e3, Fu_kN=m["su"] * A / 1e3, eps_y=e_y,
        rigidez_kN_m=A * E / L_m / 1e3,
        FS_trabajo=(Fy / (F_trab_kN * 1e3)) if F_trab_kN > 0 else float("inf"),
        paso=np.arange(len(eps)), eps=eps, sigma_MPa=sigma / 1e6, F_kN=sigma * A / 1e3,
        dL_mm=eps * L_m * 1e3, U_J=U,
    )


def estado_tension(t: Tension, i: int):
    """Régimen del paso i -> (código, mensaje)."""
    if i >= N_PASOS:
        return "rotura", "¡ROTURA! · La probeta se fractura en la zona del cuello."
    if i == I_U:
        return "plastico", "CARGA MÁXIMA · Se alcanza σu; a partir de aquí empieza la estricción."
    if i > I_U:
        return "estriccion", "ESTRICCIÓN · Se forma el cuello: el esfuerzo de ingeniería cae."
    if i > I_SH:
        return "plastico", "ENDURECIMIENTO POR DEFORMACIÓN · Zona plástica."
    if i >= I_Y:
        return "plastico", "FLUENCIA · Se alcanzó el límite elástico (meseta de fluencia)."
    if t.eps[i] >= 0.9 * t.eps_y:
        return "warn", "PRECAUCIÓN · Cerca del límite de fluencia."
    return "ok", "RÉGIMEN ELÁSTICO · Por debajo del límite de fluencia."


def factor_seguridad_tension(t: Tension, i: int) -> float:
    return t.Fy_kN / t.F_kN[i] if t.F_kN[i] > 0 else float("inf")


# ------------------------------------------------------------------ flexión
@dataclass
class Viga:
    nombre: str
    L: float
    sy_MPa: float
    inercia: float
    My_kNm: float
    Mp_kNm: float
    RA_kN: float
    RB_kN: float
    M_max_kNm: float
    sigma_max_MPa: float
    v_max_mm: float
    FS: float
    x: np.ndarray
    V_kN: np.ndarray
    M_kNm: np.ndarray
    sigma_MPa: np.ndarray
    v_m: np.ndarray


def validar_viga(d_mm, L_m, cargas, factor):
    err = []
    if not d_mm > 0:
        err.append("El diámetro debe ser mayor que cero.")
    if not L_m > 0:
        err.append("La luz debe ser mayor que cero.")
    if not cargas:
        err.append("Debe haber al menos una carga.")
    for k, (a, P) in enumerate(cargas, 1):
        if not 0 < a < 1:
            err.append(f"La posición del peso {k} debe estar entre 0 y 100 % de la luz.")
        if P < 0:
            err.append(f"La carga {k} no puede ser negativa.")
    if factor < 0:
        err.append("El factor de aplicación no puede ser negativo.")
    return err


def viga(acero: str, d_mm: float, L_m: float, cargas, factor: float = 1.0, n: int = 400) -> Viga:
    """cargas = [(posición como fracción de L, P en kN), ...]; factor escala todas las cargas."""
    err = validar_viga(d_mm, L_m, cargas, factor)
    if err:
        raise ValueError(" ".join(err))
    m = ACEROS[acero]
    sy = m["sy"]
    I = inercia_m4(d_mm)
    c = d_mm / 2000.0
    EI = E * I
    x = np.linspace(0.0, L_m, n + 1)
    P_N = [(a * L_m, P * factor * 1e3) for a, P in cargas]       # (a en m, P en N)

    RA = sum(P * (1 - a / L_m) for a, P in P_N)
    RB = sum(P * a / L_m for a, P in P_N)
    V = np.full_like(x, RA)
    M = RA * x
    v = np.zeros_like(x)
    for a, P in P_N:
        b = L_m - a
        V -= P * (x > a)
        M -= P * np.clip(x - a, 0.0, None)
        izq = P * b * x * (L_m ** 2 - b ** 2 - x ** 2) / (6 * EI * L_m)
        der = P * a * (L_m - x) * (2 * L_m * x - x ** 2 - a ** 2) / (6 * EI * L_m)
        v += np.where(x <= a, izq, der)

    sigma = np.abs(M) * c / I
    M_max = float(np.max(np.abs(M)))
    s_max = float(sigma.max())
    return Viga(
        nombre=acero, L=L_m, sy_MPa=sy / 1e6, inercia=I,
        My_kNm=sy * I / c / 1e3, Mp_kNm=sy * (d_mm / 1000.0) ** 3 / 6.0 / 1e3,
        RA_kN=RA / 1e3, RB_kN=RB / 1e3, M_max_kNm=M_max / 1e3,
        sigma_max_MPa=s_max / 1e6, v_max_mm=float(v.max()) * 1e3,
        FS=(sy / s_max) if s_max > 0 else float("inf"),
        x=x, V_kN=V / 1e3, M_kNm=M / 1e3, sigma_MPa=sigma / 1e6, v_m=v,
    )


def estado_viga(b: Viga):
    if b.M_max_kNm >= b.Mp_kNm:
        return "rotura", "¡COLAPSO! · Mmax ≥ Mp: se forma una rótula plástica en la viga."
    if b.M_max_kNm >= b.My_kNm:
        return "plastico", ("FLUENCIA PARCIAL · σmax ≥ σy en las fibras extremas. "
                            "La deflexión elástica ya no es válida (solo referencial).")
    if b.sigma_max_MPa >= 0.9 * b.sy_MPa:
        return "warn", "PRECAUCIÓN · Cerca del límite de fluencia."
    return "ok", "RÉGIMEN ELÁSTICO · La viga soporta la carga con seguridad."
