"""
physics.py  -  Núcleo físico-matemático del simulador de viga elástica.

Contiene SOLO la física (sin interfaz): momento de inercia, momento flector,
deflexión analítica y numérica, y magnitudes derivadas.

Convenciones:
  - Unidades del Sistema Internacional (m, N, Pa).
  - x se mide desde el extremo izquierdo de la viga (0 <= x <= L).
  - La deflexión delta(x) es POSITIVA HACIA ABAJO.
  - M(x) es positivo cuando tracciona la fibra inferior (convención "sagging").
  - Ecuación gobernante: E*I*delta'' = -M(x)

Apoyos admitidos:  "cantilever" (voladizo)  y  "simply_supported" (simplemente apoyada).
"""
import numpy as np

# Biblioteca inicial de materiales: módulo de elasticidad E [Pa].
# Valores APROXIMADOS de referencia; se reemplazarán por una fuente citada.
MATERIALES = {
    "Acero estructural": 200e9,
    "Aluminio": 70e9,
    "Madera (referencial)": 10e9,
}

APOYOS = ("cantilever", "simply_supported")


# ----------------------------------------------------------------------------
# Propiedades de la sección rectangular
# ----------------------------------------------------------------------------
def momento_inercia(b, h):
    """Momento de inercia de la sección rectangular: I = b*h^3/12  [m^4]."""
    return b * h**3 / 12.0


def modulo_seccion(b, h):
    """Módulo de sección de la sección rectangular: S = b*h^2/6  [m^3]."""
    return b * h**2 / 6.0


# ----------------------------------------------------------------------------
# Momento flector
# ----------------------------------------------------------------------------
def momento_flector(x, apoyo, F, a, L):
    """Momento flector M(x) [N*m] para una carga puntual F en x = a."""
    x = np.asarray(x, dtype=float)
    if apoyo == "cantilever":
        # Empotrado en x = 0: M = -F*(a - x) hasta la carga y 0 después.
        return np.where(x <= a, -F * (a - x), 0.0)
    if apoyo == "simply_supported":
        bp = L - a  # distancia de la carga al apoyo derecho
        return np.where(x <= a, F * bp * x / L, F * a * (L - x) / L)
    raise ValueError(f"Apoyo no válido: {apoyo!r}")


def momento_maximo(apoyo, F, a, L):
    """Valor absoluto del momento flector máximo [N*m]."""
    if apoyo == "cantilever":
        return F * a
    if apoyo == "simply_supported":
        return F * a * (L - a) / L
    raise ValueError(f"Apoyo no válido: {apoyo!r}")


# ----------------------------------------------------------------------------
# Deflexión: solución analítica
# ----------------------------------------------------------------------------
def deflexion_analitica(x, apoyo, F, a, L, E, I):
    """Deflexión delta(x) [m] (positiva hacia abajo), solución de forma cerrada."""
    x = np.asarray(x, dtype=float)
    EI = E * I
    if apoyo == "cantilever":
        izq = F * x**2 * (3 * a - x) / (6 * EI)          # 0 <= x <= a
        der = F * a**2 * (3 * x - a) / (6 * EI)          # a <= x <= L
        return np.where(x <= a, izq, der)
    if apoyo == "simply_supported":
        bp = L - a
        izq = F * bp * x * (L**2 - bp**2 - x**2) / (6 * EI * L)              # 0 <= x <= a
        der = F * a * (L - x) * (2 * L * x - x**2 - a**2) / (6 * EI * L)    # a <= x <= L
        return np.where(x <= a, izq, der)
    raise ValueError(f"Apoyo no válido: {apoyo!r}")


def flecha_maxima_cerrada(apoyo, F, a, L, E, I):
    """Flecha máxima por fórmula cerrada (sirve como comprobación independiente)."""
    EI = E * I
    if apoyo == "cantilever":
        return F * a**2 * (3 * L - a) / (6 * EI)
    if apoyo == "simply_supported":
        # El máximo está en el tramo más largo; si a < L-a se intercambian a y b'.
        c = min(a, L - a)           # distancia de la carga al apoyo más cercano
        return F * c * (L**2 - c**2) ** 1.5 / (9 * np.sqrt(3) * EI * L)
    raise ValueError(f"Apoyo no válido: {apoyo!r}")


