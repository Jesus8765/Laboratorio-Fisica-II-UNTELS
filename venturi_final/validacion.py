"""Validacion preliminar del simulador.

Tres contrastes:
  A. Caso de referencia calculado por separado (formula de energia, sin usar
     physics.py).
  B. Metodo inverso: recuperar Q desde dP con la forma de ISO 5167-4 (Cd = 1)
     y banda de la literatura para Cd real.
  C. Orden de convergencia del metodo del trapecio.
"""
import itertools

import numpy as np

from simulation import run_simulation

# Rango de Cd del Venturi clasico (ISO 5167-4 / ASME MFC-3M): fundido y
# soldado 0.984; mecanizado 0.995
CD_MIN, CD_MAX = 0.984, 0.995

CASO_REF = {"D1": 0.100, "D2": 0.050, "Q": 4.0e-3, "rho": 1000.0, "P1": 3.0e5}


def caso_referencia():
    """A. Calculo independiente: areas, velocidades y energia por separado."""
    p = CASO_REF
    A1 = np.pi * p["D1"] ** 2 / 4.0
    A2 = np.pi * p["D2"] ** 2 / 4.0
    v1, v2 = p["Q"] / A1, p["Q"] / A2
    dP = 0.5 * p["rho"] * (v2**2 - v1**2)      # energia: dP = rho (v2^2-v1^2)/2
    esperado = {"v1": v1, "v2": v2, "dP": dP, "P2": p["P1"] - dP,
                "h": dP / (p["rho"] * 9.81)}
    r = run_simulation(p)
    filas = []
    for k, e in esperado.items():
        filas.append((k, e, r[k], abs(r[k] - e) / e * 100.0))
    return filas


def metodo_inverso():
    """B1. Q = A2 sqrt(2 dP / (rho (1 - beta^4))) (Cd = 1) debe devolver Q."""
    peor = 0.0
    for D1, razon, Q in itertools.product(
            (0.03, 0.05, 0.10), (0.3, 0.5, 0.8), (5e-4, 2e-3, 5e-3)):
        r = run_simulation({"D1": D1, "D2": razon * D1, "Q": Q,
                            "rho": 1000.0, "P1": 5.0e5})
        A2 = np.pi * (razon * D1) ** 2 / 4.0
        Q_rec = A2 * np.sqrt(2.0 * r["dP"] / (1000.0 * (1.0 - razon**4)))
        peor = max(peor, abs(Q_rec - Q) / Q)
    return peor


def banda_literatura():
    """B2. dP real = dP ideal / Cd^2 para Cd entre 0.984 y 0.995 (en %)."""
    return ((1.0 / CD_MAX**2 - 1.0) * 100.0, (1.0 / CD_MIN**2 - 1.0) * 100.0)


def convergencia(caso=None, Ns=(10, 20, 40, 80, 160)):
    """C. Error en dP frente a N y orden observado p = log2(e_N / e_2N)."""
    caso = caso or {"D1": 0.05, "D2": 0.025, "Q": 2.0e-3, "rho": 1000.0,
                    "P1": 2.0e5}
    e = [run_simulation({**caso, "N": N})["error_dP_pct"] for N in Ns]
    orden = [np.log2(e[i] / e[i + 1]) for i in range(len(e) - 1)]
    return list(Ns), e, orden


def main():
    print("A. Caso de referencia (D1 100 mm, D2 50 mm, Q 4 L/s, P1 300 kPa)")
    print("   variable   esperado       simulador      dif. (%)")
    for k, e, o, d in caso_referencia():
        print(f"   {k:8s} {e:12.5f} {o:14.5f} {d:12.2e}")
    print(f"\nB1. Metodo inverso (27 combinaciones): error max. en Q = "
          f"{metodo_inverso():.1e}")
    lo, hi = banda_literatura()
    print(f"B2. Banda de la literatura: dP real supera al ideal entre "
          f"{lo:.2f} % y {hi:.2f} %")
    Ns, e, orden = convergencia()
    print("\nC. Convergencia del trapecio (caso patron)")
    print("      N   error dP (%)   orden p")
    for i, N in enumerate(Ns):
        p = "-" if i == 0 else f"{orden[i - 1]:.3f}"
        print(f"   {N:4d}   {e[i]:12.6f}   {p:>7}")


if __name__ == "__main__":
    main()
