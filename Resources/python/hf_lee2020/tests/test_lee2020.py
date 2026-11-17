"""Equation, provenance, and no-regression tests for Lee et al. (2020)."""

from __future__ import annotations

import math

import pytest

from hf1971_original import HF1971Solver
from hf_lee2020 import (
    Lee2020Solver, eq1_nonequilibrium_factor,
    eq2_length_factor, eq2_throat_quality,
)


P0 = 500 * 6894.757293168


@pytest.fixture(scope="module")
def solver() -> Lee2020Solver:
    return Lee2020Solver()


def test_eq1_literal_and_cap(solver):
    assert eq1_nonequilibrium_factor(0.07, 0.14) == pytest.approx(0.5)
    result = solver.solve(P0, x0=0.2, C_N=0.01)
    assert result.N_eq1_raw > 1
    assert result.N_eq1_capped == 1
    assert result.N_used_in_flux == 1
    assert any("caps N" in warning for warning in result.warnings)


def test_eq2_geometry_factor():
    assert eq2_length_factor(0) == 0
    assert eq2_length_factor(2) > 0.95
    assert eq2_length_factor(5) > eq2_length_factor(2)
    assert eq2_throat_quality(0.1, 0.5, 2) == pytest.approx(
        0.05 * (1 - math.exp(-3.26))
    )


def test_default_CN_reproduces_untouched_HF1971(solver):
    original = HF1971Solver().solve(P0, x0=0.01)
    modified = solver.solve(P0, x0=0.01)
    assert modified.eta_c == pytest.approx(original.eta_c, rel=1e-12)
    assert modified.Gc == pytest.approx(original.Gc, rel=1e-12)
    assert modified.N_used_in_flux == pytest.approx(original.N, rel=1e-12)


def test_CN_changes_flux_without_calibration(solver):
    equilibrium_like = solver.solve(P0, x0=0.01, C_N=0.01)
    default = solver.solve(P0, x0=0.01)
    frozen_like = solver.solve(P0, x0=0.01, C_N=100)
    assert equilibrium_like.Gc < default.Gc < frozen_like.Gc


def test_CD_scales_flux_not_root(solver):
    a = solver.solve(P0, x0=0.01, C_D=1)
    b = solver.solve(P0, x0=0.01, C_D=1.08)
    assert b.eta_c == pytest.approx(a.eta_c)
    assert b.Gc_before_CD == pytest.approx(a.Gc_before_CD)
    assert b.Gc == pytest.approx(1.08 * a.Gc)


def test_LD_diagnostic_does_not_change_flux_by_default(solver):
    no_ld = solver.solve(P0, x0=0.01)
    short = solver.solve(P0, x0=0.01, L_over_D=0.3)
    long = solver.solve(P0, x0=0.01, L_over_D=3.6)
    assert short.Gc == pytest.approx(no_ld.Gc)
    assert long.Gc == pytest.approx(no_ld.Gc)
    assert short.x_t_eq2_literal < long.x_t_eq2_literal
    assert any("diagnostic only" in warning for warning in short.warnings)
    assert any("below upstream x0" in warning for warning in short.warnings)


def test_inferred_LD_coupling_is_explicit(solver):
    short = solver.solve(P0, x0=0.01, L_over_D=0.3,
                         couple_ld_to_flux=True)
    long = solver.solve(P0, x0=0.01, L_over_D=2.0,
                        couple_ld_to_flux=True)
    assert short.Gc > long.Gc
    assert short.N_used_in_flux == pytest.approx(
        short.N_eq1_capped * short.length_factor
    )
    assert any("inferred" in warning for warning in short.warnings)


def test_liquid_branch_is_flagged_as_extension(solver):
    result = solver.solve(P0, x0=0)
    assert result.hf_result.branch == "saturated_liquid"
    assert result.Gc > 0
    assert any("liquid branch" in warning for warning in result.warnings)


def test_invalid_arguments(solver):
    with pytest.raises(ValueError):
        solver.solve(P0, x0=0.01, C_N=0)
    with pytest.raises(ValueError):
        solver.solve(P0, x0=0.01, C_D=-1)
    with pytest.raises(ValueError):
        solver.solve(P0, x0=0.01, L_over_D=-0.3)
    with pytest.raises(ValueError):
        solver.solve(P0, x0=0.01, couple_ld_to_flux=True)
    with pytest.raises(NotImplementedError):
        solver.solve(P0, x0=0, L_over_D=0.3,
                     couple_ld_to_flux=True)


def test_vapor_branch_has_no_quality_correlation(solver):
    result = solver.solve(P0, x0=1, L_over_D=2)
    assert result.N_eq1_raw is None
    assert result.x_t_eq2_literal is None
    assert result.Gc > 0
