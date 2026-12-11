# Viga deformable paramétrica (Física II, UNTELS)

Simulador en Python de la deformación de una viga elástica de sección rectangular (voladizo y
simplemente apoyada) con carga puntual o uniforme. Trabajo: *Influencia de la geometría en
deformaciones de vigas elásticas* (G1 – Elasticidad).

## Instalación
```
python -m pip install -r requirements.txt
```
Python 3.9 o superior.

## Uso
- Interfaz: `streamlit run ui.py`
- Desde código:
```python
from simulation import run_simulation
r = run_simulation(dict(support="cantilever", F=1000.0, a=2.0, L=2.0, b=0.05, h=0.10, E=200e9))
print(r["delta_max"], r["warnings"])        # 0.0032 m, []
```
Unidades del SI (m, N, Pa). Para carga uniforme: `load="uniform", w=500.0` (N/m).
Opciones: `shear=True, nu=0.30, kappa=5/6` (cortante); `sigma_y=250e6` (fluencia).

## Reproducir todo
```
python ejecutar_todo.py
```
Ejecuta pruebas, validación, experimentos E1–E8, análisis y la verificación de coherencia con el documento.

## Archivos
| Archivo | Contenido |
|---|---|
| physics.py | Física: inercia, momento, deflexión (analítica y numérica), cortante, carga uniforme, estabilidad lateral |
| simulation.py | `run_simulation(params)`, advertencias, CSV de corridas |
| ui.py, graficos.py | Interfaz Streamlit y figuras |
| validacion.py | Elementos finitos independientes y caso de la literatura |
| experimentos.py | Escenarios E1–E8 y base de resultados (`resultados/base_resultados.csv`) |
| analisis.py | Errores, tendencias, comparación, sensibilidad e incertidumbre |
| coherencia.py | Recalcula las cifras clave del documento |
| pruebas_*.py | Pruebas automáticas |
| animacion.py | GIF de la viga cargándose |

## Limitaciones
Modelo lineal de Euler-Bernoulli con corrección opcional de Timoshenko; sección rectangular; dos apoyos;
sin comparación con mediciones. Los módulos de elasticidad de la biblioteca de materiales son aproximados.
