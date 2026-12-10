"""Motor físico del simulador: toda la lógica y los cálculos están aquí (Python puro + NumPy).
Modelo: m x'' + b x' + k x = F0 cos(wt)"""
import math
import numpy as np


def amplitud(w, m, k, b, F0):
    """A(w) = F0 / sqrt((k - m w^2)^2 + (b w)^2)"""
    w = np.asarray(w, dtype=float)
    return F0 / np.sqrt((k - m * w**2) ** 2 + (b * w) ** 2)


def fase(w, m, k, b):
    """phi = atan2(b w, k - m w^2)"""
    return math.atan2(b * w, k - m * w * w)


def calcular(m, k, b, F0, name=""):
    """Devuelve todos los indicadores del sistema para unos parámetros dados."""
    wn = math.sqrt(k / m)
    z = b / (2 * math.sqrt(k * m))
    r = k / m - b * b / (2 * m * m)
    pico = r > 0                      # sólo hay pico si wr es real
    wr = math.sqrt(r) if pico else None
    w0 = wr if pico else 0.0
    Dm = (k - m * w0 * w0) ** 2 + (b * w0) ** 2
    Amax = F0 / math.sqrt(Dm)
    lo = hi = bw = None
    if pico:                          # puntos de potencia mitad: A = Amax/√2 (cuadrática en u = w²)
        B = b * b - 2 * k * m
        c = k * k - 2 * Dm
        disc = B * B - 4 * m * m * c
        if disc >= 0:
            s = math.sqrt(disc)
            u1, u2 = (-B - s) / (2 * m * m), (-B + s) / (2 * m * m)
            if u2 > 0:
                lo = math.sqrt(u1) if u1 > 0 else 0.0
                hi = math.sqrt(u2)
                bw = hi - lo
    return dict(name=name, m=m, k=k, b=b, F0=F0, wn=wn, z=z, wr=wr, pico=pico,
                Amax=Amax, lo=lo, hi=hi, bw=bw)


def pico_numerico(m, k, b, F0, wn):
    """Frecuencia del máximo de A(w) buscada numéricamente (para validar la teoría)."""
    w = np.linspace(0, 3 * wn, 30001)
    i = int(np.argmax(amplitud(w, m, k, b, F0)))
    return None if i == 0 else float(w[i])


def estado(C, w):
    """Clasifica la cercanía de la excitación a la resonancia. Devuelve (texto, nivel 0-3)."""
    if not C["pico"]:
        return "Sin pico de resonancia", 0
    rel = abs(w - C["wr"]) / C["wr"]
    en_banda = C["bw"] is not None and C["lo"] <= w <= C["hi"]
    if en_banda or rel < 0.05:
        return "Zona de resonancia", 3
    if rel < 0.15:
        return "Cerca de resonancia", 2
    if rel < 0.4:
        return "Acercándose a resonancia", 1
    return "Lejos de resonancia", 0


def f(x, n=4):
    return "—" if x is None or not math.isfinite(x) else f"{x:.{n}g}"


def tabla(filas):
    enc = ["Escenario", "b (N·s/m)", "ωn (rad/s)", "ζ", "ωr (rad/s)", "Amax (m)", "Δω (rad/s)"]
    datos = [[r["name"], f(r["b"]), f(r["wn"]), f(r["z"]), f(r["wr"]), f(r["Amax"]), f(r["bw"])] for r in filas]
    an = [max(len(x[i]) for x in [enc] + datos) + 3 for i in range(7)]
    return "\n".join("".join(c.ljust(a) for c, a in zip(l, an)) for l in [enc] + datos)


def interpretacion(filas):
    r = sorted(filas, key=lambda x: x["b"])
    if len(r) < 2:
        return "Se necesitan al menos dos valores de b para interpretar la tendencia."
    a, z = r[0], r[-1]
    o = [f"Al aumentar el coeficiente de amortiguamiento de {f(a['b'])} a {f(z['b'])} N·s/m, la amplitud máxima "
         f"{'disminuyó' if z['Amax'] < a['Amax'] else 'aumentó'} de {f(a['Amax'])} m a {f(z['Amax'])} m."]
    if a["bw"] is not None and z["bw"] is not None:
        o.append(f"El ancho de banda {'aumentó' if z['bw'] > a['bw'] else 'disminuyó'} de {f(a['bw'])} rad/s a {f(z['bw'])} rad/s.")
    else:
        o.append("En al menos un escenario no existe pico de resonancia (ζ ≥ 0.707), por lo que Δω no está definido.")
    if a["wr"] is not None and z["wr"] is not None:
        o.append(f"La frecuencia resonante pasó de {f(a['wr'])} a {f(z['wr'])} rad/s, mientras que ωn = {f(a['wn'])} rad/s: "
                 "ωr se desplaza por debajo de ωn al aumentar b.")
    o.append(f"La razón de amortiguamiento varió de ζ = {f(a['z'])} a ζ = {f(z['z'])}.")
    return "\n\n".join(o)
