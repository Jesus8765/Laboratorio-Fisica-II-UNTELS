"""physics.py · Núcleo físico del módulo «Resortes serie/paralelo interactivos».

Física II 2026-II · Elasticidad.  Sin interfaz: solo funciones puras.
Unidades SI: k [N/m], x [m], F [N], U [J].  x > 0 estiramiento; F_elástica = -k·x.
Modelo ideal:  F = k_eq·x   ·   U = ½·k_eq·x²
"""
from __future__ import annotations

import math

import numpy as np

MAX_RESORTES = 6
EPS = 1e-12
TOL_PCT = 1e-9          # tolerancia (en %) de las verificaciones básicas
TOL_REL = 1e-9          # tolerancia relativa
CONFIGS = ("individual", "series", "parallel")
NOMBRE_CFG = {"series": "En serie", "parallel": "En paralelo", "individual": "Resorte individual"}
SUBS = "₀₁₂₃₄₅₆₇₈₉"


# ───────────────────────────── formato ──────────────────────────────
def nom(base: str, i: int | None = None) -> str:
    """k, 'k₁', 'k₂'…"""
    return base + ("".join(SUBS[int(d)] for d in str(i)) if i else "")


def gn(n: float, sig: int = 4) -> str:
    """Número con `sig` cifras significativas (como :.4g)."""
    if n is None or not math.isfinite(n):
        return "—"
    return f"{float(f'{n:.{sig}g}'):.12g}"


def sgn(n: float, sig: int = 4) -> str:
    return ("+" if n >= 0 else "") + gn(n, sig)


def fmt(n: float, d: int = 4) -> str:
    """Formato de tabla: miles con coma, decimales con punto, mínimo min(3, d)."""
    if n is None or not math.isfinite(n):
        return "—"
    ent, _, dec = f"{n:,.{d}f}".partition(".")
    dec = dec.rstrip("0").ljust(min(3, d), "0")
    return ent + ("." + dec if dec else "")


def exp2(v: float) -> str:
    return f"{v:.2e}" if math.isfinite(v) else "—"


def pc(v: float) -> str:
    return fmt(v, 1) + " %" if math.isfinite(v) else "—"


# ──────────────────────────── validaciones ──────────────────────────
def validar_constantes(ks) -> list[float]:
    if not isinstance(ks, (list, tuple, np.ndarray)) or len(ks) == 0:
        raise ValueError("Debe haber al menos una constante elástica.")
    if len(ks) > MAX_RESORTES:
        raise ValueError(f"El máximo es {MAX_RESORTES} resortes.")
    arr = [float(k) for k in ks]
    if not all(math.isfinite(k) for k in arr):
        raise ValueError("Las constantes elásticas deben ser finitas.")
    if any(k <= 0 for k in arr):
        raise ValueError("Todas las constantes elásticas deben ser mayores que 0 N/m.")
    return arr


def validar_configuracion(cfg: str, n: int) -> None:
    if cfg not in CONFIGS:
        raise ValueError(f"Configuración inválida: {cfg}")
    if cfg == "individual" and n != 1:
        raise ValueError("La configuración 'individual' requiere exactamente 1 resorte.")
    if cfg in ("series", "parallel") and n < 2:
        raise ValueError("La configuración requiere al menos 2 resortes.")


def err_pct(obtenido: float, referencia: float) -> float:
    if abs(referencia) < EPS:
        return 0.0 if abs(obtenido) < EPS else math.nan
    return abs(obtenido - referencia) / abs(referencia) * 100


# ───────────────────────────── modelo ───────────────────────────────
def k_eq(ks, cfg: str) -> float:
    ks = validar_constantes(ks)
    validar_configuracion(cfg, len(ks))
    if cfg == "series":
        return 1 / sum(1 / k for k in ks)
    if cfg == "parallel":
        return sum(ks)
    return ks[0]


def k_eq_numerica(ks, cfg: str) -> float:
    """Segundo camino de cálculo (independiente de la fórmula de k_eq)."""
    ks = validar_constantes(ks)
    if cfg == "series":
        return 1 / math.fsum(1 / k for k in ks)
    if cfg == "parallel":
        return math.fsum(k * 1 for k in ks)
    return ks[0]


def estado_desde_fuerza(ks, cfg: str, F: float) -> dict:
    ks = validar_constantes(ks)
    validar_configuracion(cfg, len(ks))
    if cfg == "series":
        xi = [F / k for k in ks]
        return {"x": sum(xi), "xi": xi, "fi": [F] * len(ks)}
    x = F / k_eq(ks, cfg)
    return {"x": x, "xi": [x] * len(ks), "fi": [k * x for k in ks]}


def estado_desde_deformacion(ks, cfg: str, x: float) -> dict:
    ks = validar_constantes(ks)
    validar_configuracion(cfg, len(ks))
    if cfg == "series":
        F = k_eq(ks, cfg) * x
        return {"F": F, "xi": [F / k for k in ks], "fi": [F] * len(ks)}
    xi = [x] * len(ks)
    fi = [k * v for k, v in zip(ks, xi)]
    return {"F": sum(fi), "xi": xi, "fi": fi}


def check(nombre: str, esperado: float, obtenido: float, unidad: str) -> dict:
    e = err_pct(obtenido, esperado)
    return {"comprobacion": nombre, "esperado": esperado, "obtenido": obtenido,
            "unidad": unidad, "error_pct": e, "ok": math.isfinite(e) and e < TOL_PCT}