# ----------------------------------------------------------------------------
# Deflexión: solución numérica (doble integración con regla del trapecio)
# ----------------------------------------------------------------------------
def _integral_acumulada(y, x):
    """Integral acumulada por la regla del trapecio; el primer valor es 0."""
    out = np.zeros_like(y, dtype=float)
    out[1:] = np.cumsum(0.5 * (y[1:] + y[:-1]) * np.diff(x))
    return out


def deflexion_numerica(x, apoyo, F, a, L, E, I):
    """
    Integra dos veces  delta'' = -M(x)/(E*I)  con la regla del trapecio.
      - Voladizo:  delta(0) = 0 y delta'(0) = 0.
      - Simplemente apoyada: delta(0) = 0 y delta(L) = 0
        (el giro inicial se ajusta para cumplir delta(L) = 0).
    """
    x = np.asarray(x, dtype=float)
    curvatura = -momento_flector(x, apoyo, F, a, L) / (E * I)
    return _doble_integral(curvatura, x, apoyo, L)


def _doble_integral(curvatura, x, apoyo, L):
    """Integra dos veces la curvatura (trapecio) e impone las condiciones de borde del apoyo."""
    giro = _integral_acumulada(curvatura, x)                # delta'(x) con delta'(0)=0
    delta = _integral_acumulada(giro, x)                    # delta(x) con delta(0)=0
    if apoyo == "simply_supported":
        delta = delta - (x / L) * delta[-1]                 # impone delta(L) = 0
    return delta


# ----------------------------------------------------------------------------
# Deflexión por cortante (corrección tipo Timoshenko, v2)
# ----------------------------------------------------------------------------
def modulo_cortante(E, nu):
    """Módulo de corte G = E / (2*(1 + nu))  [Pa]."""
    return E / (2.0 * (1.0 + nu))


def deflexion_cortante(x, apoyo, F, a, L, G, A, kappa=5.0 / 6.0):
    """
    Deflexión adicional por deformación de cortante, delta_s(x) [m]:
        d(delta_s)/dx = V(x) / (kappa * G * A)
    kappa es el factor de corte de la sección (5/6 es el valor habitual para
    secciones rectangulares; 2/3 corresponde a la solución exacta del artículo
    de referencia usado en la validación).
    """
    x = np.asarray(x, dtype=float)
    k_ga = kappa * G * A
    if apoyo == "cantilever":
        return np.where(x <= a, F * x / k_ga, F * a / k_ga)
    if apoyo == "simply_supported":
        bp = L - a
        return np.where(x <= a, F * bp * x / (k_ga * L), F * a * (L - x) / (k_ga * L))
    raise ValueError(f"Apoyo no válido: {apoyo!r}")


# ----------------------------------------------------------------------------
# Carga distribuida uniforme w [N/m] sobre toda la viga (v3)
# ----------------------------------------------------------------------------
def momento_uniforme(x, apoyo, w, L):
    """Momento flector M(x) [N*m] para carga uniforme w sobre toda la luz (mismo convenio de signos)."""
    x = np.asarray(x, dtype=float)
    if apoyo == "cantilever":
        return -w * (L - x) ** 2 / 2.0              # empotrado en x = 0 (tracciona la fibra superior)
    if apoyo == "simply_supported":
        return w * x * (L - x) / 2.0
    raise ValueError(f"Apoyo no válido: {apoyo!r}")


def momento_maximo_uniforme(apoyo, w, L):
    """Valor absoluto del momento máximo con carga uniforme [N*m]."""
    if apoyo == "cantilever":
        return w * L**2 / 2.0
    if apoyo == "simply_supported":
        return w * L**2 / 8.0
    raise ValueError(f"Apoyo no válido: {apoyo!r}")


def deflexion_uniforme(x, apoyo, w, L, E, I):
    """Deflexión delta(x) [m] (positiva hacia abajo) con carga uniforme, forma cerrada."""
    x = np.asarray(x, dtype=float)
    EI = E * I
    if apoyo == "cantilever":
        return w * x**2 * (6 * L**2 - 4 * L * x + x**2) / (24 * EI)
    if apoyo == "simply_supported":
        return w * x * (L**3 - 2 * L * x**2 + x**3) / (24 * EI)
    raise ValueError(f"Apoyo no válido: {apoyo!r}")


