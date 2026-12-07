"""Pruebas del simulador: consistencia fisica (p01-p14), cavitacion,
validacion e interfaz (p15-p22) y experimentacion (p23-p28)."""
import itertools

import numpy as np

import physics as ph
from main import CASO_PATRON as BASE
from simulation import run_simulation


def correr(**cambios):
    return run_simulation({**BASE, **cambios})


def p01_caso_patron():
    r = correr()
    esperado = {"v1": 1.02, "v2": 4.07, "dP": 7780, "P2": 192200,
                "h": 0.79, "Re": 51000}
    dif = max(abs(r[k] - v) / v for k, v in esperado.items()) * 100
    return dif < 0.5, f"dif. max. {dif:.3f} %"


def p02_continuidad():
    p = correr()["perfil"]
    Q = p["v"] * np.pi * p["D"] ** 2 / 4
    dif = np.max(np.abs(Q - BASE["Q"])) / BASE["Q"]
    return dif < 1e-10, f"desv. max. {dif:.1e}"


def p03_energia():
    p = correr()["perfil"]
    E = p["P_analitica"] + 0.5 * BASE["rho"] * p["v"] ** 2
    dif = np.ptp(E) / E[0]
    return dif < 1e-10, f"variacion {dif:.1e}"


def p04_garganta():
    p = correr()["perfil"]
    g = (p["x"] >= 0.20 - 1e-9) & (p["x"] <= 0.25 + 1e-9)
    ok = (np.isclose(p["v"][g].min(), p["v"].max())
          and np.isclose(p["P_numerica"][g].max(), p["P_numerica"].min()))
    return ok, f"v max. {p['v'].max():.3f} m/s en la garganta"


def p05_recuperacion():
    p = correr()["perfil"]
    dif = abs(p["P_numerica"][-1] - BASE["P1"])
    return dif < 1e-3, f"|P(L) - P1| = {dif:.1e} Pa"


def p06_caudal():
    razon = correr(Q=2 * BASE["Q"])["dP"] / correr()["dP"]
    return np.isclose(razon, 4.0), f"razon de dP = {razon:.4f}"


def p07_densidad():
    a, b = correr(), correr(rho=1200.0)
    r_dP, r_h = b["dP"] / a["dP"], b["h"] / a["h"]
    ok = np.isclose(r_dP, 1.2) and np.isclose(r_h, 1.0)
    return ok, f"razon dP = {r_dP:.4f}; razon h = {r_h:.4f}"


def p08_presion_entrada():
    a, b = correr(), correr(P1=4.0e5)
    dif = abs(b["dP"] - a["dP"])
    ok = dif < 1e-9 and np.isclose(b["P2"] - a["P2"], 2.0e5)
    return ok, f"cambio en dP = {dif:.1e} Pa"


def p09_monotonia():
    dP = [correr(D2=r * BASE["D1"])["dP"] for r in np.linspace(0.3, 0.8, 26)]
    ok = bool(np.all(np.diff(dP) < 0))
    return ok, f"de {dP[0]:.0f} a {dP[-1]:.0f} Pa"


def p10_sin_estrechamiento():
    r = correr(D2=0.9999 * BASE["D1"])
    coef = r["dP"] / (0.5 * BASE["rho"] * r["v1"] ** 2)
    return coef < 0.001, f"dP / (0.5 rho v1^2) = {coef:.5f}"


def p11_manometro():
    r = correr()
    dif = abs(BASE["rho"] * ph.G * r["h"] - r["dP"])
    return dif < 1e-6, f"|rho g h - dP| = {dif:.1e} Pa"


def p12_error_numerico():
    peor = 0.0
    for D1, razon, Q in itertools.product(
            (0.03, 0.05, 0.10), np.linspace(0.3, 0.8, 11),
            (5e-4, 2e-3, 5e-3)):
        r = correr(D1=D1, D2=razon * D1, Q=Q)
        peor = max(peor, r["error_dP_pct"], r["error_max_perfil_pct"])
    return peor < 0.1, f"error max. {peor:.4f} %"


