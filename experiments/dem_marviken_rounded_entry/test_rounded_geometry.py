from __future__ import annotations

import math

from rounded_geometry import RoundedEntranceTubeGeometry


def test_standard_marviken_arc_has_expected_areas() -> None:
    geometry = RoundedEntranceTubeGeometry(0.290, 0.300, 0.150, 0.150)
    assert math.isclose(geometry.length, 0.440)
    assert math.isclose(2.0 * geometry.inlet_radius, 0.600)
    assert math.isclose(geometry.area_ratio, 4.0)
    assert math.isclose(geometry.at(geometry.entrance_height).hydraulic_diameter, 0.300)
    assert geometry.at(geometry.entrance_height).darea_dz == 0.0


def test_truncated_500_mm_arc_matches_reported_dimensions() -> None:
    geometry = RoundedEntranceTubeGeometry(0.166, 0.500, 0.225, 0.250)
    expected_inlet_radius = 0.250 + 0.250 - math.sqrt(0.250**2 - 0.225**2)
    assert math.isclose(geometry.inlet_radius, expected_inlet_radius)
    assert geometry.inlet_area > geometry.throat_area


def test_geometry_contracts_monotonically_and_is_regular() -> None:
    geometry = RoundedEntranceTubeGeometry(0.590, 0.200, 0.100, 0.100)
    points = [geometry.at(geometry.length * i / 1000.0) for i in range(1001)]
    assert all(math.isfinite(point.darea_dz) for point in points)
    assert all(a.area >= b.area for a, b in zip(points, points[1:]))
    assert all(point.darea_dz <= 1e-12 for point in points)

