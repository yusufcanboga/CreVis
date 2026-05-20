import math
from datetime import datetime, timezone

import pytest

from src.dense_legacy_sections import build_dense_legacy_sections
from src.geojson_exporter import LEGACY_AS_EAST, legacy_lon_to_geojson_lon
from src.nose_cap import (
    build_multi_section_nose_cap,
    build_parabolic_nose_cap,
    quadratic_bezier,
)


def test_quadratic_bezier_preserves_first_and_last_points():
    p0 = (0.0, 0.0)
    p1 = (5.0, 10.0)
    p2 = (10.0, 0.0)

    points = quadratic_bezier(p0, p1, p2, samples=8)
    assert points[0] == p0
    assert points[-1] == p2


def test_quadratic_bezier_samples_increase_point_count():
    p0 = (0.0, 0.0)
    p1 = (5.0, 10.0)
    p2 = (10.0, 0.0)

    assert len(quadratic_bezier(p0, p1, p2, samples=12)) > len(
        quadratic_bezier(p0, p1, p2, samples=4)
    )


def test_quadratic_bezier_control_point_affects_curve():
    flat = quadratic_bezier((0.0, 0.0), (5.0, 0.0), (10.0, 0.0), samples=4)
    curved = quadratic_bezier((0.0, 0.0), (5.0, 10.0), (10.0, 0.0), samples=4)

    assert curved[2][1] > flat[2][1]


def test_nose_cap_outputs_finite_latitudes_in_range():
    points = build_parabolic_nose_cap((0.0, -80.0), (10.0, 120.0), (20.0, -80.0))

    for lon, lat in points:
        assert math.isfinite(lon)
        assert math.isfinite(lat)
        assert -90.0 <= lat <= 90.0


def test_multi_section_nose_cap_builds_for_two_and_three_sections():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )

    two_section = build_multi_section_nose_cap(sections, nose_section_count=2, samples=8)
    three_section = build_multi_section_nose_cap(sections, nose_section_count=3, samples=8)

    assert two_section
    assert three_section
    assert len(three_section) > len(two_section)


def test_multi_section_nose_cap_preserves_window_start_and_end():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    nose_section_count = 3

    points = build_multi_section_nose_cap(
        sections,
        nose_section_count=nose_section_count,
        samples=8,
        longitude_convention=LEGACY_AS_EAST,
    )
    expected_first_section = sections[nose_section_count - 1]
    expected_last_section = sections[nose_section_count - 1]
    expected_first = (
        legacy_lon_to_geojson_lon(float(expected_first_section["lon2_deg_360"]), LEGACY_AS_EAST),
        float(expected_first_section["lat2_deg"]),
    )
    expected_last = (
        legacy_lon_to_geojson_lon(float(expected_last_section["lon1_deg_360"]), LEGACY_AS_EAST),
        float(expected_last_section["lat1_deg"]),
    )

    assert points[0] == expected_first
    assert points[-1] == expected_last


def test_multi_section_nose_cap_rejects_insufficient_sections():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=1,
    )

    with pytest.raises(ValueError):
        build_multi_section_nose_cap(sections[:2], nose_section_count=3)


def test_multi_section_nose_cap_outputs_finite_latitudes_in_range():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    points = build_multi_section_nose_cap(sections, nose_section_count=3, samples=12)

    for lon, lat in points:
        assert math.isfinite(lon)
        assert math.isfinite(lat)
        assert -90.0 <= lat <= 90.0
