import math
from datetime import datetime, timezone

from src.dense_legacy_sections import build_dense_legacy_sections
from src.geojson_exporter import LEGACY_AS_EAST, legacy_lon_to_geojson_lon
from src.parabolic_envelope import (
    build_parabolic_envelope_points,
    section_triplet_to_local_frame,
    smoothstep,
)


def test_smoothstep_reference_values():
    assert smoothstep(0.0) == 0.0
    assert smoothstep(1.0) == 1.0
    assert smoothstep(0.5) == 0.5


def test_section_triplet_to_local_frame_extracts_vectors():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    frame = section_triplet_to_local_frame(sections[0])

    assert {"upper", "center", "lower", "upper_vector", "lower_vector", "width"} <= set(frame)
    assert frame["width"] > 0.0


def test_parabolic_envelope_builds_finite_points_in_range():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    points = build_parabolic_envelope_points(sections)

    assert points
    for lon, lat in points:
        assert math.isfinite(lon)
        assert math.isfinite(lat)
        assert -90.0 <= lat <= 90.0


def test_parabolic_envelope_point_count_is_at_least_raw_dense_boundary():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    raw_count = len(sections) * 2 + 1
    points = build_parabolic_envelope_points(sections, samples_per_section=8)

    assert len(points) >= raw_count


def test_parabolic_envelope_starts_near_section0_center():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    points = build_parabolic_envelope_points(
        sections,
        samples_per_section=1,
        longitude_convention=LEGACY_AS_EAST,
    )
    section0 = sections[0]
    center0 = (
        legacy_lon_to_geojson_lon(float(section0["lon0_deg_360"]), LEGACY_AS_EAST),
        float(section0["lat0_deg"]),
    )

    assert _distance(points[len(sections) - 1], center0) < 1e-9


def test_parabolic_envelope_final_section_approaches_real_upper_and_lower():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    points = build_parabolic_envelope_points(
        sections,
        samples_per_section=1,
        envelope_strength=1.0,
        longitude_convention=LEGACY_AS_EAST,
    )
    final = sections[-1]
    final_upper = (
        _align_lon_to_reference(
            legacy_lon_to_geojson_lon(float(final["lon2_deg_360"]), LEGACY_AS_EAST),
            points[0][0],
        ),
        float(final["lat2_deg"]),
    )
    final_lower = (
        _align_lon_to_reference(
            legacy_lon_to_geojson_lon(float(final["lon1_deg_360"]), LEGACY_AS_EAST),
            points[-1][0],
        ),
        float(final["lat1_deg"]),
    )

    assert _distance(points[0], final_upper) < 1e-9
    assert _distance(points[-1], final_lower) < 1e-9


def _distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _align_lon_to_reference(lon, reference_lon):
    aligned = lon
    while aligned - reference_lon > 180.0:
        aligned -= 360.0
    while aligned - reference_lon < -180.0:
        aligned += 360.0
    return aligned
