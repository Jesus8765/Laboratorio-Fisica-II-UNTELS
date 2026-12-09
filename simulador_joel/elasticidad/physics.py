"""Tracción axial cuasiestática: SI, sección constante y Hooke lineal."""
from math import isfinite
from .materials import MATERIALS, SOURCE


def number(value, name, positive=False):
    if isinstance(value, bool) or not isinstance(value, (float, int)):
        raise ValueError(f"{name}: se requiere un número real.")
    try:
        value = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValueError(f"{name}: fuera del intervalo numérico.") from exc
    if not isfinite(value) or (value <= 0 if positive else value < 0):
        raise ValueError(f"{name}: debe ser finito y {'positivo' if positive else 'no negativo'}.")
    return value


def resolve_params(params):
    if not isinstance(params, dict):
        raise ValueError("params debe ser un diccionario.")
    allowed = {"material_id", "force_N", "area_m2", "length_m", "young_modulus_Pa", "elastic_limit_Pa"}
    if set(params) - allowed:
        raise ValueError(f"Parámetros desconocidos: {sorted(set(params) - allowed)}")
    mid = params.get("material_id", "steel")
    if not isinstance(mid, str) or mid not in {*MATERIALS, "custom"}:
        raise ValueError("material_id desconocido.")
    result = {"material_id": mid}
    for key in ("force_N", "area_m2", "length_m"):
        if key not in params:
            raise ValueError(f"Falta {key}.")
        result[key] = number(params[key], key, key != "force_N")
    modulus = params.get("young_modulus_Pa")
    if modulus is None:
        if mid == "custom":
            raise ValueError("Material personalizado requiere young_modulus_Pa.")
        modulus = MATERIALS[mid]["young_modulus_Pa"]
        result["modulus_source"] = SOURCE
    else:
        result["modulus_source"] = "Entrada explícita del usuario; prevalece sobre la biblioteca"
    result["young_modulus_Pa"] = number(modulus, "young_modulus_Pa", True)
    limit = params.get("elastic_limit_Pa")
    result["elastic_limit_Pa"] = None if limit is None else number(limit, "elastic_limit_Pa", True)
    return result


def calculate(p):
    """Devuelve una extrapolación matemática y declara su dominio por separado."""
    try:
        stress = p["force_N"] / p["area_m2"]
        strain = stress / p["young_modulus_Pa"]
        elongation = strain * p["length_m"]
        final = p["length_m"] + elongation
        values = (stress, strain, elongation, final)
        if not all(isfinite(v) for v in values):
            raise ValueError("Resultados fuera del intervalo numérico; revisa las escalas.")
        if p["force_N"] > 0 and min(values[:3]) == 0:
            raise ValueError("Subdesbordamiento numérico; revisa las escalas.")
    except (OverflowError, ZeroDivisionError) as exc:
        raise ValueError("Escalas numéricas incompatibles.") from exc
    return dict(stress_Pa=stress, strain=strain, elongation_m=elongation, final_length_m=final)
