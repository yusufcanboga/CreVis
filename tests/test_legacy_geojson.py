from datetime import datetime, timezone

from src.legacy_geojson import (
    BOUNDARY_CONSTRUCTIONS,
    build_boundary_perimeter_points,
    build_boundary_alternatives_geojson,
    build_clean_boundary_geojson,
    build_debug_sections_geojson,
    build_legacy_geojson,
    build_perimeter_boundary_geojson,
    build_dense_perimeter_boundary_geojson,
    build_smooth_dense_boundary_geojson,
    build_nose_cap_boundary_geojson,
    build_multi_nose_cap_boundary_geojson,
    build_dual_boundary_geojson,
    build_parabolic_envelope_boundary_geojson,
    build_apex_closure_boundary_geojson,
    build_head_cap_boundary_geojson,
    build_soft_head_boundary_geojson,
    build_local_head_cap_boundary_geojson,
    build_tangent_head_closure_boundary_geojson,
    build_parabola_sampled_debug_geojson,
    build_parabola_sampled_boundary_geojson,
    build_parabola_envelope_boundary_geojson,
    build_parabola_envelope_debug_geojson,
    build_head_diagnostic_geojson,
    build_separator_diagnostic_geojson,
    build_cumulative_mask_diagnostic_geojson,
    build_parabola_fit_diagnostic_geojson,
    build_local_frame_diagnostic_geojson,
    build_tangent_head_closure_local_frame_geojson,
    build_geojson_for_mode,
    build_adaptive_apex_boundary_geojson,
    build_adaptive_apex_debug_geojson,
)
from src.legacy_sections import build_legacy_sections
from src.dense_legacy_sections import build_dense_legacy_sections
from src.geojson_exporter import max_linestring_longitude_jump
from src.geojson_exporter import LEGACY_AS_EAST, LEGACY_WEST_POSITIVE


def iter_coordinates(geometry):
    if geometry["type"] == "Point":
        yield geometry["coordinates"]
    elif geometry["type"] == "LineString":
        yield from geometry["coordinates"]
    elif geometry["type"] == "Polygon":
        for ring in geometry["coordinates"]:
            yield from ring


def test_january_2016_legacy_geojson_feature_counts_and_geometry_types():
    collection = build_legacy_geojson(datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc))
    features = collection["features"]

    assert len(features) >= 27
    assert any(feature["geometry"]["type"] == "Point" for feature in features)
    assert any(feature["geometry"]["type"] == "LineString" for feature in features)


def test_january_2016_legacy_geojson_has_boundary_skeleton_roles():
    collection = build_legacy_geojson(datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc))
    skeleton_features = [
        feature
        for feature in collection["features"]
        if feature["properties"].get("geometry_role") == "boundary_skeleton"
    ]

    roles = {feature["properties"].get("trajectory_role") for feature in skeleton_features}
    assert skeleton_features
    assert {"lat2_upper", "lat0_center", "lat1_lower"} <= roles


def test_january_2016_legacy_geojson_coordinates_are_valid_ranges():
    collection = build_legacy_geojson(datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc))

    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0


def test_january_2016_clean_boundary_has_only_boundary_and_first_marker():
    sections = build_legacy_sections(datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc))
    collection = build_clean_boundary_geojson(sections, longitude_convention=LEGACY_WEST_POSITIVE)
    features = collection["features"]

    boundary_features = [
        feature
        for feature in features
        if feature["properties"].get("geometry_role") == "clean_boundary_candidate"
    ]
    roles = {feature["properties"].get("boundary_role") for feature in boundary_features}
    markers = [
        feature
        for feature in features
        if feature["properties"].get("geometry_role") == "first_visibility_marker"
    ]

    assert boundary_features
    assert {"upper_lat2", "lower_lat1"} <= roles
    assert len(markers) == 1
    assert not any(
        feature["properties"].get("geometry_role") == "section_triplet_line"
        for feature in features
    )
    point_features = [feature for feature in features if feature["geometry"]["type"] == "Point"]
    assert point_features == markers
    marker_lon, marker_lat = markers[0]["geometry"]["coordinates"]
    assert marker_lon < 0
    assert -42.0 <= marker_lon <= -40.0
    assert 34.0 <= marker_lat <= 36.0


