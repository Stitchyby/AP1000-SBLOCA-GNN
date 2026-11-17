from __future__ import annotations

import math

from smooth_geometry import SozziSmoothContractionGeometry


def test_endpoints_and_length() -> None:
    geometry = SozziSmoothContractionGeometry(straight_length=0.06345)
    inlet = geometry.at(0.0)
    throat = geometry.at(geometry.contraction_length)
    outlet = geometry.at(geometry.length)
    assert math.isclose(inlet.hydraulic_diameter, 0.0432, rel_tol=0.0, abs_tol=1e-12)
    assert math.isclose(throat.hydraulic_diameter, 0.0127, rel_tol=0.0, abs_tol=1e-12)
    assert math.isclose(outlet.hydraulic_diameter, 0.0127, rel_tol=0.0, abs_tol=1e-12)
    assert math.isclose(geometry.length, 0.10795, rel_tol=0.0, abs_tol=1e-12)
    assert math.isclose(throat.darea_dz, 0.0, rel_tol=0.0, abs_tol=1e-12)


def test_contraction_is_monotone() -> None:
    geometry = SozziSmoothContractionGeometry(straight_length=0.06345)
    areas = [geometry.at(i * geometry.contraction_length / 100.0).area for i in range(101)]
    assert all(a >= b for a, b in zip(areas, areas[1:]))
    assert math.isclose(
        geometry.area_ratio,
        (geometry.inlet_diameter / geometry.throat_diameter) ** 2,
        rel_tol=1e-14,
    )

