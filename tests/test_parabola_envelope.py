import math

from src.parabola_envelope import (
    build_longitude_binned_envelope,
    build_parabola_envelope_boundary,
    collect_parabola_sample_points,
)


def _sample_grid():
    return [
        {
            "section_index": 0,
            "samples": [(0.1, 1.0), (0.5, -1.0), (1.8, 3.0)],
        },
        {
            "section_index": 1,
            "samples": [(0.2, 2.0), (2.2, -4.0), (2.8, 4.0)],
        },
    ]


def _mock_sections():
    return [
        {
            "index": 0,
            "time_utc": None,
            "lon2_deg_360": 0.0,
            "lat2_deg": 10.0,
            "lon0_deg_360": 1.0,
            "lat0_deg": 0.0,
            "lon1_deg_360": 0.0,
            "lat1_deg": -10.0,
        },
        {
            "index": 1,
            "time_utc": None,
            "lon2_deg_360": 3.0,
            "lat2_deg": 11.0,
            "lon0_deg_360": 4.0,
            "lat0_deg": 1.0,
            "lon1_deg_360": 3.0,
            "lat1_deg": -11.0,
        },
    ]


def test_collect_parabola_sample_points_flattens_grid():
    points = collect_parabola_sample_points(_sample_grid())

    assert len(points) == 6
    assert points[0]["section_index"] == 0
    assert points[0]["sample_index"] == 0
    assert points[0]["role"] == "sample"


def test_build_longitude_binned_envelope_selects_max_min_latitudes():
    envelope = build_longitude_binned_envelope(_sample_grid(), lon_bin_degrees=2.0)

    assert envelope["upper"] == [(1.8, 3.0), (2.8, 4.0)]
    assert envelope["lower"] == [(0.5, -1.0), (2.2, -4.0)]


def test_lon_bin_size_can_change_envelope_point_count():
    coarse = build_longitude_binned_envelope(_sample_grid(), lon_bin_degrees=3.0)
    fine = build_longitude_binned_envelope(_sample_grid(), lon_bin_degrees=1.0)

    assert len(fine["upper"]) >= len(coarse["upper"])


def test_envelope_outputs_are_finite_and_ordered_by_latitude():
    envelope = build_longitude_binned_envelope(_sample_grid(), lon_bin_degrees=2.0)

    assert envelope["upper"]
    assert envelope["lower"]
    for upper, lower in zip(envelope["upper"], envelope["lower"]):
        assert upper[1] >= lower[1]
    for points in envelope.values():
        for lon, lat in points:
            assert math.isfinite(lon)
            assert math.isfinite(lat)
            assert -90.0 <= lat <= 90.0


def test_build_parabola_envelope_boundary_from_sections():
    envelope = build_parabola_envelope_boundary(
        _mock_sections(),
        samples_per_section=21,
        lon_bin_degrees=2.0,
    )

    assert envelope["upper"]
    assert envelope["lower"]
