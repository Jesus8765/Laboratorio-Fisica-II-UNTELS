"""simulation.py · Experimentos, validación y exportación del módulo «Resortes serie/paralelo interactivos».

Contrato de integración (hoja «Arquitectura común» del plan):
    run_simulation(params) -> dict estructurado, unidades SI, sin interfaz.
    params = {"k": [200, 300], "config": "serie"|"paralelo", "modo": "fuerza"|"deformacion",
              "valor": 10.0, "n_puntos": 201}      (valor ≠ 0; F o x negativos = compresión)
Ejecuta `python simulation.py` para correr las pruebas automáticas.
"""
from __future__ import annotations

import io
import math
from datetime import datetime
from pathlib import Path

import matplotlib
import pandas as pd

import physics as ph
from physics import cerca, exp2, fmt, gn

CASO_PATRON = {"k": [200.0, 300.0], "x": 0.05}      # caso patrón reproducible (k₁ = 200, k₂ = 300 N/m, x = 0,05 m)


# ───────────────────────── API de integración ───────────────────────
def run_simulation(params: dict) -> dict:
    """Corre un experimento (serie o paralelo con n ≥ 2) y devuelve resultados estructurados."""
    if not isinstance(params, dict):
        raise ValueError("params debe ser un diccionario {k, config, modo, valor, n_puntos}.")
    k = params.get("k")
    if not isinstance(k, (list, tuple)):
        raise ValueError("k debe ser una lista de constantes elásticas en N/m.")
    if len(k) < 2:
        raise ValueError("Se requieren al menos 2 resortes (n ≥ 2).")
    if len(k) > ph.MAX_RESORTES:
        raise ValueError(f"El máximo es {ph.MAX_RESORTES} resortes.")
    ks = [float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else math.nan for v in k]
    if not all(math.isfinite(v) and v > 0 for v in ks):
        raise ValueError("Todas las constantes k deben ser números finitos mayores que 0 N/m.")
    cfg = {"serie": "series", "paralelo": "parallel"}.get(params.get("config"))
    modo = {"fuerza": "force", "deformacion": "deform"}.get(params.get("modo"))
    if not cfg:
        raise ValueError(f"config debe ser 'serie' o 'paralelo' (recibido: {params.get('config')}).")
    if not modo:
        raise ValueError(f"modo debe ser 'fuerza' o 'deformacion' (recibido: {params.get('modo')}).")
    v = params.get("valor")
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v == 0:
        raise ValueError("valor debe ser un número finito distinto de 0 (F o x negativos = compresión).")
    npts = int(params.get("n_puntos", 201))
    if npts < 2:
        raise ValueError("n_puntos debe ser un entero ≥ 2.")
    r = ph.resolver(cfg, ks, modo, float(v))
    return {"params": dict(params), "keq": r["keq"], "x_total": r["x"], "F_total": r["F"], "U_total": r["U"],
            "x_i": r["xs"], "F_i": r["forces"], "U_i": r["energies"],
            "curvas": ph.curvas(ks, cfg, r["x"], npts),
            "validacion": {"errores": {c["comprobacion"]: c["error_pct"] for c in r["validacion"]}, "aprobada": r["validacionOk"]}}


MODULO = {"nombre": "Resortes serie/paralelo interactivos", "area": "Elasticidad",
          "run_simulation": run_simulation,
          "params_ejemplo": {"k": [200, 300], "config": "serie", "modo": "deformacion", "valor": 0.05}}


def barrido(params: dict, variable: str, desde: float, hasta: float, pasos: int) -> pd.DataFrame:
    """Barrido automático: varía 'valor' o 'k1'…'k6' y guarda una fila por corrida (parámetros + resultados, SI)."""
    fuerza = params["modo"] == "fuerza"
    col_in = "F aplicada (N)" if fuerza else "x impuesta (m)"
    filas = []
    for j, v in enumerate([desde + (hasta - desde) * i / max(1, pasos - 1) for i in range(pasos)]):
        p = {**params, "k": list(params["k"])}
        if variable == "valor":
            if abs(v) < ph.EPS:                      # la entrada nula no se simula
                continue
            p["valor"] = v
        else:
            p["k"][int(variable[1:]) - 1] = v
        r = run_simulation(p)
        fila = {"corrida": j + 1, "configuración": p["config"], "entrada": "fuerza" if fuerza else "deformación"}
        fila.update({f"k{i + 1} (N/m)": kk for i, kk in enumerate(p["k"])})
        fila[col_in] = p["valor"]
        fila.update({"keq (N/m)": r["keq"], "x (m)": r["x_total"], "F (N)": r["F_total"],
                     "U (J)": r["U_total"], "validación": "CUMPLE" if r["validacion"]["aprobada"] else "FALLA"})
        fila.update({f"U{i + 1} (J)": u for i, u in enumerate(r["U_i"])})
        filas.append(fila)
    return pd.DataFrame(filas)


