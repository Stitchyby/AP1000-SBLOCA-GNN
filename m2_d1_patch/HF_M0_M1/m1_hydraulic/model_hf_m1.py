"""M1 reuses the Original HF1971 constitutive equations unchanged.

Only the liquid-branch pressure relation is changed in ``solver_hf_m1``.
The HF non-equilibrium relation ``N(x_E)`` and Eq. (45) remain exactly the
baseline implementations imported here.
"""

from ..baseline.model_hf1971 import (  # noqa: F401
    HFPhysicalError,
    equilibrium_quality,
    gc2_liquid,
    hf_N_original,
)

__all__ = [
    "HFPhysicalError",
    "equilibrium_quality",
    "gc2_liquid",
    "hf_N_original",
]