def test_january_2016_first_marker_legacy_as_east_conversion():
    sections = build_legacy_sections(datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc))
    collection = build_clean_boundary_geojson(sections, longitude_convention=LEGACY_AS_EAST)
    marker = [
        feature
        for feature in collection["features"]
        if feature["properties"].get("geometry_role") == "first_visibility_marker"
    ][0]
    marker_lon, marker_lat = marker["geometry"]["coordinates"]

    assert 40.0 <= marker_lon <= 42.0
    assert 34.0 <= marker_lat <= 36.0


def test_january_2016_clean_boundary_coordinates_are_valid_ranges():
    sections = build_legacy_sections(datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc))
    collection = build_clean_boundary_geojson(sections)

    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def test_january_2016_debug_sections_mode_still_builds_debug_output():
    sections = build_legacy_sections(datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc))
    collection = build_debug_sections_geojson(sections)

    assert collection["properties"]["point_feature_count"] == 18
    assert collection["properties"]["section_triplet_line_count"] >= 6
    assert collection["properties"]["boundary_skeleton_feature_count"] >= 3
    assert collection["properties"]["total_feature_count"] >= 27


def test_january_2016_boundary_perimeter_points_have_expected_size():
    sections = build_legacy_sections(datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc))
    points = build_boundary_perimeter_points(sections)

    assert 12 <= len(points) <= 13


def test_january_2016_perimeter_boundary_has_only_perimeter_and_first_marker():
    sections = build_legacy_sections(datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc))
    collection = build_perimeter_boundary_geojson(sections)
    features = collection["features"]

    perimeter_features = [
        feature
        for feature in features
        if feature["properties"].get("geometry_role") == "boundary_perimeter_candidate"
    ]
    markers = [
        feature
        for feature in features
        if feature["properties"].get("geometry_role") == "first_visibility_marker"
    ]

    assert perimeter_features
    assert len(markers) == 1
    assert not any(
        feature["properties"].get("geometry_role") == "clean_boundary_candidate"
        for feature in features
    )
    assert not any(
        feature["properties"].get("geometry_role") == "section_triplet_line"
        for feature in features
    )
    point_features = [feature for feature in features if feature["geometry"]["type"] == "Point"]
    assert point_features == markers


def test_january_2016_perimeter_boundary_coordinates_are_valid_ranges():
    sections = build_legacy_sections(datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc))
    collection = build_perimeter_boundary_geojson(sections)

    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def test_january_2016_dense_perimeter_boundary_geojson_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=30,
    )
    collection = build_dense_perimeter_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=30,
        longitude_convention=LEGACY_WEST_POSITIVE,
    )
    features = collection["features"]

    assert any(
        feature["properties"].get("geometry_role") == "dense_boundary_perimeter_candidate"
        for feature in features
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in features
    )


def test_january_2016_dense_perimeter_boundary_coordinates_are_valid_ranges():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=30,
    )
    collection = build_dense_perimeter_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=30,
        longitude_convention=LEGACY_WEST_POSITIVE,
    )

    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def test_january_2016_dense_perimeter_30m_12h_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=30,
        duration_hours=12,
    )
    collection = build_dense_perimeter_boundary_geojson(
        sections,
        interval_minutes=30,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
    )

    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "dense_boundary_perimeter_candidate"
        for feature in collection["features"]
    )
    assert max_linestring_longitude_jump(collection) <= 180.0


def test_february_2016_dense_perimeter_30m_12h_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=30,
        duration_hours=12,
    )
    collection = build_dense_perimeter_boundary_geojson(
        sections,
        interval_minutes=30,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
    )

    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "dense_boundary_perimeter_candidate"
        for feature in collection["features"]
    )
    assert max_linestring_longitude_jump(collection) <= 180.0


def test_february_2016_dense_perimeter_boundary_has_no_large_lon_jumps():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=30,
    )
    collection = build_dense_perimeter_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=30,
        longitude_convention=LEGACY_WEST_POSITIVE,
    )

    assert max_linestring_longitude_jump(collection) <= 180.0


