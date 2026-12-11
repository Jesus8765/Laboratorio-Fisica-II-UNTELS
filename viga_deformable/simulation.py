"""
simulation.py  -  Contrato del módulo: run_simulation(params).

Valida las entradas, llama a physics.py, evalúa advertencias de validez del
modelo y devuelve resultados estructurados. También guarda cada corrida en CSV.
No contiene código de interfaz.
"""
import csv
import os
from datetime import datetime

import numpy as np

import physics as ph

# Criterios de advertencia (propuestos; se revisarán con la literatura)
LIMITE_CORTANTE_PCT = 1.0  # advertir si el cortante aumentaría la flecha en más de 1 %
LIMITE_FLECHA_REL = 0.05   # advertir si delta_max/L > 0.05 (pequeñas deformaciones)
LIMITE_MUY_CORTA = 2.0     # con cortante: advertir si L/h < 2
LIMITE_LATERAL = 3.0       # advertir si la carga crítica lateral < 3 veces la carga aplicada (propuesto)

# Alias para aceptar nombres en español
_ALIAS_APOYO = {
    "voladizo": "cantilever",
    "simplemente_apoyada": "simply_supported",
    "cantilever": "cantilever",
    "simply_supported": "simply_supported",
}

CAMPOS_CSV = [
    "id_corrida", "fecha_hora", "apoyo",
    "F_N", "a_m", "L_m", "b_m", "h_m", "E_Pa",
    "I_m4", "delta_max_m", "x_max_m", "k_N_m", "sigma_max_Pa", "U_J",
    "L_sobre_h", "error_pct", "cortante", "nu", "kappa", "aumento_cortante_pct",
    "carga", "w_N_m", "factor_lateral",
    "advertencias",
]


def _validar(params):
    """Verifica las entradas y devuelve los parámetros normalizados."""
    p = dict(params)
    apoyo = _ALIAS_APOYO.get(str(p.get("support", "")).lower())
    if apoyo is None:
        raise ValueError("support debe ser 'cantilever' o 'simply_supported'.")
    p["support"] = apoyo
    p["load"] = str(p.get("load", "point")).lower()
    if p["load"] not in ("point", "uniform"):
        raise ValueError("load debe ser 'point' (carga puntual) o 'uniform' (carga uniforme).")
    if p["load"] == "uniform":
        if "w" not in p or not np.isfinite(p["w"]) or p["w"] <= 0:
            raise ValueError("Con carga uniforme, w (N/m) debe ser un número positivo.")
        if "L" in p and np.isfinite(p["L"]) and p["L"] > 0:
            p["F"] = p["w"] * p["L"]            # resultante de la carga, para reportes
        p["a"] = p["L"] if apoyo == "cantilever" else p["L"] / 2    # solo referencia (punto de la resultante en apoyada)
    for clave in ("F", "L", "b", "h", "E"):
        if clave not in p:
            raise ValueError(f"Falta el parámetro obligatorio '{clave}'.")
        if not np.isfinite(p[clave]) or p[clave] <= 0:
            raise ValueError(f"El parámetro '{clave}' debe ser un número positivo (SI).")
    p.setdefault("a", p["L"] if apoyo == "cantilever" else p["L"] / 2)
    if not (0 < p["a"] <= p["L"]) or (apoyo == "simply_supported" and p["a"] >= p["L"]):
        raise ValueError("La posición de la carga 'a' debe cumplir 0 < a <= L "
                         "(y a < L en la viga simplemente apoyada).")
    p.setdefault("n_points", 501)
    if int(p["n_points"]) < 11:
        raise ValueError("n_points debe ser al menos 11.")
    p["n_points"] = int(p["n_points"])
    p.setdefault("sigma_y", None)
    # Corrección por cortante (v2): opcional
    p["shear"] = bool(p.get("shear", False))
    p.setdefault("nu", 0.30)
    p.setdefault("kappa", 5.0 / 6.0)
    if p["shear"]:
        if not (0.0 < p["nu"] < 0.5):
            raise ValueError("El coeficiente de Poisson nu debe cumplir 0 < nu < 0,5.")
        if not (0.0 < p["kappa"] <= 1.0):
            raise ValueError("El factor de corte kappa debe cumplir 0 < kappa <= 1.")
    return p


