"""Direct equation and branch checks; independent of legacy HF code."""

from __future__ import annotations

import inspect
import math

import pytest

from hf1971_original import HF1971Config, HF1971Solver, HFPhysicalError
from hf1971_original.model import (
    beta_hf, gc2_eq29, hf_N_original, mass_flow_from_flux,
    polytropic_exponent_n, vapor_entropy_derivative,
)


P0 = 500 * 6894.757293168


@pytest.fixture(scope="module")
def solver() -> HF1971Solver:
    return HF1971Solver()


@pytest.fixture(scope="module")
def two_phase(solver):
    return solver.solve(P0, x0=0.01)


def test_eta_range(two_phase):
    assert 0 < two_phase.eta_c < 1
    assert 0 < two_phase.Pt < P0


def test_positive_gc(two_phase):
    assert two_phase.Gc > 0


def test_N_bounds(two_phase):
    assert 0 <= two_phase.N <= 1
    assert hf_N_original(0.14) == 1
    assert hf_N_original(0.20) == 1


def test_eq29_vs_beta(two_phase):
    assert abs(two_phase.gc2_eq29 - two_phase.gc2_beta) / two_phase.gc2_eq29 < 1e-6


def test_root_residual(two_phase):
    assert abs(two_phase.residual) < 1e-8


def test_vapor_limit(solver):
    result = solver.solve(P0, x0=1)
    expected = (2 / (result.gamma + 1)) ** (result.gamma / (result.gamma - 1))
    assert result.branch == "saturated_vapor_gas_limit"
    assert result.n == result.gamma
    assert result.eta_c == pytest.approx(expected, rel=1e-12)
    assert result.Gc > 0


def test_saturation_derivative(solver, two_phase):
    slopes = [solver.dsf_dP_sat(two_phase.Pt, relative_step=r)
              for r in (1e-4, 1e-5, 1e-6)]
    assert min(slopes) > 0
    assert (max(slopes) - min(slopes)) / slopes[1] < 1e-3


def test_liquid_branch_no_x_epsilon(solver):
    result = solver.solve(P0, x0=0)
    assert result.branch == "saturated_liquid"
    assert result.x0 == 0
    assert result.vg0 is None and result.beta is None
    assert abs(result.residual) < 1e-8
    assert 0 < result.eta_c < 1


def test_subcooled_PT_and_PH(solver):
    by_T = solver.solve(P0, T0=480.0)
    upstream = solver.properties.state_PT(P0, 480.0)
    by_h = solver.solve(P0, h0=upstream.h)
    assert by_T.branch == "subcooled_liquid"
    assert by_T.Gc == pytest.approx(by_h.Gc, rel=1e-7)
    assert by_T.x_eq_t > 0


@pytest.mark.parametrize(
    "pressure_mpa,temperature_c,expected_eta",
    [
        (0.503, 81.3, 0.0991170203),
        (0.506, 25.0, 0.0062607939),
        (0.999, 130.2, 0.2690163671),
        (1.996, 13.0, 0.0007496726),
    ],
)
def test_subcooled_root_close_to_flash_boundary(
    pressure_mpa, temperature_c, expected_eta,
):
    # These roots were skipped when only the fixed 240-point scan was used.
    solver = HF1971Solver(config=HF1971Config(scan_points=40))
    result = solver.solve(pressure_mpa * 1e6, T0=temperature_c + 273.15)
    assert result.branch == "subcooled_liquid"
    assert result.eta_c == pytest.approx(expected_eta, rel=1e-6)
    assert result.x_eq_t > 0
    assert result.N > 0
    assert abs(result.residual) < solver.config.root_residual_tolerance


def test_invalid_beta():
    kwargs = dict(x0=0.01, vl0=0.001, vgt=0.1, n=1.2, N=0,
                  Pt=1e6, sgE=7000, slE=2000, dslE_dP=1e-4,
                  cpg=1e8, gamma=1.4, sg0=7000, sl0=2000)
    with pytest.raises(HFPhysicalError, match="beta"):
        beta_hf(**kwargs)


def test_no_LD_in_baseline():
    assert "L_D" not in inspect.signature(HF1971Solver.solve).parameters
    assert "L_over_D" not in inspect.signature(HF1971Solver.solve).parameters


def test_orifice_only_for_upstream_two_phase(solver):
    nozzle = solver.solve(P0, x0=0.01)
    orifice = solver.solve(P0, x0=0.01, geometry="orifice_short_tube")
    assert orifice.Gc < nozzle.Gc
    assert abs(orifice.residual) < 1e-8
    with pytest.raises(NotImplementedError):
        solver.solve(P0, x0=0, geometry="orifice_short_tube")


def test_local_n_and_overall_gamma_are_distinct(two_phase):
    assert two_phase.n < two_phase.gamma
    assert two_phase.vg_t == pytest.approx(
        two_phase.vg0 * two_phase.eta_c ** (-1 / two_phase.gamma)
    )


def test_equation_28_sign():
    n = polytropic_exponent_n(0.02, 4200, 3000, 1.3)
    assert vapor_entropy_derivative(1e6, 3000, n, 1.3) < 0


def test_N_override_is_diagnostic(solver):
    proposed = solver.solve(P0, x0=0.01)
    frozen = solver.solve(P0, x0=0.01, N_override=0)
    equilibrium = solver.solve(P0, x0=0.01, N_override=1)
    assert equilibrium.Gc < proposed.Gc < frozen.Gc
    assert proposed.N != frozen.N != equilibrium.N
    assert any("diagnostic" in note for note in frozen.warnings)


def test_invalid_gc2_denominator():
    with pytest.raises(HFPhysicalError, match="Eq. \\(29\\)"):
        gc2_eq29(x0=0.1, vgt=0.1, vl0=0.001, n=1.1, Pt=1e6,
                 N=0, sgE=7000, slE=2000, dslE_dP=1e-4,
                 cpg=1e8, gamma=1.4, sg0=7000, sl0=2000)


def test_mass_flow_wrapper():
    assert mass_flow_from_flux(2000, 0.01, Cd=0.8) == pytest.approx(16)
    assert math.isfinite(mass_flow_from_flux(0, 0))
