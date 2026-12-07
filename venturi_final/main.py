"""Ejecucion por consola: caso patron, pruebas y convergencia."""
from simulation import run_simulation

CASO_PATRON = {"D1": 0.050, "D2": 0.025, "Q": 2.0e-3, "rho": 1000.0,
               "P1": 2.0e5}


def mostrar(r):
    if r["advertencia"]:
        print("  ADVERTENCIA:", r["advertencia"])
    if not r["valido"]:
        return
    print(f"  v1 = {r['v1']:.4f} m/s      v2 = {r['v2']:.4f} m/s")
    print(f"  dP = {r['dP']:.2f} Pa      P2 = {r['P2']:.2f} Pa")
    print(f"  h  = {r['h']:.4f} m        D2/D1 = {r['razon_D']:.2f}")
    print(f"  Re = {r['Re']:.0f}")
    print(f"  margen P2 - Pv = {r['margen_Pv'] / 1000:.3f} kPa   "
          f"Q de cavitacion = {r['Q_cav'] * 1000:.2f} L/s")
    print(f"  dP numerica = {r['dP_num']:.2f} Pa")
    print(f"  error en dP = {r['error_dP_pct']:.4f} %")
    print(f"  error maximo del perfil = {r['error_max_perfil_pct']:.4f} %")


def main():
    print("VENTURI INTERACTIVO")
    print("\nCaso patron (N = 100)")
    mostrar(run_simulation(CASO_PATRON))

    print("\nPrueba de convergencia (caso patron)")
    print("     N    error en dP (%)    razon")
    anterior = None
    for N in (10, 20, 40, 80, 160):
        e = run_simulation({**CASO_PATRON, "N": N})["error_dP_pct"]
        razon = "-" if anterior is None else f"{anterior / e:.2f}"
        print(f"  {N:4d}    {e:15.6f}    {razon:>5}")
        anterior = e

    pruebas = [
        ("Caudal doble", {"Q": 4.0e-3}),
        ("Razon D2/D1 = 0.8", {"D2": 0.040}),
        ("Presion en garganta no fisica",
         {"D1": 0.030, "D2": 0.009, "Q": 5.0e-3, "P1": 1.0e5}),
        ("Dato invalido (D2 > D1)", {"D2": 0.060}),
    ]
    for nombre, cambios in pruebas:
        print(f"\nPrueba: {nombre}")
        try:
            mostrar(run_simulation({**CASO_PATRON, **cambios}))
        except ValueError as error:
            print("  ERROR:", error)


if __name__ == "__main__":
    main()