def run_simulation(params):
    """
    Ejecuta una simulación y devuelve un diccionario de resultados.

    params (todo en SI): support, F, a, L, b, h, E, [n_points], [sigma_y]
    """
    p = _validar(params)
    ap, F, a, L, b, h, E = p["support"], p["F"], p["a"], p["L"], p["b"], p["h"], p["E"]
    unif = p["load"] == "uniform"
    w = p.get("w")

    I = ph.momento_inercia(b, h)
    S = ph.modulo_seccion(b, h)

    # Malla: se incluye exactamente x = a para capturar bien el punto de carga
    x = np.unique(np.concatenate([np.linspace(0.0, L, p["n_points"]), [a]]))

    if unif:
        M = ph.momento_uniforme(x, ap, w, L)
        d_flex = ph.deflexion_uniforme(x, ap, w, L, E, I)
        d_num = ph._doble_integral(-M / (E * I), x, ap, L)
    else:
        M = ph.momento_flector(x, ap, F, a, L)
        d_flex = ph.deflexion_analitica(x, ap, F, a, L, E, I)      # flexión (Euler-Bernoulli)
        d_num = ph.deflexion_numerica(x, ap, F, a, L, E, I)
    if p["shear"]:
        G = ph.modulo_cortante(E, p["nu"])
        if unif:
            d_cort = ph.deflexion_cortante_uniforme(x, ap, w, L, G, b * h, p["kappa"])
        else:
            d_cort = ph.deflexion_cortante(x, ap, F, a, L, G, b * h, p["kappa"])
    else:
        d_cort = np.zeros_like(x)
    d_an = d_flex + d_cort                                      # deflexión total
    d_num_tot = d_num + d_cort

    i_max = int(np.argmax(d_an))
    delta_max = float(d_an[i_max])
    delta_max_flex = float(np.max(d_flex))
    delta_en_carga = float(np.interp(a, x, d_an))

    if unif:
        sigma_max = ph.momento_maximo_uniforme(ap, w, L) / S
        U = 0.5 * w * float(np.trapz(d_an, x) if hasattr(np, "trapz") else np.trapezoid(d_an, x))
    else:
        sigma_max = ph.esfuerzo_maximo(ap, F, a, L, b, h)
        U = ph.energia_deformacion(F, delta_en_carga)
    lam = ph.carga_critica_lateral(ap, p["load"], F, a, L, b, h, E, p["nu"])
    resultado = {
        "params": p,
        "x": x,
        "delta_analitica": d_an,
        "delta_numerica": d_num_tot,
        "delta_flexion": d_flex,
        "delta_cortante": d_cort,
        "aumento_cortante_pct": (delta_max - delta_max_flex) / delta_max_flex * 100.0,
        "delta_max": delta_max,
        "x_max": float(x[i_max]),
        "I": I,
        "S": S,
        "k": F / delta_max,
        "sigma_max": sigma_max,
        "U": U,
        "M": M,
        "factor_lateral": lam,
        "L_over_h": L / h,
        # El error numérico se mide sobre la parte de flexión, que es la que se integra
        "error_pct": ph.error_porcentual(float(np.max(d_num)), delta_max_flex),
    }

    # Advertencias de validez del modelo
    adv = []
    if not p["shear"]:
        # Aumento de flecha que produciría el cortante (con nu y kappa de los parámetros)
        G_est = ph.modulo_cortante(E, p["nu"])
        d_est = d_flex + (ph.deflexion_cortante_uniforme(x, ap, w, L, G_est, b * h, p["kappa"]) if unif
                          else ph.deflexion_cortante(x, ap, F, a, L, G_est, b * h, p["kappa"]))
        aumento_est = (float(np.max(d_est)) - delta_max_flex) / delta_max_flex * 100.0
        resultado["aumento_cortante_est_pct"] = aumento_est
        if aumento_est > LIMITE_CORTANTE_PCT:
            adv.append(f"La deformación por cortante aumentaría la flecha en ≈ {aumento_est:.1f} % "
                       f"(L/h = {L/h:.1f}); active la corrección por cortante.")
    if p["shear"] and L / h < LIMITE_MUY_CORTA:
        adv.append(f"L/h = {L/h:.1f} < {LIMITE_MUY_CORTA:.0f}: viga muy corta; incluso con la "
                   "corrección por cortante conviene contrastar con un modelo 2D/3D.")
    if delta_max / L > LIMITE_FLECHA_REL:
        adv.append(f"delta_max/L = {delta_max/L:.3f} > {LIMITE_FLECHA_REL}: "
                   "ya no se cumple la hipótesis de pequeñas deformaciones.")
    if lam is not None and lam < LIMITE_LATERAL:
        adv.append(f"Estabilidad lateral: la carga crítica de pandeo lateral es solo {lam:.1f} veces la carga "
                   f"aplicada (< {LIMITE_LATERAL:.0f}); la sección es muy esbelta (h/b = {h/b:.1f}) y conviene arriostrar.")
    if p["sigma_y"] is not None and sigma_max > p["sigma_y"]:
        adv.append("sigma_max supera el esfuerzo de fluencia: sale del rango elástico.")
    resultado["warnings"] = adv
    return resultado


