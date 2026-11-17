"""Explicit Sozzi-Sutherland Nozzle 2 smooth contraction for the DEM.

Hendrickson et al. (2022), Eqs. (10.1)--(10.3), represent the rounded
converging inlet by a sine profile.  The reported Sozzi ``length`` is the
constant-diameter extension after this contraction, while the digitized L/D
labels used by this project include the 3.5D contraction length.
"""

from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class GeometryPoint:
    area: float
    perimeter: float
    hydraulic_diameter: float
    darea_dz: float


@dataclass(frozen=True)
class SozziSmoothContractionGeometry:
    """Sine-profile contraction followed by a constant-diameter tube."""

    straight_length: float
    throat_diameter: float = 0.0127
    inlet_diameter: float = 0.0432
    contraction_length: float = 0.0445

    def __post_init__(self) -> None:
        values = (
            self.straight_length,
            self.throat_diameter,
            self.inlet_diameter,
            self.contraction_length,
        )
        if not all(math.isfinite(value) for value in values):
            raise ValueError("geometry values must be finite")
        if min(values) <= 0.0:
            raise ValueError("geometry values must be positive")
        if self.inlet_diameter <= self.throat_diameter:
            raise ValueError("inlet diameter must exceed throat diameter")

    @property
    def length(self) -> float:
        return self.contraction_length + self.straight_length

    @property
    def inlet_area(self) -> float:
        return math.pi * self.inlet_diameter**2 / 4.0

    @property
    def throat_area(self) -> float:
        return math.pi * self.throat_diameter**2 / 4.0

    @property
    def area_ratio(self) -> float:
        return self.inlet_area / self.throat_area

    @property
    def contraction_depth(self) -> float:
        """One-wall contraction h0 in Eq. (10.1)."""

        return 0.5 * (self.inlet_diameter - self.throat_diameter)

    def at(self, z: float) -> GeometryPoint:
        z_local = min(max(float(z), 0.0), self.length)
        if z_local >= self.contraction_length:
            diameter = self.throat_diameter
            ddiameter_dz = 0.0
        else:
            angle = math.pi * z_local / (2.0 * self.contraction_length)
            diameter = self.inlet_diameter - 2.0 * self.contraction_depth * math.sin(angle)
            ddiameter_dz = (
                -math.pi
                * self.contraction_depth
                / self.contraction_length
                * math.cos(angle)
            )
        area = math.pi * diameter**2 / 4.0
        darea_dz = 0.5 * math.pi * diameter * ddiameter_dz
        return GeometryPoint(
            area=area,
            perimeter=math.pi * diameter,
            hydraulic_diameter=diameter,
            darea_dz=darea_dz,
        )

