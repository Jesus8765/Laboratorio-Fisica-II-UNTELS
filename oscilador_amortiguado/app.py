"""Rutas Flask de OSCILLA-LAB.

Blueprint reutilizable en una app principal:

    from oscilador_amortiguado.app import oscilador_bp
    app.register_blueprint(oscilador_bp, url_prefix="/oscilador")
"""

import csv
import io
import os

from flask import Blueprint, Flask, Response, jsonify, render_template, request

try:
    # Cuando se usa como submódulo
    from .simulador import run_simulation
    from .exportador import xlsx_comparacion, xlsx_datos
except ImportError:
    # Cuando se ejecuta directamente
    from simulador import run_simulation
    from exportador import xlsx_comparacion, xlsx_datos


BASE = os.path.dirname(os.path.abspath(__file__))
EXPORTS = os.path.join(BASE, "exports")


# Blueprint principal del simulador
oscilador_bp = Blueprint(
    "oscilador",
    __name__,
    template_folder="templates",
    static_folder="static",
    static_url_path="/static/oscilador"
)


def _simular():
    """Ejecuta la simulación y devuelve el resultado o un error."""
    try:
        params = request.get_json(force=True, silent=True) or {}
        resultado = run_simulation(params)
        return resultado, None

    except ValueError as e:
        return None, (jsonify(error=str(e)), 400)

    except RuntimeError as e:
        return None, (jsonify(error=str(e)), 500)


# Página principal
@oscilador_bp.get("/")
def index():
    return render_template("index.html")


# API de simulación
@oscilador_bp.post("/api/simulate")
def simulate():
    resultado, error = _simular()

    if error:
        return error

    return jsonify(resultado)


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _csv(cabecera, filas):
    """
    Respaldo si openpyxl no está disponible.
    Usa ; y BOM para que Excel en español separe las columnas.
    """
    buf = io.StringIO()

    writer = csv.writer(
        buf,
        delimiter=";"
    )

    writer.writerow(cabecera)
    writer.writerows(filas)

    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def _descarga(contenido, nombre, mime):
    """Devuelve un archivo para descargar desde el navegador."""

    return Response(
        contenido,
        mimetype=mime,
        headers={
            "Content-Disposition": f'attachment; filename="{nombre}"'
        }
    )


# Exportación de una simulación
@oscilador_bp.post("/api/export")
def export():
    """
    Genera un Excel con los datos de la simulación actual.
    """

    resultado, error = _simular()

    if error:
        return error

    try:
        contenido = xlsx_datos(resultado)
        nombre = "resultados_oscilador.xlsx"
        mime = XLSX

    except ImportError:

        contenido = _csv(
            [
                "tiempo",
                "posicion_analitica",
                "posicion_numerica",
                "velocidad",
                "energia_cinetica",
                "energia_potencial",
                "energia_total",
                "error_absoluto"
            ],
            zip(
                resultado["t"],
                resultado["x"],
                resultado["x_num"],
                resultado["v"],
                resultado["Ec"],
                resultado["Ep"],
                resultado["Em"],
                resultado["error"]
            )
        )

        nombre = "resultados_oscilador.csv"
        mime = "text/csv"

    # Guardado local opcional.
    # En Vercel puede no persistir, pero la descarga funciona igual.
    try:
        os.makedirs(EXPORTS, exist_ok=True)

        with open(
            os.path.join(EXPORTS, nombre),
            "wb"
        ) as archivo:
            archivo.write(contenido)

    except OSError:
        pass

    return _descarga(
        contenido,
        nombre,
        mime
    )


# Exportación de comparación
@oscilador_bp.post("/api/export-comparison")
def export_comparison():
    """
    Exporta las corridas agregadas manualmente
    en la sección de comparación.
    """

    datos = request.get_json(
        force=True,
        silent=True
    ) or {}

    runs = datos.get("runs") or []

    if not runs:
        return jsonify(
            error="El historial está vacío: agrega corridas primero."
        ), 400

    try:

        try:
            contenido = xlsx_comparacion(runs)

            return _descarga(
                contenido,
                "comparacion_amortiguamiento.xlsx",
                XLSX
            )

        except ImportError:

            filas = []

            for h in runs:

                filas.append([
                    h["b"],
                    h["beta"],
                    h["zeta"],
                    h["reg"],
                    h.get("ts") if h.get("ts") is not None else ""
                ])

            contenido = _csv(
                [
                    "b",
                    "beta",
                    "zeta",
                    "regimen",
                    "tiempo_asentamiento"
                ],
                filas
            )

            return _descarga(
                contenido,
                "comparacion_amortiguamiento.csv",
                "text/csv"
            )

    except (KeyError, TypeError, ValueError):

        return jsonify(
            error="Datos de historial inválidos."
        ), 400

# =========================================================
# CREACIÓN DE LA APLICACIÓN FLASK
# =========================================================

def create_app():
    """
    Crea la aplicación Flask y registra
    el Blueprint de OSCILLA-LAB.
    """

    flask_app = Flask(__name__)

    flask_app.register_blueprint(
        oscilador_bp
    )

    return flask_app


# Aplicación Flask global.
# Permite ejecutar el proyecto localmente
# y también ser detectado por servicios de despliegue.
app = create_app()


# Ejecución local con: python app.py
if __name__ == "__main__":
    app.run(debug=True)