def validar_sistema(ks, cfg, x, F, xi, fi, ui) -> list[dict]:
    """Validación del tema: k_eq (serie/paralelo), ley de Hooke y conservación de la energía."""
    ks = validar_constantes(ks)
    keq = k_eq(ks, cfg)
    chk = [check("Ley de Hooke: F_total = k_eq·x", keq * x, F, "N")]
    if cfg == "series":
        chk.append(check("k_eq serie: 1/k_eq = Σ 1/kᵢ (fórmula vs cálculo independiente)", keq, k_eq_numerica(ks, cfg), "N/m"))
    elif cfg == "parallel":
        chk.append(check("k_eq paralelo: k_eq = Σ kᵢ (fórmula vs cálculo independiente)", keq, k_eq_numerica(ks, cfg), "N/m"))
    chk.append(check("Conservación de la energía: U_total = ½·k_eq·x² vs Σ Uᵢ", 0.5 * keq * x * x, sum(ui), "J"))
    return chk


def resolver(config: str, ks, modo: str, entrada: float) -> dict:
    """Estado completo. modo: 'force' | 'deform'."""
    ks = validar_constantes(ks)
    if config == "individual":
        ks = ks[:1]
    validar_configuracion(config, len(ks))
    if modo not in ("force", "deform"):
        raise ValueError("El modo debe ser 'force' o 'deform'.")
    if not math.isfinite(entrada):
        raise ValueError("La fuerza o deformación debe ser un número finito.")
    keq = k_eq(ks, config)
    if modo == "force":
        s = estado_desde_fuerza(ks, config, entrada)
        F, x, xs, fs = entrada, s["x"], s["xi"], s["fi"]
    else:
        s = estado_desde_deformacion(ks, config, entrada)
        F, x, xs, fs = s["F"], entrada, s["xi"], s["fi"]
    us = [0.5 * k * v * v for k, v in zip(ks, xs)]
    sum_u, U = sum(us), 0.5 * keq * x * x
    val = validar_sistema(ks, config, x, F, xs, fs, us)
    return {"config": config, "ks": ks, "keq": keq, "x": x, "F": F, "U": U, "xs": xs,
            "forces": fs, "energies": us, "sumU": sum_u, "diferenciaU": U - sum_u,
            "errU": err_pct(sum_u, U), "validacion": val, "validacionOk": all(c["ok"] for c in val)}


# ─────────────────── comparación serie vs paralelo ──────────────────
def dif_pct(u_a: float, u_b: float) -> float:
    """Diferencia % = (U_A − U_B) / U_B × 100 (cuánto más o menos almacena A respecto de B)."""
    return (u_a - u_b) / u_b * 100 if abs(u_b) > EPS else math.nan


def cerca(a: float, b: float, t: float = TOL_REL) -> bool:
    return abs(a - b) <= t * max(1, abs(b))


def comparar(ks, cond: str, valor: float) -> dict:
    """Serie vs paralelo con los mismos resortes. cond: 'fuerza' | 'deformacion'."""
    ks = validar_constantes(ks)
    if len(ks) < 2:
        raise ValueError("Para comparar se necesitan al menos 2 resortes.")
    filas = []
    for cfg in ("series", "parallel"):
        if cond == "fuerza":
            s = estado_desde_fuerza(ks, cfg, valor)
            x, xi, F = s["x"], s["xi"], valor
        else:
            s = estado_desde_deformacion(ks, cfg, valor)
            F, xi, x = s["F"], s["xi"], valor
        ui = [0.5 * k * v * v for k, v in zip(ks, xi)]
        filas.append({"cfg": cfg, "keq": k_eq(ks, cfg), "F": F, "x": x, "U": sum(ui), "Ui": ui})
    s, p = filas
    if abs(valor) < EPS:
        return {"filas": filas, "texto": "Con valor 0 ambas configuraciones almacenan 0 J.", "dif": math.nan}
    mayor = "serie" if s["U"] > p["U"] else "paralelo"
    dif = dif_pct(p["U"], s["U"])
    razon = max(s["U"], p["U"]) / min(s["U"], p["U"])
    base = (f" Serie: k_eq = {gn(s['keq'])} N/m → {gn(s['U'])} J; paralelo: k_eq = {gn(p['keq'])} N/m"
            f" → {gn(p['U'])} J. Gana {mayor} ({gn(razon)}×). Diferencia % = (U_paralelo − U_serie)/U_serie × 100 = {gn(dif, 5)} %.")
    if cond == "fuerza":
        texto = (f"Misma fuerza (F = {gn(valor)} N): U = F²/(2·k_eq), así que almacena más energía "
                 f"el sistema MENOS rígido." + base)
    else:
        texto = (f"Misma deformación (x = {gn(valor)} m): U = ½·k_eq·x², así que almacena más energía "
                 f"el sistema MÁS rígido." + base)
    return {"filas": filas, "texto": texto, "dif": dif}


# ─────────────────────────────── curvas ────────────────────────────
def curvas(ks, cfg: str, x_total: float, np_: int = 201) -> dict:
    """Curvas F–x, U–x y por resorte, np_ puntos de 0 a x_total."""
    kq = k_eq(ks, cfg)
    k = np.asarray(ks, float)[:, None]
    x = np.linspace(0, x_total, np_)
    F = kq * x
    if cfg == "series":
        Fi = np.tile(F, (len(ks), 1))
        xi = Fi / k
    else:
        xi = np.tile(x, (len(ks), 1))
        Fi = k * x
    return {"x": x, "F": F, "U": 0.5 * kq * x * x, "Fi": Fi, "xi": xi, "Ui": 0.5 * k * xi ** 2}