def flecha_maxima_uniforme(apoyo, w, L, E, I):
    """Flecha máxima con carga uniforme: w L^4/(8EI) en voladizo; 5 w L^4/(384 EI) apoyada."""
    EI = E * I
    return w * L**4 / (8 * EI) if apoyo == "cantilever" else 5 * w * L**4 / (384 * EI)


def deflexion_cortante_uniforme(x, apoyo, w, L, G, A, kappa=5.0 / 6.0):
    """Deflexión por cortante con carga uniforme: d(delta_s)/dx = V(x)/(kappa*G*A)."""
    x = np.asarray(x, dtype=float)
    k_ga = kappa * G * A
    if apoyo == "cantilever":
        return w * (L * x - x**2 / 2.0) / k_ga
    if apoyo == "simply_supported":
        return w * x * (L - x) / (2.0 * k_ga)
    raise ValueError(f"Apoyo no válido: {apoyo!r}")


# ----------------------------------------------------------------------------
# Estabilidad lateral (pandeo lateral-torsional) de la sección rectangular (v3)
# ----------------------------------------------------------------------------
COEF_VOLADIZO_EXTREMO = 4.013     # Pcr = 4,013 sqrt(E Iy G J) / L^2   (Timoshenko y Gere; verificar)
COEF_APOYADA_CENTRO = 16.94       # Pcr = 16,94 sqrt(E Iy G J) / L^2   (Timoshenko y Gere; verificar)


def constante_torsion(b, h):
    """Constante de torsión de Saint-Venant de la sección rectangular (aprox. de Roark/Young):
    J = c*t^3*(1/3 - 0,21*(t/c)*(1 - t^4/(12 c^4))), con c = lado mayor y t = lado menor."""
    c, t = max(b, h), min(b, h)
    return c * t**3 * (1.0 / 3.0 - 0.21 * (t / c) * (1.0 - t**4 / (12.0 * c**4)))


def carga_critica_lateral(apoyo, carga, F, a, L, b, h, E, nu):
    """
    Estima el factor de seguridad frente al pandeo lateral-torsional: lambda = (carga crítica)/(carga aplicada).
    Supone sección esbelta (h > b), carga aplicada en el centroide y sin arriostramiento lateral.
      - Voladizo con carga puntual: Pcr = 4,013 sqrt(E Iy G J)/a^2 (se usa la luz cargada a).
      - Apoyada con carga puntual en el centro: Pcr = 16,94 sqrt(E Iy G J)/L^2.
      - Otros casos: se usa el momento crítico de momento uniforme (pi/L) sqrt(E Iy G J), que es conservador
        para apoyada; para voladizo con carga uniforme no se calcula.
    Devuelve None si no aplica (b >= h o caso no cubierto).
    """
    if b >= h:
        return None
    G = modulo_cortante(E, nu)
    base = np.sqrt(E * (h * b**3 / 12.0) * G * constante_torsion(b, h))
    if carga == "point" and apoyo == "cantilever":
        return COEF_VOLADIZO_EXTREMO * base / a**2 / F
    if carga == "point" and apoyo == "simply_supported":
        if abs(a - L / 2.0) < 1e-9 * L:
            return COEF_APOYADA_CENTRO * base / L**2 / F
        return (np.pi * base / L) / momento_maximo(apoyo, F, a, L)
    if carga == "uniform" and apoyo == "simply_supported":
        return (np.pi * base / L) / momento_maximo_uniforme(apoyo, F / L, L)
    return None


# ----------------------------------------------------------------------------
# Magnitudes derivadas
# ----------------------------------------------------------------------------
def esfuerzo_maximo(apoyo, F, a, L, b, h):
    """Esfuerzo normal máximo por flexión: sigma_max = M_max / S  [Pa]."""
    return momento_maximo(apoyo, F, a, L) / modulo_seccion(b, h)


def energia_deformacion(F, delta_en_carga):
    """Energía elástica almacenada: U = 1/2 * F * delta(a)  [J].
    delta(a) es la deflexión en el PUNTO DE APLICACIÓN de la carga."""
    return 0.5 * F * delta_en_carga


def error_porcentual(valor_numerico, valor_referencia):
    """Error porcentual respecto de la referencia analítica."""
    return abs(valor_numerico - valor_referencia) / abs(valor_referencia) * 100.0
