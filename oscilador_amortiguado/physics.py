"""Núcleo matemático/físico de OSCILLA-LAB: oscilador libre amortiguado  m·x'' + b·x' + k·x = 0.
Validación, clasificación del régimen, solución analítica, integración RK45 y tiempo de asentamiento.
Unidades: Sistema Internacional (m en kg, k en N/m, b en N·s/m, x en m, v en m/s, t en s, E en J)."""
import numpy as np
from scipy.integrate import solve_ivp

BANDA_ASENT = 0.02          # criterio de asentamiento: 2 % de la amplitud característica
UNIDADES = {"m": "kg", "k": "N/m", "b": "N·s/m", "x": "m", "v": "m/s", "t": "s", "energia": "J",
            "fuerza": "N", "w0": "rad/s", "wd": "rad/s", "beta": "1/s", "tau": "s", "ts": "s", "fase": "rad",
            "error_pct_norm": "%"}   # Sistema Internacional
ETIQUETAS = {"sin": "SIN AMORTIGUAMIENTO", "sub": "SUBAMORTIGUADO",
             "critico": "CRÍTICAMENTE AMORTIGUADO", "sobre": "SOBREAMORTIGUADO"}


def validar(params):
    """Valida m>0, k>0, b>=0 y que todo sea numérico y finito."""
    try:
        p = {c: float(params[c]) for c in ("m", "k", "b", "x0", "v0")}
    except (KeyError, TypeError, ValueError):
        raise ValueError("Faltan parámetros o no son numéricos (m, k, b, x0, v0).")
    if not all(np.isfinite(list(p.values()))):
        raise ValueError("Todos los parámetros deben ser números finitos.")
    if p["m"] <= 0: raise ValueError("La masa m debe ser mayor que 0.")
    if p["k"] <= 0: raise ValueError("La constante elástica k debe ser mayor que 0.")
    if p["b"] < 0: raise ValueError("El amortiguamiento b no puede ser negativo.")
    return p


def clasificar(b, zeta):
    """Régimen con tolerancia (nunca == entre flotantes)."""
    if np.isclose(b, 0.0, atol=1e-12): return "sin"
    if np.isclose(zeta, 1.0, rtol=1e-6, atol=1e-6): return "critico"
    return "sub" if zeta < 1 else "sobre"


def solucion_analitica(t, p, w0, beta, regimen):
    """Devuelve x(t), v(t), C1, C2 y datos extra según el régimen."""
    x0, v0 = p["x0"], p["v0"]
    if regimen in ("sub", "sin"):          # x = e^(-βt)[A cos ωd t + B sen ωd t]
        wd = np.sqrt(w0**2 - beta**2)
        A, B = x0, (v0 + beta * x0) / wd
        e, c, s = np.exp(-beta * t), np.cos(wd * t), np.sin(wd * t)
        x = e * (A * c + B * s)
        v = e * ((-beta * A + wd * B) * c + (-beta * B - wd * A) * s)
        return x, v, A, B, {"wd": wd, "amp": np.hypot(A, B), "fase": np.arctan2(B, A)}
    if regimen == "critico":               # x = (C1 + C2 t) e^(-ω0 t)
        C1, C2 = x0, v0 + w0 * x0
        e = np.exp(-w0 * t)
        return (C1 + C2 * t) * e, e * (C2 - w0 * (C1 + C2 * t)), C1, C2, {}
    g = np.sqrt(beta**2 - w0**2)           # sobreamortiguado: r = -β ± γ
    r1, r2 = -beta + g, -beta - g
    C1 = (v0 - r2 * x0) / (r1 - r2)        # de x(0)=x0 y v(0)=v0
    C2 = x0 - C1
    e1, e2 = np.exp(r1 * t), np.exp(r2 * t)
    return C1 * e1 + C2 * e2, C1 * r1 * e1 + C2 * r2 * e2, C1, C2, {"r1": r1, "r2": r2}


def solucion_numerica(t, p):
    """x' = v ; v' = -(b/m) v - (k/m) x con solve_ivp RK45 sobre el MISMO vector t."""
    m, k, b = p["m"], p["k"], p["b"]
    sol = solve_ivp(lambda _t, y: [y[1], -(b / m) * y[1] - (k / m) * y[0]],
                    (t[0], t[-1]), [p["x0"], p["v0"]], method="RK45",
                    t_eval=t, rtol=1e-9, atol=1e-12)
    if not sol.success:
        raise RuntimeError(f"Fallo de integración: {sol.message}")
    return sol.y[0], sol.y[1]


def tiempo_asentamiento(t, x, ref):
    """Primer instante desde el cual |x| permanece dentro de la banda del 2 % hasta el final."""
    fuera = np.nonzero(np.abs(x) > BANDA_ASENT * ref)[0]
    if fuera.size == 0: return 0.0
    if fuera[-1] == len(t) - 1: return None          # no se asienta en el horizonte
    return float(t[fuera[-1] + 1])