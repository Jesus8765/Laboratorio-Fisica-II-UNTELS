"""Validación preliminar reproducible frente a referencias analíticas publicadas."""
from datetime import datetime, timezone
from math import isfinite
from .simulation import VERSION, AUTHOR, run_simulation, validate_experiment

SOURCE = "https://openstax.org/books/university-physics-volume-1/pages/12-3-stress-strain-and-elastic-modulus"


def compare_reference(value, reference, absolute_tolerance, unit):
    """Diferencia respecto del valor publicado; cero no tiene error relativo."""
    if not all(isfinite(x) for x in (value, reference, absolute_tolerance)) or absolute_tolerance < 0:
        raise ValueError("La comparación requiere valores finitos y tolerancia no negativa.")
    error = abs(value - reference)
    return dict(calculated=value, reference=reference, absolute_error=error,
                percent_difference=None if reference == 0 else error / abs(reference) * 100,
                absolute_tolerance=absolute_tolerance, unit=unit,
                passed=error <= absolute_tolerance)


def validate_module():
    """Caso patrón exacto y ejemplo 12.8 de OpenStax con redondeo explícito."""
    analytical = validate_experiment()
    mass_kg, gravity_m_s2 = 550.0, 9.8
    case = run_simulation(dict(material_id="steel", force_N=mass_kg * gravity_m_s2,
                              area_m2=0.30 * 1e-4, length_m=2.0, young_modulus_Pa=2e11))
    # El texto publica 1.8e8 Pa y 1.8e-3 m, ambos con dos cifras significativas.
    # Se acepta media unidad del último dígito publicado (criterio adoptado aquí).
    checks = {
        "stress_Pa": compare_reference(case["results"]["stress_Pa"], 1.8e8, 5e6, "Pa"),
        "elongation_m": compare_reference(case["results"]["elongation_m"], 1.8e-3, 5e-5, "m"),
    }
    literature = dict(kind="published_analytical_example", passed=all(c["passed"] for c in checks.values()),
                      source=dict(authors="Ling, Sanny y Moebs", year=2016, publisher="OpenStax",
                                  example="12.8 Stretching a Rod", url=SOURCE),
                      inputs=dict(mass_kg=mass_kg, gravity_m_s2=gravity_m_s2, area_cm2=0.30),
                      params=case["params"], results=case["results"], checks=checks,
                      criterion="Diferencia absoluta <= media unidad del último dígito publicado.",
                      assumptions="Se desprecia el peso de la barra, como en el ejemplo publicado.",
                      note="La diferencia porcentual se debe al redondeo de la referencia; no es error experimental.")
    return dict(kind="preliminary_validation", version=VERSION, author=AUTHOR,
                timestamp_utc=datetime.now(timezone.utc).isoformat(),
                passed=analytical["passed"] and literature["passed"],
                analytical=analytical, literature=literature,
                scope="Comprobación analítica y cotejo con un ejemplo teórico publicado. Sin mediciones físicas.")
