"""
animacion.py  -  Genera un GIF animado de la viga cargándose de forma cuasiestática.
Ejecutar:  python animacion.py      (crea animacion_carga.gif)
"""
import io

import matplotlib
matplotlib.use("Agg")
import numpy as np
from PIL import Image

import graficos as gr
import physics as ph
from simulation import run_simulation


def crear_gif(params, ruta="animacion_carga.gif", pasos=12, dpi=80):
    """La carga sube de 0 a F y vuelve a 0; la ampliación de la deformada es fija en todo el GIF."""
    r = run_simulation(params)
    escala = gr.escala_automatica(r)
    fracciones = np.concatenate([np.linspace(0, 1, pasos), np.linspace(1, 0, pasos)[1:]])
    cuadros = []
    for f in fracciones:
        fig = gr.fig_deformada(r, escala=escala, fraccion_carga=f)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=dpi)
        buf.seek(0)
        cuadros.append(Image.open(buf).convert("P", palette=Image.ADAPTIVE))
    cuadros[0].save(ruta, save_all=True, append_images=cuadros[1:], duration=90, loop=0)
    return ruta


if __name__ == "__main__":
    p = dict(support="simply_supported", F=1000.0, a=0.7, L=2.0, b=0.05, h=0.10,
             E=ph.MATERIALES["Acero estructural"])
    print("GIF creado:", crear_gif(p))
