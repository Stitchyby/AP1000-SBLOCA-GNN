"""Henry (1970) H0/H1 derivative-consistency A/B experiment."""

from pathlib import Path
import os
import sys

_HF_PARENT = Path(os.environ.get("HENRY_HF_PARENT", r"D:\TRANSFORM_Codex\HF"))
if str(_HF_PARENT) not in sys.path:
    sys.path.insert(0, str(_HF_PARENT))

from .model_h1 import (
    actual_quality_pressure_derivative_h1,
    finite_length_factor,
    henry_N_derivative,
    h1_critical_terms,
)
from .solver_h1 import HenryDerivativeConsistentResult, HenryDerivativeConsistentSolver

__all__ = [
    "HenryDerivativeConsistentResult",
    "HenryDerivativeConsistentSolver",
    "actual_quality_pressure_derivative_h1",
    "finite_length_factor",
    "henry_N_derivative",
    "h1_critical_terms",
]
