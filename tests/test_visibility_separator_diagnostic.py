import math

import pytest

from src.visibility_separator_diagnostic import (
    build_separator_diagnostic_grid,
    build_vertical_scan_diagnostic,
    compute_separator_formula_values,
    estimate_vertical_limit_scan_from_triplet,
)


def _section(index=0):
    return {
        "index": index,
        "time_utc": __import__("datetime").datetime(2016, 1, 10, 14, 21, tzinfo=__import__("datetime").timezone.utc),
        "lat2_deg": 60.0,
        "lat0_deg": 30.0,
        "lat1_deg": 0.0,
        "lon2_deg_360": 10.0,
        "lon0_deg_360": 20.0,
        "lon1_deg_360": 30.0,
    }


def test_compute_separator_formula_values_returns_expected_roles_and_deltas():
    row = compute_separator_formula_values(_section())

    assert row["section_index"] == 0
    assert row["upper"]["interpreted_role"] == "upper_visibility_limit"
    assert row["best"]["interpreted_role"] == "best_visibility_point"
    assert row["lower"]["interpreted_role"] == "lower_visibility_limit"
    assert row["upper_delta_lat_from_best"] == pytest.approx(30.0)
    assert row["lower_delta_lat_from_best"] == pytest.approx(30.0)
    assert row["upper_lower_span"] == pytest.approx(60.0)


def test_build_separator_diagnostic_grid_matches_section_count():
    grid = build_separator_diagnostic_grid([_section(0), _section(1)])

    assert len(grid) == 2
    assert [row["section_index"] for row in grid] == [0, 1]


def test_estimate_vertical_limit_scan_from_triplet_samples_lower_center_upper():
    points = estimate_vertical_limit_scan_from_triplet(_section(), samples=41)

    assert len(points) == 41
    assert points[0] == pytest.approx((30.0, 0.0))
    assert points[len(points) // 2] == pytest.approx((20.0, 30.0))
    assert points[-1] == pytest.approx((10.0, 60.0))
    for lon, lat in points:
        assert math.isfinite(lon)
        assert math.isfinite(lat)
        assert -90.0 <= lat <= 90.0


def test_build_vertical_scan_diagnostic_returns_rows():
    rows = build_vertical_scan_diagnostic([_section(0), _section(1)], samples_per_section=11)

    assert len(rows) == 2
    assert all(len(row["samples"]) == 11 for row in rows)


def test_vertical_scan_rejects_too_few_samples():
    with pytest.raises(ValueError):
        estimate_vertical_limit_scan_from_triplet(_section(), samples=2)