def test_february_2016_first_marker_uses_legacy_west_positive_conversion():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=30,
    )
    collection = build_dense_perimeter_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=30,
        longitude_convention=LEGACY_WEST_POSITIVE,
    )
    markers = [
        feature
        for feature in collection["features"]
        if feature["properties"].get("geometry_role") == "first_visibility_marker"
    ]

    marker_lon, _marker_lat = markers[0]["geometry"]["coordinates"]
    assert 161.0 <= marker_lon <= 163.0


def test_february_2016_first_marker_legacy_as_east_conversion():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=30,
    )
    collection = build_dense_perimeter_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=30,
        longitude_convention=LEGACY_AS_EAST,
    )
    marker = [
        feature
        for feature in collection["features"]
        if feature["properties"].get("geometry_role") == "first_visibility_marker"
    ][0]
    marker_lon, _marker_lat = marker["geometry"]["coordinates"]

    assert -163.0 <= marker_lon <= -161.0


def test_january_2016_smooth_dense_boundary_builds_and_densifies():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    raw = build_dense_perimeter_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
    )
    smooth = build_smooth_dense_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        samples_per_segment=12,
        longitude_convention=LEGACY_AS_EAST,
    )

    assert any(
        feature["properties"].get("geometry_role") == "smooth_dense_boundary_candidate"
        for feature in smooth["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in smooth["features"]
    )
    raw_count = sum(
        len(feature["geometry"]["coordinates"])
        for feature in raw["features"]
        if feature["geometry"]["type"] == "LineString"
    )
    smooth_count = sum(
        len(feature["geometry"]["coordinates"])
        for feature in smooth["features"]
        if feature["geometry"]["type"] == "LineString"
    )
    assert smooth_count > raw_count
    assert max_linestring_longitude_jump(smooth) <= 180.0


def test_february_2016_smooth_dense_boundary_coordinates_are_valid():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_smooth_dense_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        samples_per_segment=12,
        longitude_convention=LEGACY_AS_EAST,
    )

    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def test_january_2016_nose_cap_boundary_builds_and_densifies():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    raw = build_dense_perimeter_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
    )
    nose = build_nose_cap_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        nose_samples=24,
        longitude_convention=LEGACY_AS_EAST,
    )

    assert any(
        feature["properties"].get("geometry_role") == "nose_cap_boundary_candidate"
        for feature in nose["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in nose["features"]
    )
    raw_count = sum(
        len(feature["geometry"]["coordinates"])
        for feature in raw["features"]
        if feature["geometry"]["type"] == "LineString"
    )
    nose_count = sum(
        len(feature["geometry"]["coordinates"])
        for feature in nose["features"]
        if feature["geometry"]["type"] == "LineString"
    )
    assert nose_count > raw_count
    assert max_linestring_longitude_jump(nose) <= 180.0


def test_february_2016_nose_cap_boundary_coordinates_are_valid():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_nose_cap_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        nose_samples=24,
        longitude_convention=LEGACY_AS_EAST,
    )

    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def test_january_2016_multi_nose_cap_boundary_builds_and_densifies():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    raw = build_dense_perimeter_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
    )
    multi_nose = build_multi_nose_cap_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        nose_section_count=3,
        nose_samples=32,
        longitude_convention=LEGACY_AS_EAST,
    )

    assert any(
        feature["properties"].get("geometry_role") == "multi_nose_cap_boundary_candidate"
        for feature in multi_nose["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in multi_nose["features"]
    )
    raw_count = sum(
        len(feature["geometry"]["coordinates"])
        for feature in raw["features"]
        if feature["geometry"]["type"] == "LineString"
    )
    multi_nose_count = sum(
        len(feature["geometry"]["coordinates"])
        for feature in multi_nose["features"]
        if feature["geometry"]["type"] == "LineString"
    )
    assert multi_nose_count > raw_count
    assert max_linestring_longitude_jump(multi_nose) <= 180.0


def test_february_2016_multi_nose_cap_boundary_coordinates_are_valid():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_multi_nose_cap_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        nose_section_count=3,
        nose_samples=32,
        longitude_convention=LEGACY_AS_EAST,
    )

    assert any(
        feature["properties"].get("geometry_role") == "multi_nose_cap_boundary_candidate"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def test_january_2016_debug_sections_has_no_large_lon_jumps():
    sections = build_legacy_sections(datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc))
    collection = build_debug_sections_geojson(sections)

    assert max_linestring_longitude_jump(collection) <= 180.0


