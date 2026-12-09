"""Persistencia explícita: archivos nuevos por corrida, sin sobrescribir fuentes."""
import csv
import io
import json
import sqlite3
from contextlib import closing
from decimal import Decimal
from pathlib import Path


def reserve_simulation_number(run_id, directory):
    """Numeración persistente y estable: una nueva corrida recibe un número."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(directory / 'simulaciones.sqlite3', timeout=15)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS simulations (number INTEGER PRIMARY KEY, run_id TEXT UNIQUE NOT NULL)')
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT number FROM simulations WHERE run_id=?', (run_id,)).fetchone()
        if row:
            return row[0]
        number = db.execute('SELECT COALESCE(MAX(number),0)+1 FROM simulations').fetchone()[0]
        db.execute('INSERT INTO simulations(number,run_id) VALUES (?,?)', (number, run_id))
        return number


def readings_csv_text(result):
    """Tabla legible de todos los estados; el JSON conserva precisión completa."""
    def number(value):
        return format(Decimal(f"{value:.12g}"), "f").replace(".", ",")

    stream = io.StringIO(newline="")
    writer = csv.writer(stream, delimiter=";")
    writer.writerow(["Paso", "Carga (N)", "Esfuerzo (MPa)",
                     "Deformación ε (sin unidad)", "Alargamiento (mm)",
                     "Longitud (mm)", "Área inicial (mm²)",
                     "Longitud inicial (mm)", "Módulo E (GPa)", "Material", "ID corrida"])
    params = result["params"]
    curve = result["curve"]
    for index, point in enumerate(curve):
        fraction = index / (len(curve) - 1) if len(curve) > 1 else 1
        elongation = point["strain"] * params["length_m"]
        writer.writerow([index, number(params["force_N"] * fraction),
                         number(point["stress_Pa"] / 1e6), number(point["strain"]),
                         number(elongation * 1000), number((params["length_m"] + elongation) * 1000),
                         number(params["area_m2"] * 1e6), number(params["length_m"] * 1000),
                         number(params["young_modulus_Pa"] / 1e9), params["material_id"], result["run_id"]])
    return stream.getvalue()


def csv_text(results):
    rows = []
    for r in results:
        rows.append({k: r[k] for k in ("run_id", "timestamp_utc", "author", "version", "module", "domain")} |
                    r["params"] | r["results"] |
                    {"consistency_error_percent": r["validation"]["elongation_m"]["percent_error"],
                     "warnings": " | ".join(r["warnings"])})
    if not rows:
        raise ValueError("No hay resultados para exportar.")
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def save_runs(results, directory):
    results = list(results)
    if len(results) == 1:
        results[0]['simulation_number'] = reserve_simulation_number(results[0]['run_id'], directory)
    text = csv_text(results)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    stem = "corrida_" + results[0]["run_id"]
    # Guardar JSON completo permite reconstruir curvas, unidades y advertencias.
    with (directory / (stem + ".json")).open("x", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2, allow_nan=False)
    with (directory / (stem + ".csv")).open("x", encoding="utf-8-sig", newline="") as f:
        f.write(text)
    if len(results) == 1:
        with (directory / (stem + "_lecturas.csv")).open("x", encoding="utf-8-sig", newline="") as f:
            f.write(readings_csv_text(results[0]))
        from .excel_export import excel_bytes
        with (directory / f"Simulacion {results[0]['simulation_number']}.xlsx").open("xb") as f:
            f.write(excel_bytes(results[0]))
    return directory / (stem + ".csv")
