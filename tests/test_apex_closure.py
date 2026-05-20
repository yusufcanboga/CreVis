import math

from src.apex_closure import (
    estimate_apex_from_upper_lower,
    estimate_tangent_from_tail,
    line_intersection,
    quadratic_or_cubic_apex_cap,
)


def test_estimate_tangent_from_tail_for_linear_points():
    tangent = estimate_tangent_from_tail([(0.0, 0.0), (3.0, 4.0), (6.0, 8.0)])

    assert math.isclose(tangent[0], 0.6)
    assert math.isclose(tangent[1], 0.8)


def test_line_intersection_finds_simple_crossing():
    intersection = line_intersection((0.0, 0.0), (1.0, 1.0), (0.0, 2.0), (1.0, -1.0))

    assert intersection is not None
    assert math.isclose(intersection[0], 1.0)
    assert math.isclose(intersection[1], 1.0)


def test_line_intersection_returns_none_for_parallel_lines():
    assert line_intersection((0.0, 0.0), (1.0, 1.0), (0.0, 1.0), (1.0, 1.0)) is None


def test_estimate_apex_from_upper_lower_simple_v_shape():
    upper = [(0.0, 2.0), (1.0, 1.5), (2.0, 1.0)]
    lower = [(0.0, -2.0), (1.0, -1.5), (2.0, -1.0)]

    apex, method = estimate_apex_from_upper_lower(upper, lower, tail_count=2)

    assert method == "intersection"
    assert math.isclose(apex[0], 4.0)
    assert math.isclose(apex[1], 0.0)


def test_quadratic_or_cubic_apex_cap_preserves_ends_and_is_finite():
    points = quadratic_or_cubic_apex_cap(
        (0.0, 1.0),
        (1.0, 1.0),
        (2.0, 0.0),
        (1.0, -1.0),
        (0.0, -1.0),
        samples=12,
    )

    assert points[0] == (0.0, 1.0)
    assert points[-1] == (0.0, -1.0)
    assert len(points) > 2
    for lon, lat in points:
        assert math.isfinite(lon)
        assert math.isfinite(lat)
        assert -90.0 <= lat <= 90.0
