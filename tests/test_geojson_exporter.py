import pytest

from src.geojson_exporter import (
    EAST_POSITIVE,
    feature_collection,
    LEGACY_AS_EAST,
    LEGACY_WEST_POSITIVE,
    legacy_lon_to_geojson_lon,
    legacy_lon_west360_to_geojson_east180,
    line_features_dateline_safe,
    lon360_to_180,
    max_linestring_longitude_jump,
    normalize_lon_east_180,
    unwrap_lon_sequence,
)


def test_lon360_to_180_wraps_western_longitude():
    assert lon360_to_180(297.31940) == pytest.approx(-62.68060)


def test_lon360_to_180_keeps_eastern_longitude():
    assert lon360_to_180(40.97273) == pytest.approx(40.97273)


def test_normalize_lon_east_180():
    assert normalize_lon_east_180(190.0) == pytest.approx(-170.0)
    assert normalize_lon_east_180(40.97273) == pytest.approx(40.97273)
    assert normalize_lon_east_180(350.55564) == pytest.approx(-9.44436)


def test_legacy_west_positive_to_geojson_east_positive():
    assert legacy_lon_west360_to_geojson_east180(40.97273) == pytest.approx(-40.97273)
    assert legacy_lon_west360_to_geojson_east180(350.55564) == pytest.approx(9.44436)
    assert legacy_lon_west360_to_geojson_east180(197.79393) == pytest.approx(162.20607)


def test_legacy_lon_to_geojson_lon_conventions():
    assert legacy_lon_to_geojson_lon(40.97273, LEGACY_AS_EAST) == pytest.approx(40.97273)
    assert legacy_lon_to_geojson_lon(40.97273, LEGACY_WEST_POSITIVE) == pytest.approx(-40.97273)
    assert legacy_lon_to_geojson_lon(350.55564, LEGACY_AS_EAST) == pytest.approx(-9.44436)
    assert legacy_lon_to_geojson_lon(350.55564, LEGACY_WEST_POSITIVE) == pytest.approx(9.44436)


def test_legacy_lon_to_geojson_lon_rejects_unknown_convention():
    with pytest.raises(ValueError):
        legacy_lon_to_geojson_lon(40.0, "not-a-convention")


def test_unwrap_lon_sequence_minimizes_adjacent_jumps():
    unwrapped = unwrap_lon_sequence([350.0, 264.0, 176.0, 87.0, 358.0])

    assert all(
        abs(current - previous) <= 180.0
        for previous, current in zip(unwrapped, unwrapped[1:])
    )


def test_dateline_safe_line_has_no_large_jump_crossing_180():
    features = line_features_dateline_safe(
        [(170.0, 0.0), (175.0, 1.0), (179.0, 2.0), (181.0, 3.0), (190.0, 4.0)],
        {"role": "test"},
        longitude_convention=EAST_POSITIVE,
    )
    collection = feature_collection(features)

    assert max_linestring_longitude_jump(collection) <= 180.0


def test_dateline_safe_line_has_no_large_jump_crossing_zero_wrap():
    features = line_features_dateline_safe(
        [(350.0, 0.0), (355.0, 1.0), (2.0, 2.0), (10.0, 3.0)],
        {"role": "test"},
        longitude_convention=EAST_POSITIVE,
    )
    collection = feature_collection(features)

    assert max_linestring_longitude_jump(collection) <= 180.0