def caso_patron() -> list[dict]:
    """Caso patrón: k₁ = 200, k₂ = 300 N/m, x = 0,05 m. Simulado frente a teoría, con error porcentual."""
    filas = []
    for cfg, nm in (("series", "Serie"), ("parallel", "Paralelo")):
        r = ph.resolver(cfg, CASO_PATRON["k"], "deform", CASO_PATRON["x"])
        k_teo = 1 / sum(1 / k for k in r["ks"]) if cfg == "series" else sum(r["ks"])
        k_sim, u_teo = r["F"] / r["x"], 0.5 * k_teo * r["x"] ** 2
        ek, eu = ph.err_pct(k_sim, k_teo), ph.err_pct(r["sumU"], u_teo)
        filas.append({"cfg": nm, "k_teo": k_teo, "k_sim": k_sim, "err_k": ek, "u_teo": u_teo, "u_sim": r["sumU"], "err_u": eu,
                      "ok": ek < ph.TOL_PCT and eu < ph.TOL_PCT})
    return filas


# ───────────────────── CSV ──────────────────
def snapshot(res: dict, modo: str, valor: float, cmp_: dict | None = None) -> dict:
    dif = cmp_["dif"] if cmp_ else ""
    return {"f": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "cfg": res["config"], "n": len(res["ks"]),
            "F": res["F"], "x": res["x"], "keq": res["keq"], "U": res["U"], "sU": res["sumU"], "err": res["errU"],
            "ks": list(res["ks"]), "xs": list(res["xs"]), "fs": list(res["forces"]), "us": list(res["energies"]), "ex": [dif]}


def _csv_num(v) -> str:
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return "" if v is None else str(v)
    if not math.isfinite(v):
        return ""
    n = round(v * 1000) / 1000 or 0.0
    t = f"{n:.3f}".rstrip("0")
    return (t + "0" if t.endswith(".") else t).replace(".", ",")


def csv_registro(hist: list[dict]) -> bytes:
    """Una fila por simulación · separador ; · coma decimal · máx. 3 decimales (UTF-8 con BOM)."""
    nombres = {"series": "Serie", "parallel": "Paralelo", "individual": "Individual"}
    mx = max(q["n"] for q in hist)
    cab = ["N.º", "Fecha", "Configuración", "N.º de resortes", "Fuerza aplicada F (N)", "Deformación total x (m)",
           "k equivalente (N/m)", "Energía total U (J)", "Suma de U_i (J)", "Error de validación (%)"]
    for i in range(1, mx + 1):
        cab += [f"k{i} (N/m)", f"x{i} (m)", f"F{i} (N)", f"U{i} (J)"]
    cab += ["Diferencia % = (U_paralelo − U_serie)/U_serie × 100 (%)"]
    filas = []
    for j, q in enumerate(hist, 1):
        fila = [str(j), q["f"], nombres[q["cfg"]], str(q["n"]), q["F"], q["x"], q["keq"], q["U"], q["sU"], q["err"]]
        for i in range(mx):
            fila += [q["ks"][i], q["xs"][i], q["fs"][i], q["us"][i]] if i < q["n"] else [None] * 4
        filas.append(";".join(_csv_num(v) for v in fila + q["ex"]))
    return ("\ufeff" + "\r\n".join([";".join(cab)] + filas)).encode("utf-8")


def csv_curva(ks, cfg: str, modo: str, valor: float, np_: int = 201) -> bytes:
    """Curva F–x (metadatos, encabezados con unidades, np_ puntos en notación científica)."""
    if valor == 0:
        raise ValueError("La entrada debe ser distinta de 0.")
    r = ph.resolver(cfg, ks, modo, valor)
    C = ph.curvas(r["ks"], cfg, r["x"], np_)
    e = lambda v: f"{v:.8e}"
    idx = range(len(ks))
    cab = ["x_m", "F_N", "U_J"] + [f"F{i + 1}_N" for i in idx] + [f"x{i + 1}_m" for i in idx] + [f"U{i + 1}_J" for i in idx]
    filas = [",".join(e(v) for v in [C["x"][j], C["F"][j], C["U"][j]] + [C["Fi"][i][j] for i in idx]
                      + [C["xi"][i][j] for i in idx] + [C["Ui"][i][j] for i in idx]) for j in range(np_)]
    meta = f"# configuracion={'serie' if cfg == 'series' else 'paralelo'}, n={len(ks)}, keq_N_m={e(r['keq'])}"
    return "\n".join([meta, ",".join(cab)] + filas).encode("utf-8")


