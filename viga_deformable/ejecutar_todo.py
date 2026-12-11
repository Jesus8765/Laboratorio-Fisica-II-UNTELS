"""
ejecutar_todo.py  -  Reproduce todo el trabajo con un solo comando.

Orden: pruebas -> validación -> experimentos (crea la base de resultados) -> análisis -> coherencia.
Ejecutar:  python ejecutar_todo.py      (no abre la interfaz; para eso: streamlit run ui.py)
"""
import subprocess
import sys
import time

PASOS = [
    ("Casos patrón", "pruebas_casos_patron.py"),
    ("Consistencia física", "pruebas_consistencia.py"),
    ("Validación (MEF y literatura)", "validacion.py"),
    ("Pruebas de v3 (carga uniforme y estabilidad lateral)", "pruebas_v3.py"),
    ("Experimentos E1-E8 (crea resultados/)", "experimentos.py"),
    ("Pruebas de experimentos", "pruebas_experimentos.py"),
    ("Análisis de resultados", "analisis.py"),
    ("Pruebas de análisis", "pruebas_analisis.py"),
    ("Coherencia documento-código", "coherencia.py"),
]

if __name__ == "__main__":
    fallos = []
    for nombre, archivo in PASOS:
        t0 = time.time()
        r = subprocess.run([sys.executable, archivo], capture_output=True, text=True)
        ultima = (r.stdout.strip().splitlines() or [""])[-1]
        estado = "OK " if r.returncode == 0 else "FALLA"
        print(f"[{estado}] {nombre:55s} {time.time() - t0:5.1f} s  {ultima[:70]}")
        if r.returncode != 0:
            fallos.append(archivo)
            print(r.stderr[-800:])
    print("\nTodo correcto." if not fallos else f"\nFallaron: {', '.join(fallos)}")
    sys.exit(1 if fallos else 0)