def p13_cavitacion():
    r = correr(D2=0.3 * BASE["D1"], Q=5.0e-3)
    return not r["valido"], f"P2 = {r['P2'] / 1000:.1f} kPa, no valido"


def p14_datos_invalidos():
    casos = ({"D2": 0.06}, {"D2": 0.05}, {"D1": 0}, {"Q": -1e-3},
             {"rho": 0}, {"P1": float("nan")}, {"N": 0})
    rechazados = 0
    for cambios in casos:
        try:
            correr(**cambios)
        except ValueError:
            rechazados += 1
    return rechazados == len(casos), f"{rechazados} de {len(casos)} rechazados"


def p15_umbral_cavitacion():
    """El estado cambia justo en el caudal de cavitacion calculado."""
    D1, D2 = BASE["D1"], BASE["D2"]
    Qc = ph.caudal_cavitacion(D1, D2, BASE["rho"], BASE["P1"])
    abajo = correr(Q=0.999 * Qc)["estado"]
    arriba = correr(Q=1.001 * Qc)["estado"]
    P2c = correr(Q=Qc)["P2"]
    ok = abajo == "ok" and arriba == "cavitacion" and abs(P2c - ph.PV_AGUA) < 1e-6
    return ok, f"Qc = {Qc * 1000:.3f} L/s; P2(Qc) - Pv = {P2c - ph.PV_AGUA:.1e} Pa"


def p16_tres_estados():
    est = (correr()["estado"], correr(D2=0.015, Q=3.0e-3, P1=1.45e5)["estado"],
           correr(D2=0.015, Q=5.0e-3)["estado"])
    return est == ("ok", "cavitacion", "no_valido"), " / ".join(est)


def p17_caso_referencia():
    from validacion import caso_referencia
    dif = max(f[3] for f in caso_referencia())
    return dif < 1e-9, f"dif. max. {dif:.1e} %"


def p18_metodo_inverso():
    from validacion import metodo_inverso
    e = metodo_inverso()
    return e < 1e-12, f"error max. en Q = {e:.1e}"


def p19_orden_convergencia():
    from validacion import convergencia
    _, _, orden = convergencia()
    ok = all(abs(o - 2.0) < 0.05 for o in orden)
    return ok, f"orden observado {orden[0]:.3f} a {orden[-1]:.3f}"


def p20_csv():
    import csv
    import tempfile
    from pathlib import Path

    import matplotlib
    matplotlib.use("Agg")
    import ui
    r = correr()
    with tempfile.TemporaryDirectory() as tmp:
        ui.exportar_csv(BASE, r, tmp)
        ui.exportar_csv(BASE, r, tmp)
        filas = list(csv.DictReader(open(Path(tmp) / "corridas.csv",
                                         encoding="utf-8")))
        perfiles = list(Path(tmp).glob("perfil_*.csv"))
        n = len(open(perfiles[0], encoding="utf-8").read().splitlines()) - 1
    ok = len(filas) == 2 and len(perfiles) == 2 and n == 501
    ok = ok and filas[0]["estado"] == "ok"
    return ok, f"{len(filas)} filas; perfil de {n} puntos"


def p21_interfaz_extremos():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import ui
    app = ui.Interfaz()
    app._lote = True
    n = 0
    for valores in itertools.product(*[(c[1], c[2]) for c in
                                       ui.CONTROLES.values()]):
        for nombre, v in zip(ui.CONTROLES, valores):
            app.sliders[nombre].set_val(v)
        app._lote = False
        app.actualizar()
        app._lote = True
        n += 1
    app._lote = False
    plt.close(app.fig)
    return n == 32, f"{n} combinaciones sin error"


def p22_casos_y_cursor():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import ui
    app = ui.Interfaz()
    estados = []
    for clave in ("patron", "cavitacion", "no_valido"):
        app.cargar_caso(clave)
        estados.append(app.r["estado"])

    class Ev:
        pass
    ev = Ev()
    ev.inaxes, ev.xdata = app.ax_d, 0.22
    app.al_mover(ev)
    lectura = app.lectura.get_text()
    plt.close(app.fig)
    ok = estados == ["ok", "cavitacion", "no_valido"] and "v = " in lectura
    return ok, " / ".join(estados) + "; cursor OK"


