from datetime import datetime, timezone
import math

from src.dense_legacy_sections import build_dense_legacy_sections
from src.geojson_exporter import LEGACY_AS_EAST
from src.head_diagnostic import build_head_diagnostic_features, select_head_sections


def _sections():
    return build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )


def _geometry_roles(features):
    return {feature["properties"].get("geometry_role") for feature in features}


def _branches(features):
    return {feature["properties"].get("branch") for feature in features}


def _iter_coordinates(geometry):
    if geometry["type"] == "Point":
        yield geometry["coordinates"]
    elif geometry["type"] == "LineString":
        yield from geometry["coordinates"]


def test_select_head_sections_returns_first_count_sections():
    sections = _sections()

    selected = select_head_sections(sections, count=4)

    assert selected == sections[:4]


def test_select_head_sections_clamps_to_available_sections():
    sections = _sections()[:2]

    selected = select_head_sections(sections, count=4)

    assert selected == sections


def test_build_head_diagnostic_features_without_tangents():
    features = build_head_diagnostic_features(
        _sections(),
        count=4,
        longitude_convention=LEGACY_AS_EAST,
    )

    roles = _geometry_roles(features)
    assert "head_diagnostic_point" in roles
    assert "head_diagnostic_polyline" in roles
    assert "head_diagnostic_triplet" in roles
    assert "first_visibility_marker" in roles
    assert "head_diagnostic_tangent" not in roles
    assert {"upper_lat2", "center_lat0", "lower_lat1"} <= _branches(features)
    _assert_finite_coordinates(features)


def test_build_head_diagnostic_features_with_tangents():
    features = build_head_diagnostic_features(
        _sections(),
        count=4,
        longitude_convention=LEGACY_AS_EAST,
        include_head_tangents=True,
    )

    roles = _geometry_roles(features)
    assert "head_diagnostic_tangent" in roles
    _assert_finite_coordinates(features)


def _assert_finite_coordinates(features):
    for feature in features:
        for lon, lat in _iter_coordinates(feature["geometry"]):
            assert math.isfinite(lon)
            assert math.isfinite(lat)
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
