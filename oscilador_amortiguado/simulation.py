"""Lógica de simulación de OSCILLA-LAB.
Función pública: run_simulation(params) -> dict serializable a JSON (unidades SI)."""
import numpy as np

try:                                   # como submódulo (paquete)
    from .validation import error_porcentual_normalizado
    from .physics import (UNIDADES, ETIQUETAS, clasificar, solucion_analitica, solucion_numerica,
                          tiempo_asentamiento, validar)
except ImportError:                    # ejecución directa
    from validation import error_porcentual_normalizado
    from physics import (UNIDADES, ETIQUETAS, clasificar, solucion_analitica, solucion_numerica,
                         tiempo_asentamiento, validar)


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
    error_pct = error_porcentual_normalizado(xa, xn)          # NUEVO: error % normalizado al pico de x_anal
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
           "ts_num": tiempo_asentamiento(t, xa, ref), "error_max": float(error.max()),
           "error_pct_norm_max": float(error_pct.max()), "error_pct_norm_medio": float(error_pct.mean())}   # NUEVOS
    return {"params": p, "regimen": regimen, "etiqueta": ETIQUETAS[regimen],
            "derivados": {k_: (float(v) if isinstance(v, (np.floating,)) else v) for k_, v in der.items()},
            "tf": float(tf), "t": t.tolist(), "x": xa.tolist(), "v": va.tolist(),
            "x_num": xn.tolist(), "error": error.tolist(), "Ec": Ec.tolist(),
            "Ep": Ep.tolist(), "Em": (Ec + Ep).tolist(), "env": env,
            "Fk": (-k * xa).tolist(),     # fuerza elástica   F_k = -k·x
            "Fb": (-b * va).tolist(),     # fuerza viscosa    F_b = -b·v
            "error_pct_norm": error_pct.tolist(), "unidades": UNIDADES}   # NUEVOS (campos compatibles)