def fila_resultado(resultado, id_corrida=1):
    """Convierte el resultado de una corrida en una fila (diccionario) del CSV."""
    p = resultado["params"]
    return {
        "id_corrida": id_corrida,
        "fecha_hora": datetime.now().isoformat(timespec="seconds"),
        "apoyo": p["support"],
        "F_N": p["F"], "a_m": p["a"], "L_m": p["L"], "b_m": p["b"], "h_m": p["h"], "E_Pa": p["E"],
        "I_m4": resultado["I"], "delta_max_m": resultado["delta_max"],
        "x_max_m": resultado["x_max"], "k_N_m": resultado["k"],
        "sigma_max_Pa": resultado["sigma_max"], "U_J": resultado["U"],
        "L_sobre_h": resultado["L_over_h"], "error_pct": resultado["error_pct"],
        "cortante": "si" if p["shear"] else "no", "nu": p["nu"] if p["shear"] else "",
        "kappa": p["kappa"] if p["shear"] else "",
        "aumento_cortante_pct": resultado["aumento_cortante_pct"],
        "carga": p["load"], "w_N_m": p.get("w", ""),
        "factor_lateral": "" if resultado["factor_lateral"] is None else resultado["factor_lateral"],
        "advertencias": " | ".join(resultado["warnings"]),
    }


def guardar_csv(resultado, ruta="corridas.csv"):
    """Agrega una fila con los parámetros y resultados de la corrida a un CSV."""
    existe = os.path.exists(ruta)
    n = 1
    if existe:
        with open(ruta, newline="", encoding="utf-8") as f:
            n = sum(1 for _ in f)          # encabezado + filas previas
    fila = fila_resultado(resultado, n)
    with open(ruta, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS_CSV)
        if not existe:
            w.writeheader()
        w.writerow(fila)
    return fila


def curva_carga_deflexion(params, n_pasos=20):
    """Incrementa la carga de forma cuasiestática de 0 a su valor y devuelve (carga_i, delta_max_i, U_i).
    La carga es F (puntual) o la resultante w*L (uniforme), en newton."""
    unif = str(params.get("load", "point")).lower() == "uniform"
    clave = "w" if unif else "F"
    factor = params["L"] if unif else 1.0
    valores = np.linspace(0.0, params[clave], n_pasos + 1)[1:]
    dms, us = [], []
    for v in valores:
        r = run_simulation({**params, clave: float(v)})
        dms.append(r["delta_max"])
        us.append(r["U"])
    return np.concatenate([[0.0], valores * factor]), np.concatenate([[0.0], dms]), np.array(us)