def test_january_2016_boundary_alternatives_all_constructions_are_valid():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )

    for boundary_construction in BOUNDARY_CONSTRUCTIONS:
        collection = build_boundary_alternatives_geojson(
            sections,
            interval_minutes=60,
            duration_hours=12,
            boundary_construction=boundary_construction,
            longitude_convention=LEGACY_AS_EAST,
        )
        _assert_valid_boundary_alternative(collection, boundary_construction)


def test_february_2016_boundary_alternatives_all_constructions_are_valid():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )

    for boundary_construction in BOUNDARY_CONSTRUCTIONS:
        collection = build_boundary_alternatives_geojson(
            sections,
            interval_minutes=60,
            duration_hours=12,
            boundary_construction=boundary_construction,
            longitude_convention=LEGACY_AS_EAST,
        )
        _assert_valid_boundary_alternative(collection, boundary_construction)


def _assert_valid_boundary_alternative(collection, boundary_construction):
    assert collection["properties"]["mode"] == "boundary-alternatives"
    assert collection["properties"]["boundary_construction"] == boundary_construction
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    expected_role = (
        "boundary_construction_trajectory"
        if boundary_construction == "upper-center-lower-trajectories"
        else "boundary_construction_candidate"
    )
    assert any(
        feature["properties"].get("geometry_role") == expected_role
        for feature in collection["features"]
    )
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def test_january_2016_dual_boundary_builds_without_center_debug_by_default():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_dual_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_dual_boundary(collection, expect_center_debug=False)


def test_february_2016_dual_boundary_builds_without_center_debug_by_default():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_dual_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_dual_boundary(collection, expect_center_debug=False)


def test_january_2016_dual_boundary_can_include_center_debug():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_dual_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        include_center_debug=True,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_dual_boundary(collection, expect_center_debug=True)


def _assert_valid_dual_boundary(collection, expect_center_debug):
    assert collection["properties"]["mode"] == "dual-boundary"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    candidates = [
        feature
        for feature in collection["features"]
        if feature["properties"].get("geometry_role") == "dual_boundary_candidate"
    ]
    roles = {feature["properties"].get("boundary_role") for feature in candidates}
    assert {"upper_lat2", "lower_lat1"} <= roles
    assert len(candidates) >= 2

    center_debug = [
        feature
        for feature in collection["features"]
        if feature["properties"].get("boundary_role") == "center_lat0"
    ]
    if expect_center_debug:
        assert center_debug
        assert all(
            feature["properties"].get("geometry_role") == "dual_boundary_debug"
            for feature in center_debug
        )
    else:
        assert not center_debug

    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def test_january_2016_parabolic_envelope_boundary_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_parabolic_envelope_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        samples_per_section=8,
        envelope_strength=1.0,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_parabolic_envelope(collection)


def test_february_2016_parabolic_envelope_boundary_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_parabolic_envelope_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        samples_per_section=8,
        envelope_strength=1.0,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_parabolic_envelope(collection)


