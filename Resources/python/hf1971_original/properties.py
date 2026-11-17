"""Replaceable, SI-only water-property boundary for the HF equations."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Protocol

from iapws import IAPWS97


WATER_TRIPLE_PRESSURE_PA = 611.657
WATER_CRITICAL_PRESSURE_PA = 22.064e6


@dataclass(frozen=True)
class WaterState:
    T: float  # K
    h: float  # J/kg
    s: float  # J/(kg K)
    rho: float  # kg/m3
    v: float  # m3/kg
    cp: float  # J/(kg K)
    cv: float  # J/(kg K)


class WaterProperties(Protocol):
    def sat_liquid(self, P: float) -> WaterState: ...
    def sat_vapor(self, P: float) -> WaterState: ...
    def state_PT(self, P: float, T: float) -> WaterState: ...
    def state_PH(self, P: float, h: float) -> WaterState: ...


class IAPWS97WaterProperties:
    """IAPWS-IF97 adapter; only this file knows IAPWS's MPa/kJ units."""

    @staticmethod
    def _check_pressure(P: float) -> None:
        if not math.isfinite(P) or not WATER_TRIPLE_PRESSURE_PA < P < WATER_CRITICAL_PRESSURE_PA:
            raise ValueError("P must lie strictly between water triple and critical pressures")

    @staticmethod
    def _convert(state: IAPWS97) -> WaterState:
        return WaterState(
            T=float(state.T),
            h=float(state.h) * 1e3,
            s=float(state.s) * 1e3,
            rho=float(state.rho),
            v=float(state.v),
            cp=float(state.cp) * 1e3,
            cv=float(state.cv) * 1e3,
        )

    def sat_liquid(self, P: float) -> WaterState:
        self._check_pressure(P)
        return self._convert(IAPWS97(P=P * 1e-6, x=0))

    def sat_vapor(self, P: float) -> WaterState:
        self._check_pressure(P)
        return self._convert(IAPWS97(P=P * 1e-6, x=1))

    def state_PT(self, P: float, T: float) -> WaterState:
        self._check_pressure(P)
        if not math.isfinite(T):
            raise ValueError("T must be finite")
        return self._convert(IAPWS97(P=P * 1e-6, T=T))

    def state_PH(self, P: float, h: float) -> WaterState:
        self._check_pressure(P)
        if not math.isfinite(h):
            raise ValueError("h must be finite")
        return self._convert(IAPWS97(P=P * 1e-6, h=h * 1e-3))