# ───────────────────────────── informe PDF ──────────────────────────
def informe_pdf(res: dict, modo: str, valor: float, hist: list[dict], imgs: dict, cmp_: dict | None = None) -> bytes:
    """PDF del experimento. `imgs`: PNG (bytes) de 'escena', 'fx', 'ux', 'ub' y opcionalmente 'c1', 'c2' (U–x y U–F)."""
    from fpdf import FPDF
    from PIL import Image

    INK, MUT, ACC, BG = (23, 36, 56), (96, 112, 138), (8, 127, 104), (242, 246, 251)
    M, W = 14, 210
    CW = W - 2 * M
    fuentes = Path(matplotlib.get_data_path()) / "fonts" / "ttf"

    class PDF(FPDF):
        def footer(self):
            self.set_y(-13)
            self.set_font("DV", "", 7.5)
            self.set_text_color(*MUT)
            self.cell(CW / 2, 6, "Laboratorio virtual · Energía elástica")
            self.cell(CW / 2, 6, f"Página {self.page_no()} de {{nb}}", align="R")

    pdf = PDF(format="A4")
    pdf.add_font("DV", "", str(fuentes / "DejaVuSans.ttf"))
    pdf.add_font("DV", "B", str(fuentes / "DejaVuSans-Bold.ttf"))
    pdf.alias_nb_pages()
    pdf.set_margins(M, M, M)
    pdf.set_auto_page_break(True, margin=18)
    pdf.add_page()

    def txt(s, size=9, bold=False, color=INK, h=4.6):
        pdf.set_font("DV", "B" if bold else "", size)
        pdf.set_text_color(*color)
        pdf.multi_cell(0, h, s, new_x="LMARGIN", new_y="NEXT")

    def sec(titulo):
        if pdf.get_y() > 245:
            pdf.add_page()
        pdf.ln(4)
        pdf.set_font("DV", "B", 12)
        pdf.set_text_color(*ACC)
        pdf.cell(0, 7, titulo, new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(215, 224, 236)
        pdf.line(M, pdf.get_y(), W - M, pdf.get_y())
        pdf.ln(2.5)

    def tabla(cab, filas):
        pdf.set_font("DV", "", 8.5)
        pdf.set_text_color(*INK)
        with pdf.table(text_align=("LEFT",) + ("RIGHT",) * (len(cab) - 1), borders_layout="HORIZONTAL_LINES",
                       line_height=6, first_row_as_headings=True) as t:
            t.row(cab)
            for f in filas:
                t.row(f)
        pdf.ln(2)

    def imagen(png, w):
        im = Image.open(io.BytesIO(png))
        return w * im.height / im.width

    def poner(png, x, y, w):
        pdf.image(io.BytesIO(png), x=x, y=y, w=w)

    def duo(a, b):
        w = (CW - 6) / 2
        h = max(imagen(imgs[a], w), imagen(imgs[b], w))
        if pdf.get_y() + h > 279:
            pdf.add_page()
        y = pdf.get_y()
        poner(imgs[a], M, y, w)
        poner(imgs[b], M + w + 6, y, w)
        pdf.set_y(y + h + 3)

    q = lambda v: gn(v, 5)
    # Portada
    pdf.set_fill_color(*ACC)
    pdf.rect(0, 0, W, 30, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("DV", "B", 20)
    pdf.set_xy(M, 8)
    pdf.cell(110, 9, "Informe del experimento")
    pdf.set_font("DV", "", 10)
    pdf.set_xy(M, 19)
    pdf.cell(110, 6, "Laboratorio virtual · Energía elástica")
    pdf.set_font("DV", "", 9)
    pdf.set_xy(W - M - 70, 9)
    pdf.cell(70, 6, datetime.now().strftime("%d/%m/%Y %H:%M"), align="R")
    pdf.set_xy(W - M - 70, 19)
    pdf.cell(70, 6, "Modelo ideal de resortes lineales", align="R")
    pdf.set_y(36)
    cw, y0 = (CW - 12) / 4, pdf.get_y()
    for i, (lab, v, u) in enumerate([("Energía elástica total", res["U"], "J"), ("Constante equivalente", res["keq"], "N/m"),
                                     ("Deformación total", res["x"], "m"), ("Fuerza aplicada", res["F"], "N")]):
        x = M + i * (cw + 4)
        pdf.set_fill_color(*BG)
        pdf.rect(x, y0, cw, 21, "F")
        pdf.set_xy(x + 3, y0 + 2)
        pdf.set_font("DV", "B", 7)
        pdf.set_text_color(*MUT)
        pdf.cell(cw - 6, 4, lab)
        pdf.set_xy(x + 3, y0 + 8)
        pdf.set_font("DV", "B", 13)
        pdf.set_text_color(*INK)
        pdf.cell(cw - 6, 6, q(v))
        pdf.set_xy(x + 3, y0 + 15)
        pdf.set_font("DV", "", 7.5)
        pdf.set_text_color(*ACC)
        pdf.cell(cw - 6, 4, u)
    pdf.set_y(y0 + 26)
    n = len(res["ks"])
    txt(f"Configuración: {ph.NOMBRE_CFG[res['config']]} ({n} resorte{'s' if n > 1 else ''}) · Entrada: "
        f"{'fuerza' if modo == 'force' else 'deformación'} · Modelo: F = k_eq·x ; U = ½·k_eq·x²")
    sec("Resultados por resorte")
    tabla(["Resorte", "k (N/m)", "x (m)", "F (N)", "U (J)"],
          [[f"k{i + 1}", q(k), q(res["xs"][i]), q(res["forces"][i]), q(res["energies"][i])] for i, k in enumerate(res["ks"])]
          + [["Sistema", q(res["keq"]), q(res["x"]), q(res["F"]), q(res["U"])]])
    txt(f"Suma de energías individuales: {q(res['sumU'])} J · Error de validación: {q(res['errU'])} % · "
        f"Error de ley de Hooke: {q(abs(res['F'] - res['keq'] * res['x']))} N", 8.5)
    sec("Animación del sistema")
    w = min(CW, 175)
    h = imagen(imgs["escena"], w)
    if pdf.get_y() + h > 279:
        pdf.add_page()
    poner(imgs["escena"], M, pdf.get_y(), w)
    pdf.set_y(pdf.get_y() + h + 3)
    sec("Gráficas")
    duo("fx", "ux")
    w3 = (CW - 6) / 2
    h3 = imagen(imgs["ub"], w3)
    if pdf.get_y() + h3 > 279:
        pdf.add_page()
    poner(imgs["ub"], M, pdf.get_y(), w3)
    pdf.set_y(pdf.get_y() + h3 + 3)
    txt("Arriba: fuerza y energía frente a la deformación. Abajo: energía por resorte.", 8, color=MUT)
    sec("Validación: k_eq y conservación de la energía")
    nok = sum(c["ok"] for c in res["validacion"])
    txt(f"Verificaciones del modelo: {'CUMPLE' if res['validacionOk'] else 'NO CUMPLE'} ({nok}/{len(res['validacion'])})")
    for c in res["validacion"]:
        txt(f"[{'CUMPLE' if c['ok'] else 'FALLA'}] {c['comprobacion']} - esperado {gn(c['esperado'], 5)} {c['unidad']} | "
            f"obtenido {gn(c['obtenido'], 5)} | error {exp2(c['error_pct'])} %", 8)
    pdf.ln(1)
    txt("Caso patrón (k₁ = 200 N/m, k₂ = 300 N/m, x = 0,05 m):", 8.5, bold=True)
    tabla(["Configuración", "k_eq teórico (N/m)", "k_eq simulado (N/m)", "Error k_eq (%)", "U teórica (J)", "U simulada (J)", "Error U (%)"],
          [[f["cfg"], q(f["k_teo"]), q(f["k_sim"]), exp2(f["err_k"]), q(f["u_teo"]), q(f["u_sim"]), exp2(f["err_u"])] for f in caso_patron()])
    if cmp_:
        sec("Serie vs. paralelo")
        tabla(["Configuración", "k_eq (N/m)", "F (N)", "x (m)", "U (J)"],
              [["Serie" if f["cfg"] == "series" else "Paralelo", q(f["keq"]), q(f["F"]), q(f["x"]), q(f["U"])] for f in cmp_["filas"]])
        txt(cmp_["texto"], 8.5)
    if hist:
        sec("Simulaciones registradas")
        nombres = {"series": "Serie", "parallel": "Paralelo", "individual": "Individual"}
        tabla(["N.º", "Configuración", "F (N)", "x (m)", "U (J)"],
              [[str(i + 1), nombres[h_["cfg"]], q(h_["F"]), q(h_["x"]), q(h_["U"])] for i, h_ in enumerate(hist[:25])])
    if cmp_ and "c1" in imgs:
        sec("Curvas de energía: serie vs. paralelo")
        duo("c1", "c2")
        txt("Izquierda: U frente a x. Derecha: U frente a F, con U = F²/(2·k_eq). Azul: serie; verde: paralelo.", 8, color=MUT)
    return bytes(pdf.output())


# ───────────────────────────── pruebas ──────────────────────────────
def autotest() -> list[tuple[str, bool]]:
    T = []

    def t(nombre, f):
        try:
            ok = bool(f())
        except Exception:
            ok = False
        T.append((nombre, ok))

    def lanza(**o):
        p = {**MODULO["params_ejemplo"], **o}
        try:
            run_simulation(p)
        except ValueError:
            return True
        return False
    base = [200.0, 400.0]
    t("k_eq serie {200, 400} = 133,333 N/m", lambda: cerca(ph.k_eq(base, "series"), 400 / 3))
    t("k_eq paralelo {200, 400} = 600 N/m", lambda: cerca(ph.k_eq(base, "parallel"), 600))
    t("Caso patrón: k_eq serie = 120 y paralelo = 500 N/m; U = 0,15 y 0,625 J",
      lambda: (lambda c: cerca(c[0]["k_sim"], 120) and cerca(c[1]["k_sim"], 500) and cerca(c[0]["u_sim"], .15)
               and cerca(c[1]["u_sim"], .625) and all(f["ok"] for f in c))(caso_patron()))
    t("Diferencia % del caso patrón a igual x: (0,625 − 0,15)/0,15 = 316,67 %",
      lambda: cerca(ph.comparar(CASO_PATRON["k"], "deformacion", .05)["dif"], 316.6666666667, 1e-9))
    t("Igual fuerza: U_serie > U_paralelo", lambda: ph.comparar(base, "fuerza", 10)["filas"][0]["U"] > ph.comparar(base, "fuerza", 10)["filas"][1]["U"])
    t("Igual deformación: U_paralelo > U_serie", lambda: ph.comparar(base, "deformacion", .05)["filas"][1]["U"] > ph.comparar(base, "deformacion", .05)["filas"][0]["U"])
    t("Conservación: U = ½·k_eq·x² = Σ Uᵢ (serie y paralelo, F > 0 y F < 0)",
      lambda: all(ph.resolver(c, [120, 340, 95], "force", f)["validacionOk"] for c in ("series", "parallel") for f in (10, -10)))
    t("Fuerza negativa (compresión): x = F/k_eq y U > 0",
      lambda: (lambda o: cerca(o["x_total"], -10 / (400 / 3)) and o["U_total"] > 0 and o["validacion"]["aprobada"])(
          run_simulation({"k": base, "config": "serie", "modo": "fuerza", "valor": -10})))
    t("run_simulation caso base: k_eq = 120 N/m y U = 0,15 J", lambda: (lambda o: cerca(o["keq"], 120) and cerca(o["U_total"], .15))(run_simulation(MODULO["params_ejemplo"])))
    t("Rechazo: un solo resorte", lambda: lanza(k=[200]))
    t("Rechazo: más de 6 resortes", lambda: lanza(k=[100] * 7))
    t("Rechazo: constante negativa", lambda: lanza(k=[200, -5]))
    t("Rechazo: configuración inexistente", lambda: lanza(config="mixta"))
    t("Rechazo: modo inexistente", lambda: lanza(modo="energia"))
    t("Rechazo: valor nulo", lambda: lanza(valor=0))
    return T


if __name__ == "__main__":
    pruebas = autotest()
    for nombre, ok in pruebas:
        print(("✔" if ok else "✘"), nombre)
    print(f"\n{sum(ok for _, ok in pruebas)}/{len(pruebas)} pruebas aprobadas")
    r = run_simulation(MODULO["params_ejemplo"])
    print(f"Caso patrón {MODULO['params_ejemplo']}:  k_eq = {r['keq']:.4f} N/m · U = {r['U_total']:.4f} J")
