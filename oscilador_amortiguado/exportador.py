"""Exportación a Excel (.xlsx) de OSCILLA-LAB.

Requiere:
    pip install openpyxl

El import de openpyxl es perezoso:
si falta, app.py responde con CSV compatible con Excel.
"""

import io

AZUL = "1F3A8A"
CLARO = "E0E7FF"


def _tabla(ws, nombre, fila0, columnas, filas, anchos, formatos):
    """
    Escribe encabezados y filas desde fila0,
    crea una tabla de Excel con estilo,
    filtros y anchos de columna.
    """

    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.table import Table, TableStyleInfo

    # Encabezados
    for j, col in enumerate(columnas, 1):
        c = ws.cell(fila0, j, col)

        c.font = Font(
            bold=True,
            color="FFFFFF"
        )

        c.fill = PatternFill(
            "solid",
            fgColor=AZUL
        )

        c.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True
        )

        ws.column_dimensions[
            get_column_letter(j)
        ].width = anchos[j - 1]

    # Altura del encabezado
    ws.row_dimensions[fila0].height = 32

    # Datos
    for i, fila in enumerate(filas, fila0 + 1):
        for j, v in enumerate(fila, 1):

            c = ws.cell(i, j, v)

            if isinstance(v, (int, float)):
                c.alignment = Alignment(
                    horizontal="right"
                )

                if formatos[j - 1]:
                    c.number_format = formatos[j - 1]

            else:
                c.alignment = Alignment(
                    horizontal="center"
                )

    # Crear tabla de Excel
    ultima_columna = get_column_letter(
        len(columnas)
    )

    ultima_fila = fila0 + len(filas)

    t = Table(
        displayName=nombre,
        ref=f"A{fila0}:{ultima_columna}{ultima_fila}"
    )

    t.tableStyleInfo = TableStyleInfo(
        name="TableStyleMedium2",
        showRowStripes=True
    )

    ws.add_table(t)


def _bytes(wb):
    """Convierte el libro Excel en bytes para descargarlo."""

    buf = io.BytesIO()
    wb.save(buf)

    return buf.getvalue()


def xlsx_datos(r):
    """
    Genera el Excel detallado de una simulación.
    Incluye resumen del sistema y tabla de resultados.
    """

    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()

    ws = wb.active
    ws.title = "Resultados"

    p = r["params"]
    d = r["derivados"]

    # Título
    ws["A1"] = (
        "OSCILLA-LAB · Oscilador libre amortiguado   "
        "m·x'' + b·x' + k·x = 0"
    )

    ws["A1"].font = Font(
        bold=True,
        size=14,
        color=AZUL
    )

    # Resumen de resultados
    resumen = [
        ("m (kg)", p["m"]),
        ("k (N/m)", p["k"]),
        ("b (N·s/m)", p["b"]),
        ("x0 (m)", p["x0"]),

        ("v0 (m/s)", p["v0"]),
        ("ω₀ (rad/s)", d["w0"]),
        ("β (1/s)", d["beta"]),
        ("ζ", d["zeta"]),

        ("b crítico (N·s/m)", d["bc"]),
        (
            "ω_d (rad/s)",
            d["wd"]
            if d["wd"] is not None
            else "No aplica"
        ),
        (
            "τ (s)",
            d["tau"]
            if d["tau"] is not None
            else "∞ (sin decaimiento)"
        ),
        (
            "Tiempo de asentamiento (s)",
            d["ts_num"]
            if d["ts_num"] is not None
            else "Sin asentamiento"
        ),

        ("Régimen", r["etiqueta"])
    ]

    # Rejilla de 4 pares etiqueta/valor por fila
    for k, (et, val) in enumerate(resumen):

        fila = 3 + k // 4
        col = 1 + 2 * (k % 4)

        e = ws.cell(
            fila,
            col,
            et
        )

        e.font = Font(
            bold=True
        )

        e.fill = PatternFill(
            "solid",
            fgColor=CLARO
        )

        v = ws.cell(
            fila,
            col + 1,
            val
        )

        v.alignment = Alignment(
            horizontal="right"
        )

        if isinstance(val, (int, float)):
            v.number_format = "0.0000"

    # Encabezados de la tabla detallada
    cols = [
        "Tiempo (s)",
        "Posición analítica (m)",
        "Posición numérica (m)",
        "Velocidad (m/s)",
        "Energía cinética (J)",
        "E. potencial (J)",
        "E. total (J)",
        "Error absoluto (m)"
    ]

    # Datos
    filas = list(
        zip(
            r["t"],
            r["x"],
            r["x_num"],
            r["v"],
            r["Ec"],
            r["Ep"],
            r["Em"],
            r["error"]
        )
    )

    # Crear tabla
    _tabla(
        ws,
        "Datos",
        8,
        cols,
        filas,
        [26, 24, 24, 22, 24, 22, 20, 22],
        [
            "0.0000",
            "0.000000",
            "0.000000",
            "0.000000",
            "0.000000",
            "0.000000",
            "0.000000",
            "0.00E+00"
        ]
    )

    # Mantener encabezados visibles
    ws.freeze_panes = "A9"

    return _bytes(wb)


def xlsx_comparacion(runs):
    """
    Genera el Excel del historial manual
    de simulaciones seleccionadas.
    """

    from openpyxl import Workbook

    wb = Workbook()

    ws = wb.active
    ws.title = "Comparación"

    filas = []

    for h in runs:

        filas.append(
            [
                int(h["n"]),
                float(h["b"]),
                float(h["beta"]),
                float(h["zeta"]),
                str(h["reg"]),
                (
                    float(h["ts"])
                    if h.get("ts") is not None
                    else "Sin asentamiento"
                )
            ]
        )

    _tabla(
        ws,
        "Comparacion",
        1,
        [
            "Corrida",
            "b",
            "beta",
            "zeta",
            "Régimen",
            "Tiempo de asentamiento"
        ],
        filas,
        [10, 12, 12, 12, 28, 26],
        [
            "0",
            "0.0000",
            "0.0000",
            "0.0000",
            None,
            "0.0000"
        ]
    )

    ws.freeze_panes = "A2"

    return _bytes(wb)