def p23_base_factorial():
    import experimentos as ex
    base = ex.base_factorial()
    n_esperado = 1
    for niveles in ex.NIVELES.values():
        n_esperado *= len(niveles)
    estados = {f["estado"] for f in base}
    ok = (len(base) == n_esperado == 1728
          and estados <= {"ok", "cavitacion", "no_valido"})
    return ok, f"{len(base)} corridas; estados {sorted(estados)}"


def p24_error_base():
    import experimentos as ex
    base = ex.base_factorial()
    peor = max(max(f["error_dP_pct"], f["error_perfil_pct"]) for f in base)
    return peor < 0.1, f"error max. {peor:.4f} % en {len(base)} corridas"


def p25_colapso_adimensional():
    import experimentos as ex
    base = ex.base_factorial()
    dif = max(abs(f["coef_dP"] - (f["razon"] ** -4 - 1.0))
              / (f["razon"] ** -4 - 1.0) for f in base)
    return dif < 1e-9, f"dif. max. {dif:.1e}"


def p26_leyes_de_escala():
    import experimentos as ex
    esc = ex.escenarios()
    f = [x for x in esc["E1"] if x["razon"] == 0.5]
    pendiente = np.polyfit(np.log([x["Q_Ls"] for x in f]),
                           np.log([x["dP_Pa"] for x in f]), 1)[0]
    h = [x["h_m"] for x in esc["E4"]]
    dP5 = [x["dP_Pa"] for x in esc["E5"]]
    ok = (abs(pendiente - 2.0) < 1e-9 and np.ptp(h) / h[0] < 1e-9
          and np.ptp(dP5) / dP5[0] < 1e-9)
    return ok, f"pendiente {pendiente:.6f}; h y dP(P1) constantes"


def p27_csv_experimentos():
    import csv
    import tempfile
    from pathlib import Path

    import experimentos as ex
    with tempfile.TemporaryDirectory() as tmp:
        ex.guardar_csv(Path(tmp) / "b.csv", ex.escenarios()["E1"])
        filas = list(csv.DictReader(open(Path(tmp) / "b.csv",
                                         encoding="utf-8")))
    ok = len(filas) == 60 and set(filas[0]) == set(ex.CAMPOS)
    return ok, f"{len(filas)} filas; {len(filas[0])} columnas"


def p28_particulas_y_comparacion():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import ui
    app = ui.Interfaz()
    app.cargar_caso("patron")
    for _ in range(50):
        app._paso()
    p = app.r["perfil"]
    radio = np.interp(app.pos, p["x"], p["D"]) / 2 * 1000
    dentro = bool(np.all(np.abs(app.frac * radio) <= radio))
    v_garganta = np.interp(0.22, p["x"], p["v"]) > np.interp(0.02, p["x"],
                                                             p["v"])
    app.alternar_A()
    dP_A = app.A[1]["dP"]
    app.sliders["Q"].set_val(4.0)
    razon = app.r["dP"] / dP_A
    app.alternar_A()
    quitada = app.A is None
    plt.close(app.fig)
    ok = dentro and v_garganta and abs(razon - 4.0) < 1e-9 and quitada
    return ok, f"particulas dentro; dP x{razon:.2f} al duplicar Q; A quitado"


PRUEBAS = [v for k, v in sorted(globals().items())
           if k.startswith("p") and k[1:3].isdigit()]


def main():
    aprobadas = 0
    for prueba in PRUEBAS:
        ok, detalle = prueba()
        aprobadas += bool(ok)
        estado = "OK   " if ok else "FALLA"
        print(f"{estado} {prueba.__name__:24s} {detalle}")
    print(f"\n{aprobadas} de {len(PRUEBAS)} pruebas aprobadas")
    return 0 if aprobadas == len(PRUEBAS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
