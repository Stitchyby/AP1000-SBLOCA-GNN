"""Independent Henry--Fauske (1971) baseline for water critical flow.

No L/D correction, MARS-KS C_N modification, RELAP5 modification, or
surrogate model is included. All public dimensional inputs/outputs use SI.
"""

from .model import HFPhysicalError
from .properties import IAPWS97WaterProperties, WaterProperties, WaterState
from .solver import (
    HF1971Config,
    HF1971Result,
    HF1971Solver,
    HFConvergenceError,
    mass_flow_from_flux,
)

__all__ = [
    "HFPhysicalError",
    "IAPWS97WaterProperties",
    "WaterProperties",
    "WaterState",
    "HF1971Config",
    "HF1971Result",
    "HF1971Solver",
    "HFConvergenceError",
    "mass_flow_from_flux",
]
