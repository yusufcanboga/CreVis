import math

from src.soft_head import (
    build_soft_head_cap,
    closest_point_to_lines_least_squares,
    cubic_bezier,
    estimate_head_tangent,
    estimate_soft_head_point,
    normalize_vector,
)


def test_normalize_vector_handles_zero_vector():
    assert normalize_vector((0.0, 0.0)) == (0.0, 0.0)


def test_estimate_head_tangent_uses_reverse_of_initial_trajectory():
    p0, direction = estimate_head_tangent([(0.0, 0.0), (2.0, 0.0), (4.0, 0.0)])

    assert p0 == (0.0, 0.0)
    assert direction == (-1.0, 0.0)


def test_closest_point_to_lines_finds_common_intersection():
    point = closest_point_to_lines_least_squares(
        [
            ((0.0, 0.0), (1.0, 1.0)),
            ((0.0, 2.0), (1.0, -1.0)),
            ((1.0, 0.0), (0.0, 1.0)),
        ]
    )

    assert point is not None
    assert math.isclose(point[0], 1.0, abs_tol=1e-9)
    assert math.isclose(point[1], 1.0, abs_tol=1e-9)


def test_closest_point_to_lines_returns_none_for_degenerate_parallel_system():
    point = closest_point_to_lines_least_squares(
        [
            ((0.0, 0.0), (1.0, 0.0)),
            ((0.0, 1.0), (1.0, 0.0)),
        ]
    )

    assert point is None


def test_estimate_soft_head_point_builds_synthetic_head():
    upper = [(0.0, 1.0), (2.0, 1.5), (4.0, 2.0)]
    center = [(0.0, 0.0), (2.0, 0.0), (4.0, 0.0)]
    lower = [(0.0, -1.0), (2.0, -1.5), (4.0, -2.0)]

    point, method = estimate_soft_head_point(upper, center, lower)

    assert method in {"least_squares_three_tangent", "center_tangent_fallback"}
    assert math.isfinite(point[0])
    assert math.isfinite(point[1])


def test_cubic_bezier_preserves_endpoints():
    points = cubic_bezier((0.0, 0.0), (1.0, 1.0), (2.0, 1.0), (3.0, 0.0))

    assert points[0] == (0.0, 0.0)
    assert points[-1] == (3.0, 0.0)


def test_soft_head_cap_preserves_upper_and_lower_and_samples_increase():
    short = build_soft_head_cap(
        (0.0, 1.0),
        (1.0, 1.2),
        (-1.0, 0.0),
        (-2.0, 0.0),
        (0.0, -1.0),
        (1.0, -1.2),
        samples=12,
    )
    long = build_soft_head_cap(
        (0.0, 1.0),
        (1.0, 1.2),
        (-1.0, 0.0),
        (-2.0, 0.0),
        (0.0, -1.0),
        (1.0, -1.2),
        samples=32,
    )

    assert short[0] == (0.0, 1.0)
    assert short[-1] == (0.0, -1.0)
    assert len(long) > len(short)
    for lon, lat in long:
        assert math.isfinite(lon)
        assert math.isfinite(lat)
        assert -90.0 <= lat <= 90.0
