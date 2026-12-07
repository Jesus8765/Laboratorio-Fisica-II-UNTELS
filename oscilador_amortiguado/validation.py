"""Validación de OSCILLA-LAB: error porcentual normalizado, caso patrón y «Validar experimento».
Uso en consola:  python validation.py      (ejecuta el caso patrón y la suite de regímenes)"""
import math

import numpy as np

# ----------------------------------------------------------------------------------------------
# Error porcentual NORMALIZADO (no es error relativo punto a punto)
#     e%(t) = 100 · |x_num(t) − x_anal(t)| / max|x_anal|
# Se normaliza con el pico de la solución analítica para no dividir entre ~0 en los cruces por cero.
# ----------------------------------------------------------------------------------------------
def error_porcentual_normalizado(x_anal, x_num):
    xa, xn = np.asarray(x_anal, dtype=float), np.asarray(x_num, dtype=float)
    pico = float(np.max(np.abs(xa))) if xa.size else 0.0
    if pico == 0.0:                                   # x ≡ 0 (x0 = 0 y v0 = 0): no hay error que normalizar
        return np.zeros_like(xa)
    return 100.0 * np.abs(xn - xa) / pico


# ----------------------------------------------------------------------------------------------
# Caso patrón reproducible (unidades SI) y valores de referencia con su tolerancia absoluta
# ----------------------------------------------------------------------------------------------
CASO_PATRON = {"m": 1.0, "k": 20.0, "b": 2.0, "x0": 0.1, "v0": 0.0}      # kg, N/m, N·s/m, m, m/s
ESPERADO_PATRON = {                                  # clave de derivados: (valor esperado, tolerancia)
    "w0": (4.4721, 1e-4), "beta": (1.0, 1e-9), "zeta": (0.2236, 1e-4), "bc": (8.9443, 1e-4),
    "wd": (4.3589, 1e-4), "amp": (0.1026, 1e-4), "fase": (0.2255, 1e-4),
    "ts_aprox": (4.0, 1e-9), "ts_num": (3.785, 0.02)}
CASOS_PRUEBA = {                                     # suite interna: (parámetros, régimen esperado)
    "patron": (CASO_PATRON, "sub"),
    "sin_amortiguamiento": ({**CASO_PATRON, "b": 0.0}, "sin"),
    "critico": ({**CASO_PATRON, "b": 2 * math.sqrt(CASO_PATRON["m"] * CASO_PATRON["k"])}, "critico"),
    "sobreamortiguado": ({**CASO_PATRON, "b": 30.0}, "sobre")}
TOL_CRITICO = {"rtol": 1e-6, "atol": 1e-6}           # misma tolerancia que physics.clasificar (ζ ≈ 1)


def _regimen_esperado(b, zeta):
    """Regla de clasificación recalculada de forma independiente (para contrastar con physics.clasificar)."""
    if math.isclose(b, 0.0, abs_tol=1e-12): return "sin"
    if math.isclose(zeta, 1.0, rel_tol=TOL_CRITICO["rtol"], abs_tol=TOL_CRITICO["atol"]): return "critico"
    return "sub" if zeta < 1 else "sobre"


def _chk(nombre, obtenido, esperado, tol=0.0):
    numerico = isinstance(esperado, (int, float)) and not isinstance(esperado, bool) and obtenido is not None
    ok = abs(obtenido - esperado) <= tol if numerico else obtenido == esperado
    return {"nombre": nombre, "obtenido": obtenido, "esperado": esperado, "tolerancia": tol, "ok": bool(ok)}


def validar_experimento(params=None, tol_error_pct=1e-4):
    """Ejecuta run_simulation(params) (por defecto el caso patrón) y verifica coherencia física y numérica.
    Devuelve {"ok", "resumen", "params", "es_caso_patron", "checks": [{nombre, obtenido, esperado, tolerancia, ok}]}."""
    try:
        from .simulation import run_simulation
    except ImportError:
        from simulation import run_simulation
    r = run_simulation(dict(CASO_PATRON if params is None else params))
    p, d = r["params"], r["derivados"]
    m, k, b = p["m"], p["k"], p["b"]
    w0, beta, bc = math.sqrt(k / m), b / (2 * m), 2 * math.sqrt(m * k)          # fórmulas independientes
    zeta = b / bc
    rel = lambda v: 1e-9 * max(1.0, abs(v))
    c = [_chk("x(0) = x0", r["x"][0], p["x0"], 1e-12), _chk("v(0) = v0", r["v"][0], p["v0"], 1e-12),
         _chk("ω₀ = √(k/m)", d["w0"], w0, rel(w0)), _chk("β = b/(2m)", d["beta"], beta, rel(beta)),
         _chk("b_c = 2√(mk)", d["bc"], bc, rel(bc)), _chk("ζ = b/b_c", d["zeta"], zeta, rel(zeta)),
         _chk("β = ζ·ω₀", d["beta_igual_zeta_w0"], True),
         _chk("régimen coherente con ζ", r["regimen"], _regimen_esperado(b, zeta)),
         _chk("error % normalizado máx. (analítica vs RK45)", d["error_pct_norm_max"], 0.0, tol_error_pct)]
    if r["regimen"] in ("sub", "sin"):
        wd = math.sqrt(max(w0 ** 2 - beta ** 2, 0.0))
        c.append(_chk("ω_d = √(ω₀² − β²)", d["wd"], wd, rel(wd)))
    E = np.asarray(r["Em"])
    if b > 0:
        c.append(_chk("energía mecánica no creciente (b > 0)", bool(np.all(np.diff(E) <= 1e-9 * max(E[0], 1e-300))), True))
    else:
        c.append(_chk("energía mecánica constante (b = 0)", float(np.max(np.abs(E - E[0]))), 0.0, 1e-9 * max(E[0], 1e-300)))
    es_patron = all(abs(p[q] - CASO_PATRON[q]) < 1e-12 for q in CASO_PATRON)
    if es_patron:
        c.append(_chk("patrón: régimen", r["regimen"], "sub"))
        c += [_chk(f"patrón: {q}", d[q], v, tol) for q, (v, tol) in ESPERADO_PATRON.items()]
    ok = all(q["ok"] for q in c)
    return {"ok": ok, "regimen": r["regimen"], "resumen": f"{sum(q['ok'] for q in c)}/{len(c)} verificaciones superadas",
            "params": p, "es_caso_patron": es_patron, "checks": c}


def validar_suite():
    """Valida el caso patrón y los otros tres regímenes (b = 0, b = b_c, sobreamortiguado)."""
    salida = {}
    for nombre, (par, regimen) in CASOS_PRUEBA.items():
        v = validar_experimento(par)
        v["checks"].append(_chk(f"{nombre}: régimen esperado", v["regimen"], regimen))
        v["ok"] = all(q["ok"] for q in v["checks"])
        salida[nombre] = v
    return {"ok": all(v["ok"] for v in salida.values()), "casos": salida}


if __name__ == "__main__":
    s = validar_suite()
    for nombre, v in s["casos"].items():
        print(f"[{'OK' if v['ok'] else 'FALLO'}] {nombre:<20} {v['resumen']}")
        for q in v["checks"]:
            if not q["ok"]: print("      ✘", q["nombre"], "obtenido:", q["obtenido"], "esperado:", q["esperado"])
    print("VALIDACIÓN GLOBAL:", "OK ✔" if s["ok"] else "FALLO ✘")