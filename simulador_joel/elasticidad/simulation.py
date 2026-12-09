"""Contrato serializable sin dependencias de interfaz ni escritura implícita."""
from datetime import datetime, timezone
from uuid import uuid4
from .physics import resolve_params, calculate

VERSION = "0.3.0"
AUTHOR = "Joel Gerardo Campos Ochoa"
UNITS = {"force_N": "N", "area_m2": "m²", "length_m": "m", "young_modulus_Pa": "Pa",
         "elastic_limit_Pa": "Pa", "stress_Pa": "Pa", "strain": "1", "elongation_m": "m", "final_length_m": "m"}


def compare(value, reference):
    error = abs(value - reference)
    percent = None if reference == 0 else error / abs(reference) * 100
    return {"calculated": value, "reference": reference, "absolute_error": error, "percent_error": percent,
            "passed": error <= max(1e-15, abs(reference) * 1e-10)}


def run_simulation(params):
    p = resolve_params(params)
    r = calculate(p)
    warnings = []
    limit = p["elastic_limit_Pa"]
    if limit is None:
        warnings.append("Sin límite elástico documentado: no se certifica el rango del material.")
    elif r["stress_Pa"] > limit:
        warnings.append("Se supera el límite indicado: extrapolación de Hooke, no predicción de plasticidad ni rotura.")
    if r["strain"] > 0.01:
        warnings.append("Deformación superior al 1 %: fuera del umbral didáctico de pequeñas deformaciones.")
    domain = "outside" if r["strain"] > 0.01 or (limit is not None and r["stress_Pa"] > limit) else ("within_criteria" if limit is not None else "unconfirmed")
    # Agrupar cocientes evita desbordar el producto A*E o F*L.
    reference = (p["force_N"] / p["young_modulus_Pa"]) * (p["length_m"] / p["area_m2"])
    from math import isfinite
    if not isfinite(reference):
        raise ValueError("Referencia fuera del intervalo numérico; revisa las escalas.")
    curve = [{"strain": r["strain"] * i / 40, "stress_Pa": r["stress_Pa"] * i / 40} for i in range(41)]
    return {"schema_version": 1, "module": "G1.esfuerzo_deformacion", "author": AUTHOR, "version": VERSION,
            "run_id": str(uuid4()), "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "params": p, "units": dict(UNITS), "results": r, "curve": curve, "domain": domain,
            "validation": {"kind": "internal_consistency", "elongation_m": compare(r["elongation_m"], reference)},
            "warnings": warnings}


def run_sweep(params, forces_N, areas_m2):
    """Producto cartesiano de cargas y áreas; máximo 5000 casos."""
    forces, areas = list(forces_N), list(areas_m2)
    if not forces or not areas or len(forces) * len(areas) > 5000:
        raise ValueError("El barrido requiere entre 1 y 5000 casos.")
    return [run_simulation({**params, "force_N": f, "area_m2": a}) for a in areas for f in forces]


def compare_materials(params, material_ids):
    """Misma carga y geometría; cada material utiliza su E nominal de biblioteca."""
    from .materials import MATERIALS
    ids = list(material_ids)
    if not ids or len(ids) != len(set(ids)) or any(mid not in MATERIALS for mid in ids):
        raise ValueError("Selecciona materiales distintos de la biblioteca.")
    # Un E editado o un límite de una muestra no se transfieren a otro material.
    base = {key: params[key] for key in ('force_N', 'area_m2', 'length_m')}
    return [run_simulation(base | {'material_id': mid}) for mid in ids]


def validate_experiment():
    """Caso patrón analítico fijo: independiente de los controles de la UI."""
    result = run_simulation(dict(material_id="steel", force_N=1000, area_m2=1e-4,
                                 length_m=1, young_modulus_Pa=2e11))
    expected = dict(stress_Pa=1e7, strain=5e-5, elongation_m=5e-5, final_length_m=1.00005)
    checks = {k: compare(result["results"][k], v) for k, v in expected.items()}
    return {"kind": "analytical_benchmark", "passed": all(v["passed"] for v in checks.values()),
            "checks": checks, "params": result["params"],
            "note": "Verificación analítica; no constituye validación con mediciones experimentales."}


def sensitivity(result):
    """Derivadas locales a L0 y E constantes; válidas dentro del modelo."""
    p, r = result["params"], result["results"]
    return {"dstrain_dforce_per_N": 1 / p["area_m2"] / p["young_modulus_Pa"],
            "delongation_dforce_m_per_N": p["length_m"] / p["area_m2"] / p["young_modulus_Pa"],
            "dstrain_darea_per_m2": -r["strain"] / p["area_m2"],
            "delongation_darea_per_m": -r["elongation_m"] / p["area_m2"]}


def regression(results):
    """Ajuste σ = pendiente*ε + intercepto, solo dentro de criterios conocidos."""
    points = [(r["results"]["strain"], r["results"]["stress_Pa"]) for r in results if r["domain"] != "outside"]
    if len(points) < 2:
        return None
    n = len(points)
    xm, ym = sum(x for x, y in points) / n, sum(y for x, y in points) / n
    xx = sum((x - xm)**2 for x, y in points)
    if xx == 0:
        return None
    slope = sum((x - xm)*(y - ym) for x, y in points) / xx
    intercept = ym - slope*xm
    residual = sum((y - slope*x - intercept)**2 for x, y in points)
    total = sum((y - ym)**2 for x, y in points)
    return {"slope_Pa": slope, "intercept_Pa": intercept, "r_squared": 1-residual/total if total else None,
            "n": n, "note": "Datos sintéticos de Hooke: el ajuste recupera E impuesto, no lo mide."}
