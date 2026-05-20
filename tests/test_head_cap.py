import math

from src.head_cap import build_rounded_head_cap, cubic_bezier


def test_cubic_bezier_preserves_first_and_last_points():
    p0 = (0.0, 1.0)
    p1 = (1.0, 1.0)
    p2 = (1.0, -1.0)
    p3 = (0.0, -1.0)

    points = cubic_bezier(p0, p1, p2, p3, samples=12)

    assert points[0] == p0
    assert points[-1] == p3


def test_rounded_head_cap_preserves_upper_and_lower():
    upper0 = (0.0, 10.0)
    center0 = (5.0, 0.0)
    lower0 = (0.0, -10.0)

    points = build_rounded_head_cap(upper0, center0, lower0, samples=12)

    assert points[0] == upper0
    assert points[-1] == lower0


def test_rounded_head_cap_samples_increase_point_count():
    upper0 = (0.0, 10.0)
    center0 = (5.0, 0.0)
    lower0 = (0.0, -10.0)

    assert len(build_rounded_head_cap(upper0, center0, lower0, samples=24)) > len(
        build_rounded_head_cap(upper0, center0, lower0, samples=8)
    )


def test_rounded_head_cap_outputs_finite_latitudes_in_range():
    points = build_rounded_head_cap((0.0, -95.0), (5.0, 120.0), (10.0, 80.0))

    for lon, lat in points:
        assert math.isfinite(lon)
        assert math.isfinite(lat)
        assert -90.0 <= lat <= 90.0
