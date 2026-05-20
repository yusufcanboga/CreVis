from datetime import datetime, timezone

import pytest

from src.dense_legacy_sections import build_dense_legacy_sections
from src.local_longitude_frame import (
    max_adjacent_lon_jump,
    normalize_lon_180,
    unwrap_lon_near,
    unwrap_points_near_reference,
    unwrap_sections_for_local_head,
)


def test_normalize_lon_180_basic_values():
    assert normalize_lon_180(0.0) == pytest.approx(0.0)
    assert normalize_lon_180(181.0) == pytest.approx(-179.0)
    assert normalize_lon_180(350.0) == pytest.approx(-10.0)
    assert normalize_lon_180(-181.0) == pytest.approx(179.0)


def test_unwrap_lon_near_dateline_examples():
    assert unwrap_lon_near(-153.0, 176.0) == pytest.approx(207.0)
    assert unwrap_lon_near(176.0, -162.0) == pytest.approx(-184.0)


def test_unwrap_points_near_reference_keeps_points_local():
    points = [(176.0, 1.0), (-153.0, 2.0), (-170.0, 3.0)]

    unwrapped = unwrap_points_near_reference(points, 176.0)

    assert unwrapped[1][0] == pytest.approx(207.0)
    assert max_adjacent_lon_jump(unwrapped) <= 40.0


def test_max_adjacent_lon_jump():
    assert max_adjacent_lon_jump([(0.0, 0.0), (5.0, 1.0), (-20.0, 2.0)]) == pytest.approx(25.0)
    assert max_adjacent_lon_jump([(0.0, 0.0)]) == pytest.approx(0.0)


def test_unwrap_sections_for_local_head_builds_raw_and_local_rows():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )

    rows = unwrap_sections_for_local_head(sections, reference="center0", count=4)

    assert len(rows) == 4
    first = rows[0]
    assert "raw_upper" in first
    assert "upper" in first
    assert "raw_center" in first
    assert "center" in first
    assert "raw_lower" in first
    assert "lower" in first
    assert first["reference_lon"] == pytest.approx(first["raw_center"][0])
