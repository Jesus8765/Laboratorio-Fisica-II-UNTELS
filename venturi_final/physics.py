"""Nucleo matematico del modulo "Venturi interactivo" (unidades SI)."""
import numpy as np

G = 9.81  # gravedad, m/s^2

# Biblioteca de fluidos: densidad (kg/m^3) y viscosidad (Pa.s) a 20 C
FLUIDOS = {"agua": {"rho": 1000.0, "mu": 1.0e-3}}

# Presion de vapor del agua a 20 C (Pa): umbral de cavitacion del modelo
PV_AGUA = 2339.0

# Longitudes de los tramos (m): entrada, convergente, garganta, divergente, salida
TRAMOS = (0.10, 0.10, 0.05, 0.15, 0.10)


def validar_parametros(D1, D2, Q, rho, P1, mu):
    """Detiene el calculo si los datos no tienen sentido fisico."""
    valores = {"D1": D1, "D2": D2, "Q": Q, "rho": rho, "P1": P1, "mu": mu}
    for nombre, valor in valores.items():
        if not np.isfinite(valor) or valor <= 0:
            raise ValueError(f"{nombre} debe ser un numero mayor que cero")
    if D2 >= D1:
        raise ValueError("D2 debe ser menor que D1")


def velocidad(Q, D):
    """Continuidad: v = 4Q / (pi D^2)."""
    return 4.0 * Q / (np.pi * D**2)


def caida_presion(rho, v1, D1, D2):
    """Continuidad + Bernoulli: dP = 0.5 rho v1^2 [(D1/D2)^4 - 1]."""
    return 0.5 * rho * v1**2 * ((D1 / D2) ** 4 - 1.0)


def altura_manometrica(dP, rho):
    """h = dP / (rho g)."""
    return dP / (rho * G)


def reynolds(rho, v, D, mu):
    """Re = rho v D / mu."""
    return rho * v * D / mu


def presion_bernoulli(P1, rho, v1, v):
    """Perfil analitico: P(x) = P1 - 0.5 rho [v(x)^2 - v1^2]."""
    return P1 - 0.5 * rho * (v**2 - v1**2)


def gradiente_presion(D, dDdx, Q, rho):
    """dP/dx = -rho v dv/dx = 2 rho v^2 (dD/dx) / D."""
    return 2.0 * rho * velocidad(Q, D) ** 2 * dDdx / D


def estado_flujo(P2, Pv=PV_AGUA):
    """Clasifica el resultado: 'ok', 'cavitacion' (0 < P2 <= Pv) o 'no_valido'."""
    if P2 <= 0:
        return "no_valido"
    if P2 <= Pv:
        return "cavitacion"
    return "ok"


def caudal_cavitacion(D1, D2, rho, P1, Pv=PV_AGUA):
    """Caudal (m^3/s) con el que la garganta alcanza P2 = Pv.

    De P1 - Pv = 0.5 rho v1^2 [(D1/D2)^4 - 1] se despeja v1 y luego Q = v1 A1.
    Si P1 <= Pv devuelve 0.
    """
    if P1 <= Pv:
        return 0.0
    v1 = np.sqrt(2.0 * (P1 - Pv) / (rho * ((D1 / D2) ** 4 - 1.0)))
    return v1 * np.pi * D1**2 / 4.0
