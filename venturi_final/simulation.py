"""Simulacion: perfiles a lo largo del conducto y verificacion numerica."""
import numpy as np

import physics as ph


def resolver_numerico(D1, D2, Q, rho, P1, N):
    """Integra dP/dx con la regla del trapecio, tramo por tramo.

    N es el numero de subintervalos de cada tramo. No usa la ecuacion de
    Bernoulli ya integrada, por lo que sirve para contrastarla.
    """
    diametros = (D1, D1, D2, D2, D1, D1)  # diametro en cada union de tramos
    x = [np.array([0.0])]
    D = [np.array([D1])]
    P = [np.array([P1])]
    x0, P0 = 0.0, P1
    for i, largo in enumerate(ph.TRAMOS):
        xs = np.linspace(x0, x0 + largo, N + 1)
        Ds = np.linspace(diametros[i], diametros[i + 1], N + 1)
        pendiente = (diametros[i + 1] - diametros[i]) / largo
        f = ph.gradiente_presion(Ds, pendiente, Q, rho)
        pasos = 0.5 * (f[1:] + f[:-1]) * np.diff(xs)
        Ps = P0 + np.cumsum(pasos)
        x.append(xs[1:])
        D.append(Ds[1:])
        P.append(Ps)
        x0, P0 = xs[-1], Ps[-1]
    return np.concatenate(x), np.concatenate(D), np.concatenate(P)


def run_simulation(params):
    """Ejecuta una corrida. params: D1, D2, Q, rho, P1 (opcionales: mu, N, Pv)."""
    D1, D2 = float(params["D1"]), float(params["D2"])
    Q, rho, P1 = float(params["Q"]), float(params["rho"]), float(params["P1"])
    mu = float(params.get("mu", ph.FLUIDOS["agua"]["mu"]))
    N = int(params.get("N", 100))
    Pv = float(params.get("Pv", ph.PV_AGUA))
    ph.validar_parametros(D1, D2, Q, rho, P1, mu)
    if N < 1:
        raise ValueError("N debe ser un entero mayor o igual que 1")

    # Solucion analitica (secciones 1 y 2)
    v1 = ph.velocidad(Q, D1)
    v2 = ph.velocidad(Q, D2)
    dP = ph.caida_presion(rho, v1, D1, D2)
    P2 = P1 - dP

    # Solucion numerica y perfiles
    x, D, P_num = resolver_numerico(D1, D2, Q, rho, P1, N)
    v = ph.velocidad(Q, D)
    P_an = ph.presion_bernoulli(P1, rho, v1, v)
    i2 = 2 * N  # primer nodo de la garganta
    dP_num = P1 - P_num[i2]

    valido = bool(P2 > 0)
    estado = ph.estado_flujo(P2, Pv)
    advertencia = {
        "ok": "",
        "cavitacion": ("P2 <= Pv: el liquido se vaporiza en la garganta "
                       "(cavitacion); el modelo ideal deja de ser aplicable."),
        "no_valido": ("P2 <= 0: presion absoluta imposible; el modelo ideal "
                      "no es aplicable."),
    }[estado]

    return {
        "valido": valido,
        "estado": estado,
        "advertencia": advertencia,
        "Pv": Pv,
        "margen_Pv": P2 - Pv,
        "Q_cav": ph.caudal_cavitacion(D1, D2, rho, P1, Pv),
        "v1": v1,
        "v2": v2,
        "P2": P2,
        "dP": dP,
        "h": ph.altura_manometrica(dP, rho),
        "razon_D": D2 / D1,
        "Re": ph.reynolds(rho, v1, D1, mu),
        "dP_num": dP_num,
        "error_dP_pct": abs(dP_num - dP) / dP * 100.0,
        "error_max_perfil_pct": np.max(np.abs(P_num - P_an)) / dP * 100.0,
        "perfil": {"x": x, "D": D, "v": v, "P_analitica": P_an,
                   "P_numerica": P_num},
    }
