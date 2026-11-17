"""Approved two-output adapter for the frozen M2-HYB-1 liquid model.

The original N20, EHF, and Hybrid Gc implementations live in HF_M0_M1.
This adapter adds only the user-approved Pc blend; it does not alter those
implementations or solve for a new critical pressure.
"""

from __future__ import annotations

import numpy as np

from HF_M0_M1.m2_hyb_1.model_hybrid import hybrid_flux, temperature_weight


T1_K = 2.0
T2_K = 4.0


def hybrid_critical_outputs(
    G_ehf,
    Pc_ehf,
    G_n20,
    Pc_n20,
    subcooling_K,
    P0,
    Pb,
):
    """Return Gc, Pc, and EHF weight for valid upstream liquid states.

    All pressures are in Pa and mass fluxes in kg/(m2.s). Inputs can be
    scalars or broadcastable arrays. An invalid branch pressure is rejected
    rather than clipped into the physical interval.
    """
    g_ehf, pc_ehf, g_n20, pc_n20, dt, p0, pb = np.broadcast_arrays(
        np.asarray(G_ehf, dtype=float),
        np.asarray(Pc_ehf, dtype=float),
        np.asarray(G_n20, dtype=float),
        np.asarray(Pc_n20, dtype=float),
        np.asarray(subcooling_K, dtype=float),
        np.asarray(P0, dtype=float),
        np.asarray(Pb, dtype=float),
    )
    if np.any(~np.isfinite(dt)) or np.any(dt < 0):
        raise ValueError("subcooling_K must be finite and nonnegative")
    if np.any(~np.isfinite(p0)) or np.any(~np.isfinite(pb)) or np.any(pb <= 0) or np.any(p0 <= pb):
        raise ValueError("pressures must be finite and satisfy 0 < Pb < P0")
    if np.any(~np.isfinite(pc_ehf)) or np.any(~np.isfinite(pc_n20)):
        raise ValueError("branch critical pressures must be finite")
    if np.any((pc_ehf <= pb) | (pc_ehf >= p0) | (pc_n20 <= pb) | (pc_n20 >= p0)):
        raise ValueError("each branch critical pressure must satisfy Pb < Pc < P0")

    weight = temperature_weight(dt, T1_K, T2_K)
    gc = hybrid_flux(g_ehf, g_n20, weight)
    if np.any(gc <= 0):
        raise ValueError("hybrid critical mass flux must be positive")
    pc = weight * pc_ehf + (1.0 - weight) * pc_n20
    return {"Gc": gc, "Pc": pc, "w_EHF": weight}
