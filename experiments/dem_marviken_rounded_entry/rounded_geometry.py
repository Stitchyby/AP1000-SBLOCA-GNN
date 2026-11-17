"""Marviken rounded-entry nozzle geometry for the one-dimensional DEM.

The Marviken MXC-301 geometry table defines ``L`` as the constant-diameter
test-section length.  The rounded entrance upstream of that section is
therefore included explicitly here as an additional segment of axial height
``entrance_height``.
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
class RoundedEntranceTubeGeometry:
    """Circular-arc contraction followed by a constant-diameter tube.

    The circular arc is tangent to the constant-diameter wall at
    ``z=entrance_height``.  For the standard Marviken entrances,
    ``entrance_height == entrance_radius == diameter / 2``.  The 500 mm
    nozzles use the reported truncated arc, ``height=225 mm, radius=250 mm``.

    An exact quarter circle has an infinite ``dr/dz`` at its upstream plane.
    A very short cubic-Hermite patch makes the axial ODE regular while matching
    both the exact radius and slope at the end of the patch.  The patch size is
    exposed so convergence can be checked.
    """

    straight_length: float
    diameter: float
    entrance_height: float
    entrance_radius: float
    regularization_fraction: float = 1.0e-4

    def __post_init__(self) -> None:
        values = (
            self.straight_length,
            self.diameter,
            self.entrance_height,
            self.entrance_radius,
            self.regularization_fraction,
        )
        if not all(math.isfinite(value) for value in values):
            raise ValueError("geometry values must be finite")
        if min(values) <= 0.0:
            raise ValueError("geometry values must be positive")
        if self.entrance_height > self.entrance_radius:
            raise ValueError("entrance height cannot exceed circular-arc radius")
        if self.regularization_fraction >= 0.05:
            raise ValueError("regularization patch must remain local to the inlet")

    @property
    def length(self) -> float:
        return self.entrance_height + self.straight_length

    @property
    def throat_area(self) -> float:
        return math.pi * self.diameter**2 / 4.0

    @property
    def inlet_radius(self) -> float:
        radius = self.diameter / 2.0
        radicand = self.entrance_radius**2 - self.entrance_height**2
        return radius + self.entrance_radius - math.sqrt(max(radicand, 0.0))

    @property
    def inlet_area(self) -> float:
        return math.pi * self.inlet_radius**2

    @property
    def area_ratio(self) -> float:
        """Ratio A_inlet/A_constant used to convert the PIF flux basis."""

        return self.inlet_area / self.throat_area

    def _exact_radius_and_slope(self, z: float) -> tuple[float, float]:
        tube_radius = self.diameter / 2.0
        dz = z - self.entrance_height
        root = math.sqrt(max(self.entrance_radius**2 - dz**2, 0.0))
        radius = tube_radius + self.entrance_radius - root
        slope = dz / root if root > 0.0 else -math.inf
        return radius, slope

    def _regularized_radius_and_slope(self, z: float) -> tuple[float, float]:
        patch = self.regularization_fraction * self.entrance_height
        if z >= patch:
            return self._exact_radius_and_slope(z)

        radius_0 = self.inlet_radius
        radius_1, slope_1 = self._exact_radius_and_slope(patch)
        xi = min(max(z / patch, 0.0), 1.0)

        # Cubic Hermite interpolation.  The zero upstream slope removes only
        # the coordinate singularity of the exact arc at the inlet plane.
        h00 = 2.0 * xi**3 - 3.0 * xi**2 + 1.0
        h10 = xi**3 - 2.0 * xi**2 + xi
        h01 = -2.0 * xi**3 + 3.0 * xi**2
        h11 = xi**3 - xi**2
        radius = h00 * radius_0 + h01 * radius_1 + h11 * patch * slope_1

        dh00 = 6.0 * xi**2 - 6.0 * xi
        dh10 = 3.0 * xi**2 - 4.0 * xi + 1.0
        dh01 = -6.0 * xi**2 + 6.0 * xi
        dh11 = 3.0 * xi**2 - 2.0 * xi
        slope = (dh00 * radius_0 + dh01 * radius_1) / patch + dh10 * 0.0 + dh11 * slope_1
        return radius, slope

    def at(self, z: float) -> GeometryPoint:
        z_local = min(max(float(z), 0.0), self.length)
        if z_local >= self.entrance_height:
            radius = self.diameter / 2.0
            dr_dz = 0.0
        else:
            radius, dr_dz = self._regularized_radius_and_slope(z_local)
        area = math.pi * radius**2
        perimeter = 2.0 * math.pi * radius
        return GeometryPoint(
            area=area,
            perimeter=perimeter,
            hydraulic_diameter=2.0 * radius,
            darea_dz=2.0 * math.pi * radius * dr_dz,
        )

