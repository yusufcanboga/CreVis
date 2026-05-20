from datetime import datetime, timezone
import math

from src.adaptive_apex_sections import (
    DEFAULT_APEX_MINUTES,
    build_adaptive_apex_offsets_minutes,
    generate_adaptive_apex_sections,
)
from src.reference_first_visibility import find_first_visibility_by_elongation_threshold


def test_build_adaptive_apex_offsets_default():
    offsets = build_adaptive_apex_offsets_minutes()

    assert offsets[:11] == list(DEFAULT_APEX_MINUTES)
    assert 0 in offsets
    assert len(offsets) == len(set(offsets))
    assert offsets == sorted(offsets)
    assert 120 in offsets
    assert 720 in offsets


def test_build_adaptive_apex_offsets_filters_to_duration():
    offsets = build_adaptive_apex_offsets_minutes(duration_hours=1)

    assert max(offsets) <= 60
    assert 60 in offsets
    assert 120 not in offsets


def test_generate_adaptive_apex_sections_builds_expected_count_and_order():
    first = find_first_visibility_by_elongation_threshold(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc)
    )
    offsets = build_adaptive_apex_offsets_minutes(duration_hours=12)

    sections = generate_adaptive_apex_sections(
        first["time_utc"],
        duration_hours=12,
        regular_interval_minutes=60,
        apex_minutes=DEFAULT_APEX_MINUTES,
    )

    assert len(sections) == len(offsets)
    assert [section["offset_minutes"] for section in sections] == offsets
    times = [section["time_utc"] for section in sections]
    assert times == sorted(times)


def test_generate_adaptive_apex_sections_outputs_finite_coordinates():
    first = find_first_visibility_by_elongation_threshold(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc)
    )

    sections = generate_adaptive_apex_sections(first["time_utc"], duration_hours=1)

    for section in sections:
        for key in ("lat2_deg", "lat0_deg", "lat1_deg", "lon2_deg_360", "lon0_deg_360", "lon1_deg_360"):
            assert math.isfinite(float(section[key]))