def _assert_valid_parabolic_envelope(collection):
    assert collection["properties"]["mode"] == "parabolic-envelope-boundary"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert collection["properties"]["experimental"] is True
    assert collection["properties"]["canonical"] is False
    assert any(
        feature["properties"].get("geometry_role") == "parabolic_envelope_boundary_candidate"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def test_january_2016_apex_closure_boundary_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_apex_closure_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        tail_count=3,
        apex_samples=48,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_apex_closure(collection)


def test_february_2016_apex_closure_boundary_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_apex_closure_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        tail_count=3,
        apex_samples=48,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_apex_closure(collection)


def _assert_valid_apex_closure(collection):
    assert collection["properties"]["mode"] == "apex-closure-boundary"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert collection["properties"]["experimental"] is True
    assert collection["properties"]["canonical"] is False
    assert any(
        feature["properties"].get("geometry_role") == "apex_closure_boundary_candidate"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "apex_debug_point"
        for feature in collection["features"]
    )
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def test_january_2016_head_cap_boundary_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_head_cap_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        head_cap_samples=48,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_head_cap(collection)


def test_february_2016_head_cap_boundary_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_head_cap_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        head_cap_samples=48,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_head_cap(collection)


def _assert_valid_head_cap(collection):
    assert collection["properties"]["mode"] == "head-cap-boundary"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert collection["properties"]["experimental"] is True
    assert collection["properties"]["canonical"] is False
    assert any(
        feature["properties"].get("geometry_role") == "head_cap_boundary_candidate"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def test_january_2016_soft_head_boundary_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_soft_head_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        head_count=3,
        soft_head_samples=64,
        soft_head_tangent_scale=0.35,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_soft_head(collection)


def test_february_2016_soft_head_boundary_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_soft_head_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        head_count=3,
        soft_head_samples=64,
        soft_head_tangent_scale=0.35,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_soft_head(collection)


def _assert_valid_soft_head(collection):
    assert collection["properties"]["mode"] == "soft-head-boundary"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert collection["properties"]["experimental"] is True
    assert collection["properties"]["canonical"] is False
    assert any(
        feature["properties"].get("geometry_role") == "soft_head_boundary_candidate"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "soft_head_debug_point"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def test_january_2016_local_head_cap_boundary_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_local_head_cap_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        local_head_samples=64,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_local_head_cap(collection)


def test_february_2016_local_head_cap_boundary_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_local_head_cap_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        local_head_samples=64,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_local_head_cap(collection)


def _assert_valid_local_head_cap(collection):
    assert collection["properties"]["mode"] == "local-head-cap-boundary"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert collection["properties"]["experimental"] is True
    assert collection["properties"]["canonical"] is False
    assert any(
        feature["properties"].get("geometry_role") == "local_head_cap_boundary_candidate"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def test_january_2016_tangent_head_closure_boundary_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_tangent_head_closure_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        tangent_head_samples=64,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_tangent_head_closure(collection)


def test_february_2016_tangent_head_closure_boundary_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_tangent_head_closure_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        tangent_head_samples=64,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_tangent_head_closure(collection)


def _assert_valid_tangent_head_closure(collection):
    assert collection["properties"]["mode"] == "tangent-head-closure-boundary"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert collection["properties"]["experimental"] is True
    assert collection["properties"]["canonical"] is False
    assert any(
        feature["properties"].get("geometry_role") == "tangent_head_closure_boundary_candidate"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def test_january_2016_parabola_sampled_debug_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_parabola_sampled_debug_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        parabola_samples_per_section=21,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_parabola_sampled_debug(collection)


def test_february_2016_parabola_sampled_debug_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_parabola_sampled_debug_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        parabola_samples_per_section=21,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_parabola_sampled_debug(collection)


def test_january_2016_parabola_sampled_boundary_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_parabola_sampled_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        parabola_samples_per_section=21,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_parabola_sampled_boundary(collection)


def test_february_2016_parabola_sampled_boundary_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_parabola_sampled_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        parabola_samples_per_section=21,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_parabola_sampled_boundary(collection)


def test_january_2016_parabola_envelope_boundary_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_parabola_envelope_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        parabola_samples_per_section=21,
        envelope_lon_bin_degrees=2.0,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_parabola_envelope_boundary(collection)


def test_february_2016_parabola_envelope_boundary_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_parabola_envelope_boundary_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        parabola_samples_per_section=21,
        envelope_lon_bin_degrees=2.0,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_parabola_envelope_boundary(collection)


def test_january_2016_parabola_envelope_debug_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_parabola_envelope_debug_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        parabola_samples_per_section=21,
        envelope_lon_bin_degrees=2.0,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_parabola_envelope_debug(collection)


def test_february_2016_parabola_envelope_debug_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_parabola_envelope_debug_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        parabola_samples_per_section=21,
        envelope_lon_bin_degrees=2.0,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_parabola_envelope_debug(collection)


def test_january_2016_head_diagnostic_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_head_diagnostic_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        diagnostic_sections=4,
        include_head_tangents=False,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_head_diagnostic(collection, expect_tangents=False)


def test_february_2016_head_diagnostic_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_head_diagnostic_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        diagnostic_sections=4,
        include_head_tangents=False,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_head_diagnostic(collection, expect_tangents=False)


def test_january_2016_head_diagnostic_with_tangents_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_head_diagnostic_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        diagnostic_sections=4,
        include_head_tangents=True,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_head_diagnostic(collection, expect_tangents=True)


def test_january_2016_local_frame_diagnostic_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_local_frame_diagnostic_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        diagnostic_sections=4,
        local_frame_reference="center0",
        include_local_frame_tangents=False,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_local_frame_diagnostic(collection, expect_tangents=False)


def test_february_2016_local_frame_diagnostic_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_local_frame_diagnostic_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        diagnostic_sections=4,
        local_frame_reference="center0",
        include_local_frame_tangents=False,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_local_frame_diagnostic(collection, expect_tangents=False)


def test_february_2016_local_frame_diagnostic_with_tangents_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_local_frame_diagnostic_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        diagnostic_sections=4,
        local_frame_reference="center0",
        include_local_frame_tangents=True,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_local_frame_diagnostic(collection, expect_tangents=True)


def test_january_2016_tangent_head_closure_local_frame_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_tangent_head_closure_local_frame_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_tangent_head_closure_local_frame(collection)


def test_february_2016_tangent_head_closure_local_frame_builds():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_tangent_head_closure_local_frame_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_tangent_head_closure_local_frame(collection)


def test_january_2016_tangent_head_closure_local_frame_conservative_preset_builds():
    collection = build_geojson_for_mode(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        mode="tangent-head-closure-local-frame",
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
        tangent_head_preset="conservative",
    )

    _assert_valid_tangent_head_closure_local_frame(collection)
    assert collection["properties"]["tangent_head_preset"] == "conservative"
    assert collection["properties"]["tangent_head_tangent_scale"] == 0.30


def test_february_2016_tangent_head_closure_local_frame_default_preset_builds():
    collection = build_geojson_for_mode(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        mode="tangent-head-closure-local-frame",
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
        tangent_head_preset="default",
    )

    _assert_valid_tangent_head_closure_local_frame(collection)
    assert collection["properties"]["tangent_head_preset"] == "default"


def test_february_2016_tangent_head_closure_local_frame_stronger_nose_preset_builds():
    collection = build_geojson_for_mode(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        mode="tangent-head-closure-local-frame",
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
        tangent_head_preset="stronger_nose",
    )

    _assert_valid_tangent_head_closure_local_frame(collection)
    assert collection["properties"]["tangent_head_preset"] == "stronger_nose"
    assert collection["properties"]["tangent_head_nose_forward_scale"] == 0.45


def test_tangent_head_closure_local_frame_preset_explicit_override():
    collection = build_geojson_for_mode(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        mode="tangent-head-closure-local-frame",
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
        tangent_head_preset="conservative",
        tangent_head_tangent_scale=0.35,
        tangent_head_preset_overrides={"tangent_scale"},
    )

    _assert_valid_tangent_head_closure_local_frame(collection)
    assert collection["properties"]["tangent_head_preset"] == "conservative"
    assert collection["properties"]["tangent_head_tangent_scale"] == 0.35


def test_january_2016_adaptive_apex_boundary_builds():
    collection = build_geojson_for_mode(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        mode="adaptive-apex-boundary",
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_adaptive_apex_boundary(collection)


def test_february_2016_adaptive_apex_boundary_builds():
    collection = build_geojson_for_mode(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        mode="adaptive-apex-boundary",
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_adaptive_apex_boundary(collection)


def test_january_2016_adaptive_apex_debug_builds():
    collection = build_geojson_for_mode(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        mode="adaptive-apex-debug",
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_adaptive_apex_debug(collection)


def test_february_2016_adaptive_apex_debug_builds():
    collection = build_geojson_for_mode(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        mode="adaptive-apex-debug",
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_adaptive_apex_debug(collection)


def _assert_valid_parabola_sampled_debug(collection):
    assert collection["properties"]["mode"] == "parabola-sampled-debug"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert collection["properties"]["experimental"] is True
    assert collection["properties"]["canonical"] is False
    assert any(
        feature["properties"].get("geometry_role") == "parabola_section_sample_debug"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "parabola_control_trajectory_debug"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def _assert_valid_head_diagnostic(collection, expect_tangents=False):
    assert collection["properties"]["mode"] == "head-diagnostic"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert collection["properties"]["experimental"] is True
    assert collection["properties"]["canonical"] is False
    assert collection["properties"]["diagnostic_section_count"] == 4
    assert any(
        feature["properties"].get("geometry_role") == "head_diagnostic_point"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "head_diagnostic_polyline"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "head_diagnostic_triplet"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    has_tangent = any(
        feature["properties"].get("geometry_role") == "head_diagnostic_tangent"
        for feature in collection["features"]
    )
    assert has_tangent is expect_tangents
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def _assert_valid_local_frame_diagnostic(collection, expect_tangents=False):
    assert collection["properties"]["mode"] == "local-frame-diagnostic"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert collection["properties"]["experimental"] is True
    assert collection["properties"]["canonical"] is False
    assert collection["properties"]["diagnostic_section_count"] == 4
    assert "raw_max_adjacent_lon_jump" in collection["properties"]
    assert "local_max_adjacent_lon_jump" in collection["properties"]
    assert any(
        feature["properties"].get("geometry_role") == "local_frame_diagnostic_point"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "local_frame_diagnostic_polyline"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    has_tangent = any(
        feature["properties"].get("geometry_role") == "local_frame_diagnostic_tangent"
        for feature in collection["features"]
    )
    assert has_tangent is expect_tangents
    assert any(
        feature["properties"].get("frame") == "raw_normalized"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("frame") == "local_unwrapped"
        for feature in collection["features"]
    )
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def _assert_valid_tangent_head_closure_local_frame(collection):
    assert collection["properties"]["mode"] == "tangent-head-closure-local-frame"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert collection["properties"]["experimental"] is True
    assert collection["properties"]["canonical"] is False
    assert collection["properties"]["local_frame"] == "unwrapped_longitude"
    assert any(
        feature["properties"].get("geometry_role") == "tangent_head_closure_local_frame_boundary_candidate"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def _assert_valid_adaptive_apex_boundary(collection):
    assert collection["properties"]["mode"] == "adaptive-apex-boundary"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert collection["properties"]["experimental"] is True
    assert collection["properties"]["canonical"] is False
    assert any(
        feature["properties"].get("geometry_role") == "adaptive_apex_boundary_candidate"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def _assert_valid_adaptive_apex_debug(collection):
    assert collection["properties"]["mode"] == "adaptive-apex-debug"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert collection["properties"]["experimental"] is True
    assert collection["properties"]["canonical"] is False
    assert any(
        feature["properties"].get("geometry_role") == "adaptive_apex_section_point"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "adaptive_apex_triplet"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "adaptive_apex_trajectory"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def _assert_valid_parabola_envelope_boundary(collection):
    assert collection["properties"]["mode"] == "parabola-envelope-boundary"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert collection["properties"]["experimental"] is True
    assert collection["properties"]["canonical"] is False
    assert any(
        feature["properties"].get("geometry_role") == "parabola_envelope_boundary_candidate"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("envelope_role") == "upper_max_lat_by_lon_bin"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("envelope_role") == "lower_min_lat_by_lon_bin"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def _assert_valid_parabola_envelope_debug(collection):
    assert collection["properties"]["mode"] == "parabola-envelope-debug"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert collection["properties"]["experimental"] is True
    assert collection["properties"]["canonical"] is False
    assert any(
        feature["properties"].get("geometry_role") == "parabola_envelope_debug"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("debug_role") == "sample_section"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("debug_role") == "upper_envelope"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("debug_role") == "lower_envelope"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def _assert_valid_parabola_sampled_boundary(collection):
    assert collection["properties"]["mode"] == "parabola-sampled-boundary"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert collection["properties"]["experimental"] is True
    assert collection["properties"]["canonical"] is False
    assert any(
        feature["properties"].get("geometry_role") == "parabola_sampled_boundary_candidate"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def test_separator_diagnostic_builds_for_january_with_vertical_scan():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_separator_diagnostic_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        separator_diagnostic_sections=13,
        include_vertical_scan=True,
        vertical_scan_samples=41,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_separator_diagnostic(collection, expect_vertical_scan=True)


def test_separator_diagnostic_builds_for_february_without_vertical_scan():
    sections = build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_separator_diagnostic_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        separator_diagnostic_sections=13,
        include_vertical_scan=False,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_separator_diagnostic(collection, expect_vertical_scan=False)


def test_separator_diagnostic_mode_via_build_geojson_for_mode():
    collection = build_geojson_for_mode(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        mode="separator-diagnostic",
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
        separator_diagnostic_sections=13,
        include_vertical_scan=True,
        vertical_scan_samples=41,
    )

    _assert_valid_separator_diagnostic(collection, expect_vertical_scan=True)


def test_cumulative_mask_diagnostic_builds_for_january():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_cumulative_mask_diagnostic_geojson(
        sections,
        mask_lon_step=2.0,
        mask_lat_step=2.0,
        mask_min_lat=-80.0,
        mask_max_lat=80.0,
        mask_interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_cumulative_mask_diagnostic(collection)


def test_cumulative_mask_diagnostic_builds_for_february_via_mode():
    collection = build_geojson_for_mode(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        mode="cumulative-mask-diagnostic",
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
        mask_lon_step=2.0,
        mask_lat_step=2.0,
        mask_min_lat=-80.0,
        mask_max_lat=80.0,
        mask_interval_minutes=60,
    )

    _assert_valid_cumulative_mask_diagnostic(collection)


def test_parabola_fit_diagnostic_builds_for_january():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )
    collection = build_parabola_fit_diagnostic_geojson(
        sections,
        interval_minutes=60,
        duration_hours=12,
        parabola_fit_sections=4,
        parabola_fit_samples=64,
        longitude_convention=LEGACY_AS_EAST,
    )

    _assert_valid_parabola_fit_diagnostic(collection)


def test_parabola_fit_diagnostic_builds_for_february_via_mode():
    collection = build_geojson_for_mode(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        mode="parabola-fit-diagnostic",
        interval_minutes=60,
        duration_hours=12,
        longitude_convention=LEGACY_AS_EAST,
        parabola_fit_sections=4,
        parabola_fit_samples=64,
    )

    _assert_valid_parabola_fit_diagnostic(collection)


def _assert_valid_parabola_fit_diagnostic(collection):
    assert collection["properties"]["mode"] == "parabola-fit-diagnostic"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert collection["properties"]["experimental"] is True
    assert collection["properties"]["canonical"] is False
    assert collection["properties"]["diagnostic_section_count"] == 4
    assert "section0_vertex_relative_to_best" in collection["properties"]
    assert any(
        feature["properties"].get("geometry_role") == "parabola_fit_original_point"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "parabola_fit_curve"
        for feature in collection["features"]
    )
    assert (
        collection["properties"]["near_linear_section_count"] > 0
        or any(
            feature["properties"].get("geometry_role") == "parabola_fit_vertex"
            for feature in collection["features"]
        )
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def _assert_valid_cumulative_mask_diagnostic(collection):
    assert collection["properties"]["mode"] == "cumulative-mask-diagnostic"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert collection["properties"]["experimental"] is True
    assert collection["properties"]["canonical"] is False
    assert collection["properties"]["visible_cell_count"] > 0
    assert collection["properties"]["boundary_cell_count"] > 0
    assert any(
        feature["properties"].get("geometry_role") == "cumulative_mask_visible_cell"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "cumulative_mask_boundary_cell"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0


def _assert_valid_separator_diagnostic(collection, expect_vertical_scan):
    assert collection["properties"]["mode"] == "separator-diagnostic"
    assert collection["properties"]["longitude_convention"] == LEGACY_AS_EAST
    assert collection["properties"]["experimental"] is True
    assert collection["properties"]["canonical"] is False
    assert collection["properties"]["diagnostic_section_count"] == 13
    assert any(
        feature["properties"].get("geometry_role") == "separator_diagnostic_point"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "separator_diagnostic_trajectory"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "separator_diagnostic_triplet"
        for feature in collection["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in collection["features"]
    )
    has_vertical_scan = any(
        feature["properties"].get("geometry_role") == "separator_vertical_scan_candidate"
        for feature in collection["features"]
    )
    assert has_vertical_scan is expect_vertical_scan
    for feature in collection["features"]:
        for lon, lat in iter_coordinates(feature["geometry"]):
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0
    assert max_linestring_longitude_jump(collection) <= 180.0
