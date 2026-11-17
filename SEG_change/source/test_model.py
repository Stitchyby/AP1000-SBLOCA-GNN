from __future__ import annotations

import math

import pytest

from model import B_HENRY, henry_N, length_factor, quality_derivative_multiplier


def test_requested_derivative_multipliers_below_boundary() -> None:
    xE = 0.03
    N = henry_N(xE)
    F = length_factor(3.335, 1.0)
    assert N == pytest.approx(0.6)
    assert quality_derivative_multiplier("SEG-0", xE=xE, N=N, F_L=F) == pytest.approx(N)
    assert quality_derivative_multiplier("SEG-A", xE=xE, N=N, F_L=F) == pytest.approx(F * N)
    assert quality_derivative_multiplier("SEG-B", xE=xE, N=N, F_L=F) == pytest.approx(2.0 * F * N)


def test_requested_derivative_multipliers_at_and_above_boundary() -> None:
    for xE in (0.05, 0.08):
        N = henry_N(xE)
        F = 0.4
        assert N == pytest.approx(1.0)
        assert quality_derivative_multiplier("SEG-A", xE=xE, N=N, F_L=F) == pytest.approx(F)
        assert quality_derivative_multiplier("SEG-B", xE=xE, N=N, F_L=F) == pytest.approx(F)


def test_quality_is_continuous_but_seg_b_derivative_is_not_at_005() -> None:
    eps = 1e-9
    F = 1.0 - math.exp(-B_HENRY * 10.0)
    left = 20.0 * (0.05 - eps) ** 2 * F
    right = (0.05 + eps) * F
    assert left == pytest.approx(right, abs=5e-8)
    m_left = quality_derivative_multiplier(
        "SEG-B", xE=0.05 - eps, N=henry_N(0.05 - eps), F_L=F
    )
    m_right = quality_derivative_multiplier(
        "SEG-B", xE=0.05 + eps, N=henry_N(0.05 + eps), F_L=F
    )
    assert m_left / m_right == pytest.approx(2.0, rel=1e-6)


def test_length_factor_limits() -> None:
    assert length_factor(0.0, 0.01) == 0.0
    assert 0.0 < length_factor(0.1, 0.01) < 1.0
