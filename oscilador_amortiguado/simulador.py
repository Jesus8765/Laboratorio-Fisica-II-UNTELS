"""Motor físico de OSCILLA-LAB: oscilador libre amortiguado  m·x'' + b·x' + k·x = 0.
Función pública: run_simulation(params) -> dict serializable a JSON (unidades SI)."""
import numpy as np
from scipy.integrate import solve_ivp

BANDA_ASENT = 0.02          # criterio de asentamiento: 2 % de la amplitud característica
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


def run_simulation(params):
    p = validar(params)
    m, k, b = p["m"], p["k"], p["b"]
    w0, beta, bc = np.sqrt(k / m), b / (2 * m), 2 * np.sqrt(m * k)
    zeta = b / bc
    regimen = clasificar(b, zeta)

    # Horizonte temporal: 8 constantes de tiempo de la raíz más lenta (o 6 periodos si b=0)
    periodo = tf = 2 * np.pi / w0
    if regimen == "sin":
        tf = 6 * periodo
    elif regimen == "sub":
        periodo = 2 * np.pi / np.sqrt(w0**2 - beta**2)
        tf = min(8 / beta, 60 * periodo)
    elif regimen == "critico":
        tf = 8 / w0
    else:
        g = np.sqrt(beta**2 - w0**2)
        tf = 8 * (beta + g) / w0**2                  # 1/|r1| con r1 = -ω0²/(β+γ)
    n = int(np.clip(40 * tf / (periodo if regimen in ("sin", "sub") else tf), 800, 8000))
    t = np.linspace(0, tf, n)

    xa, va, C1, C2, extra = solucion_analitica(t, p, w0, beta, regimen)
    xn, _ = solucion_numerica(t, p)
    error = np.abs(xn - xa)
    Ec, Ep = 0.5 * m * va**2, 0.5 * k * xa**2

    ref = max(abs(p["x0"]), abs(p["v0"]) / w0, 1e-12)        # amplitud característica inicial
    env = (extra["amp"] * np.exp(-beta * t)).tolist() if regimen in ("sin", "sub") else None
    fl = lambda v: None if v is None else float(v)
    der = {"w0": w0, "beta": beta, "zeta": zeta, "bc": bc,
           "beta_igual_zeta_w0": bool(np.isclose(beta, zeta * w0)),
           "wd": fl(extra.get("wd")), "amp": fl(extra.get("amp")), "fase": fl(extra.get("fase")),
           "r1": fl(extra.get("r1")), "r2": fl(extra.get("r2")), "C1": float(C1), "C2": float(C2),
           "tau": 1 / beta if beta > 0 else None,
           "ts_aprox": 4 / beta if regimen == "sub" else None,   # 4/β solo en subamortiguado
           "ts_num": tiempo_asentamiento(t, xa, ref), "error_max": float(error.max())}
    return {"params": p, "regimen": regimen, "etiqueta": ETIQUETAS[regimen],
            "derivados": {k_: (float(v) if isinstance(v, (np.floating,)) else v) for k_, v in der.items()},
            "tf": float(tf), "t": t.tolist(), "x": xa.tolist(), "v": va.tolist(),
            "x_num": xn.tolist(), "error": error.tolist(), "Ec": Ec.tolist(),
            "Ep": Ep.tolist(), "Em": (Ec + Ep).tolist(), "env": env,
            "Fk": (-k * xa).tolist(),     # fuerza elástica   F_k = -k·x
            "Fb": (-b * va).tolist()}     # fuerza viscosa    F_b = -b·v