import math

from src.tangent_head_closure import (
    build_tangent_head_closure,
    clamp_point_to_radius,
    cubic_bezier,
    estimate_head_tangent,
    normalize_vector,
)


def test_normalize_vector_handles_zero_vector():
    assert normalize_vector((0.0, 0.0)) == (0.0, 0.0)


def test_clamp_point_to_radius_clamps_far_point():
    point = clamp_point_to_radius((10.0, 0.0), (0.0, 0.0), 3.0)

    assert math.isclose(point[0], 3.0)
    assert math.isclose(point[1], 0.0)


def test_cubic_bezier_preserves_first_and_last_points():
    points = cubic_bezier((0.0, 1.0), (1.0, 1.0), (1.0, -1.0), (0.0, -1.0))

    assert points[0] == (0.0, 1.0)
    assert points[-1] == (0.0, -1.0)


def test_estimate_head_tangent_uses_average_tail_direction():
    tangent = estimate_head_tangent((0.0, 0.0), (2.0, 0.0), (4.0, 0.0))

    assert tangent == (-1.0, 0.0)


def test_tangent_head_closure_preserves_upper_and_lower():
    points = build_tangent_head_closure(
        (0.0, 1.0),
        (1.0, 1.2),
        (2.0, 1.4),
        (0.0, 0.0),
        (0.0, -1.0),
        (1.0, -1.2),
        (2.0, -1.4),
    )

    assert points[0] == (0.0, 1.0)
    assert points[-1] == (0.0, -1.0)


def test_tangent_head_closure_outputs_finite_points_and_sample_count_increases():
    short = build_tangent_head_closure(
        (0.0, 1.0),
        (1.0, 1.2),
        (2.0, 1.4),
        (0.0, 0.0),
        (0.0, -1.0),
        (1.0, -1.2),
        (2.0, -1.4),
        samples=8,
    )
    long = build_tangent_head_closure(
        (0.0, 1.0),
        (1.0, 1.2),
        (2.0, 1.4),
        (0.0, 0.0),
        (0.0, -1.0),
        (1.0, -1.2),
        (2.0, -1.4),
        samples=24,
    )

    assert len(long) > len(short)
    for lon, lat in long:
        assert math.isfinite(lon)
        assert math.isfinite(lat)
        assert -90.0 <= lat <= 90.0


def test_tangent_head_closure_tangent_scale_changes_shape():
    small = build_tangent_head_closure(
        (0.0, 1.0),
        (1.0, 1.0),
        (2.0, 1.0),
        (0.0, 0.0),
        (0.0, -1.0),
        (1.0, -1.0),
        (2.0, -1.0),
        tangent_scale=0.05,
    )
    large = build_tangent_head_closure(
        (0.0, 1.0),
        (1.0, 1.0),
        (2.0, 1.0),
        (0.0, 0.0),
        (0.0, -1.0),
        (1.0, -1.0),
        (2.0, -1.0),
        tangent_scale=0.6,
    )

    assert small[len(small) // 3] != large[len(large) // 3]


def test_tangent_head_closure_nose_forward_scale_changes_shape():
    small = build_tangent_head_closure(
        (0.0, 1.0),
        (1.0, 1.0),
        (2.0, 1.0),
        (0.0, 0.0),
        (0.0, -1.0),
        (1.0, -1.0),
        (2.0, -1.0),
        nose_forward_scale=0.05,
    )
    large = build_tangent_head_closure(
        (0.0, 1.0),
        (1.0, 1.0),
        (2.0, 1.0),
        (0.0, 0.0),
        (0.0, -1.0),
        (1.0, -1.0),
        (2.0, -1.0),
        nose_forward_scale=0.7,
    )

    assert small[len(small) // 2] != large[len(large) // 2]


def test_tangent_head_closure_stays_within_max_radius():
    center = (0.0, 0.0)
    upper = (0.0, 1.0)
    lower = (0.0, -1.0)
    max_radius_factor = 1.8
    points = build_tangent_head_closure(
        upper,
        (10.0, 10.0),
        (20.0, 20.0),
        center,
        lower,
        (10.0, -10.0),
        (20.0, -20.0),
        tangent_scale=4.0,
        nose_forward_scale=4.0,
        max_radius_factor=max_radius_factor,
    )
    max_radius = math.dist(upper, lower) * max_radius_factor

    assert all(math.dist(point, center) <= max_radius + 1e-9 for point in points)
