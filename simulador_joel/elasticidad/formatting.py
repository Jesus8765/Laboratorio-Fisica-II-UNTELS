"""Formato numérico compartido por las métricas y la animación."""
from decimal import Decimal


def format_strain(value, precision=6):
    """Decimal legible; potencias explícitas para valores extremos."""
    if value == 0:
        return "0"
    if 1e-8 <= abs(value) < 1e6:
        return format(Decimal(f"{value:.{precision}g}"), "f").replace(".", ",")
    mantissa, exponent = f"{value:.{precision-1}e}".split("e")
    mantissa = mantissa.rstrip("0").rstrip(".").replace(".", ",")
    superscript = str(int(exponent)).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))
    return f"{mantissa} × 10{superscript}"
