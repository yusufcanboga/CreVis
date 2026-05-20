import math

from src.local_head_cap import build_local_head_cap, clamp_point_to_radius, cubic_bezier


def test_clamp_point_to_radius_clamps_far_point():
    point = clamp_point_to_radius((10.0, 0.0), (0.0, 0.0), 2.0)

    assert math.isclose(point[0], 2.0)
    assert math.isclose(point[1], 0.0)


def test_cubic_bezier_preserves_first_and_last_points():
    points = cubic_bezier((0.0, 1.0), (1.0, 1.0), (1.0, -1.0), (0.0, -1.0))

    assert points[0] == (0.0, 1.0)
    assert points[-1] == (0.0, -1.0)


def test_local_head_cap_preserves_upper_and_lower():
    points = build_local_head_cap(
        (0.0, 1.0),
        (1.0, 1.1),
        (0.0, 0.0),
        (0.0, -1.0),
        (1.0, -1.1),
    )

    assert points[0] == (0.0, 1.0)
    assert points[-1] == (0.0, -1.0)


def test_local_head_cap_outputs_finite_points_and_sample_count_increases():
    short = build_local_head_cap(
        (0.0, 1.0),
        (1.0, 1.1),
        (0.0, 0.0),
        (0.0, -1.0),
        (1.0, -1.1),
        samples=8,
    )
    long = build_local_head_cap(
        (0.0, 1.0),
        (1.0, 1.1),
        (0.0, 0.0),
        (0.0, -1.0),
        (1.0, -1.1),
        samples=24,
    )

    assert len(long) > len(short)
    for lon, lat in long:
        assert math.isfinite(lon)
        assert math.isfinite(lat)
        assert -90.0 <= lat <= 90.0


def test_local_head_cap_points_stay_within_max_radius():
    center = (0.0, 0.0)
    max_radius_factor = 1.5
    upper = (0.0, 1.0)
    lower = (0.0, -1.0)
    points = build_local_head_cap(
        upper,
        (10.0, 10.0),
        center,
        lower,
        (10.0, -10.0),
        tangent_scale=3.0,
        center_pull=0.0,
        max_radius_factor=max_radius_factor,
    )
    max_radius = math.dist(upper, lower) * max_radius_factor

    assert all(math.dist(point, center) <= max_radius + 1e-9 for point in points)


def test_local_head_cap_tangent_scale_changes_shape():
    small = build_local_head_cap(
        (0.0, 1.0),
        (1.0, 1.0),
        (0.0, 0.0),
        (0.0, -1.0),
        (1.0, -1.0),
        tangent_scale=0.05,
    )
    large = build_local_head_cap(
        (0.0, 1.0),
        (1.0, 1.0),
        (0.0, 0.0),
        (0.0, -1.0),
        (1.0, -1.0),
        tangent_scale=0.5,
    )

    assert small[len(small) // 3] != large[len(large) // 3]


def test_local_head_cap_center_pull_moves_cap_toward_center():
    low_pull = build_local_head_cap(
        (0.0, 1.0),
        (2.0, 1.0),
        (0.0, 0.0),
        (0.0, -1.0),
        (2.0, -1.0),
        center_pull=0.0,
    )
    high_pull = build_local_head_cap(
        (0.0, 1.0),
        (2.0, 1.0),
        (0.0, 0.0),
        (0.0, -1.0),
        (2.0, -1.0),
        center_pull=0.8,
    )

    assert math.dist(high_pull[len(high_pull) // 3], (0.0, 0.0)) < math.dist(
        low_pull[len(low_pull) // 3], (0.0, 0.0)
    )
