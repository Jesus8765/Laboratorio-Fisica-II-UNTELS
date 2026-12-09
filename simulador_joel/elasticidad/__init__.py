"""Módulo G1 de Joel; importar no inicia la interfaz."""
from .simulation import run_simulation, run_sweep, validate_experiment

__all__ = ["run_simulation", "run_sweep", "validate_experiment", "validate_module"]

from .validation import validate_module
