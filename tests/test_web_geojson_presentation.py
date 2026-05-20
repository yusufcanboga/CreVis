from datetime import datetime, timezone

from src.web_geojson_presentation import (
    add_sun_moon_position_features,
    add_visibility_fill_polygon,
    add_world_copy_features,
    build_display_envelope_fill,
    build_fill_ring_from_standard_boundary_continuous,
    build_fill_ring_from_raw_visibility_limits,
    prepare_web_map_geojson,
    remove_floating_boundary_segments,
    sun_moon_subpoints,
    unwrap_line_coordinates,
)


def test_add_visibility_fill_polygon_from_raw_upper_lower():
    collection = {
        "type": "FeatureCollection",
        "features": [
            _line("dual_boundary_candidate", [[10, 30], [20, 32]], "upper_lat2"),
            _line("dual_boundary_candidate", [[10, 20], [20, 22]], "lower_lat1"),
        ],
    }

    result = add_visibility_fill_polygon(collection)

    assert len(result["features"]) == 3
    fill = result["features"][0]
    assert fill["properties"]["geometry_role"] == "visibility_fill_polygon"
    assert fill["properties"]["visualization_only"] is True
    assert fill["geometry"]["type"] == "Polygon"


def test_add_visibility_fill_polygon_from_simple_standard_boundary():
    collection = {
        "type": "FeatureCollection",
        "features": [
            _line(
                "tangent_head_closure_local_frame_boundary_candidate",
                [[10, 30], [20, 32], [20, 22], [10, 20]],
            )
        ],
    }

    result = add_visibility_fill_polygon(collection)

    assert result["features"][0]["properties"]["geometry_role"] == "visibility_fill_polygon"
    ring = result["features"][0]["geometry"]["coordinates"][0]
    assert ring[0] == ring[-1]


def test_remove_floating_boundary_segments_keeps_longest_standard_segment():
    collection = {
        "type": "FeatureCollection",
        "features": [
            _line(
                "tangent_head_closure_local_frame_boundary_candidate",
                [[10, 30], [20, 31], [30, 30]],
            ),
            _line(
                "tangent_head_closure_local_frame_boundary_candidate",
                [[170, 45], [172, 45]],
            ),
            _point("first_visibility_marker", [20, 25]),
        ],
    }

    result = remove_floating_boundary_segments(collection)

    boundary_features = [
        feature
        for feature in result["features"]
        if feature["properties"]["geometry_role"]
        == "tangent_head_closure_local_frame_boundary_candidate"
        and feature["properties"].get("world_copy") is not True
    ]
    assert len(boundary_features) == 2
    assert result["properties"]["floating_boundary_segments_removed"] == 0


def test_prepare_web_map_geojson_preserves_multi_segment_standard_boundary():
    collection = {
        "type": "FeatureCollection",
        "features": [
            _line(
                "tangent_head_closure_local_frame_boundary_candidate",
                [[10, 30], [20, 31], [30, 30]],
            ),
            _line(
                "tangent_head_closure_local_frame_boundary_candidate",
                [[170, 45], [172, 45]],
            ),
            _point(
                "first_visibility_marker",
                [20, 25],
                {"time_utc": "2016-01-10T14:21:28.310662Z"},
            ),
        ],
    }

    result = prepare_web_map_geojson(collection, include_fill=True)

    boundary_features = [
        feature
        for feature in result["features"]
        if feature["properties"]["geometry_role"]
        == "tangent_head_closure_local_frame_boundary_candidate"
        and feature["properties"].get("world_copy") is not True
    ]
    assert len(boundary_features) == 2
    assert _has_role(result, "visibility_fill_polygon")
    fill = next(
        feature
        for feature in result["features"]
        if feature["properties"]["geometry_role"] == "visibility_fill_polygon"
    )
    assert fill["properties"]["fill_source"] in {
        "display_envelope_fallback",
        "display_bbox_fallback",
    }


def test_add_sun_moon_position_features_adds_markers():
    collection = {
        "type": "FeatureCollection",
        "features": [
            _point(
                "first_visibility_marker",
                [40.0, 35.0],
                {"time_utc": "2016-01-10T14:21:28.310662Z"},
            )
        ],
    }

    result = add_sun_moon_position_features(collection)

    assert _has_role(result, "sun_position")
    assert _has_role(result, "moon_position")
    assert -180 <= result["properties"]["sun_position"]["lon"] <= 180
    assert -90 <= result["properties"]["moon_position"]["lat"] <= 90


def test_sun_moon_subpoints_are_in_geojson_ranges():
    positions = sun_moon_subpoints(datetime(2016, 1, 10, 14, 21, tzinfo=timezone.utc))

    for position in positions.values():
        assert -180 <= position["lon"] <= 180
        assert -90 <= position["lat"] <= 90


def test_prepare_web_map_geojson_adds_fill_and_sun_moon():
    collection = {
        "type": "FeatureCollection",
        "features": [
            _line(
                "tangent_head_closure_local_frame_boundary_candidate",
                [[10, 30], [20, 32], [20, 22], [10, 20]],
            ),
            _point(
                "first_visibility_marker",
                [15, 25],
                {"time_utc": "2016-01-10T14:21:28.310662Z"},
            ),
        ],
    }

    result = prepare_web_map_geojson(collection, include_fill=True)

    assert _has_role(result, "visibility_fill_polygon")
    assert _has_role(result, "sun_position")
    assert _has_role(result, "moon_position")
    assert _has_world_copy(result)


def test_standard_fill_can_use_raw_visibility_limits_source():
    standard = {
        "type": "FeatureCollection",
        "features": [
            _line(
                "tangent_head_closure_local_frame_boundary_candidate",
                [[10, 30], [20, 31], [30, 30]],
            ),
            _point(
                "first_visibility_marker",
                [15, 25],
                {"time_utc": "2016-01-10T14:21:28.310662Z"},
            ),
        ],
    }
    raw = {
        "type": "FeatureCollection",
        "features": [
            _line("dual_boundary_candidate", [[10, 30], [20, 32]], "upper_lat2"),
            _line("dual_boundary_candidate", [[10, 20], [20, 22]], "lower_lat1"),
        ],
    }

    result = prepare_web_map_geojson(
        standard,
        include_fill=True,
        fill_source_collection_geojson=raw,
        displayed_boundary="tangent-head-closure-local-frame",
    )

    fill = next(
        feature
        for feature in result["features"]
        if feature["properties"]["geometry_role"] == "visibility_fill_polygon"
    )
    assert fill["properties"]["fill_source"] in {
        "standard_boundary_continuous",
        "raw_visibility_limits",
    }
    assert fill["properties"]["displayed_boundary"] == "tangent-head-closure-local-frame"
    assert _has_role(result, "tangent_head_closure_local_frame_boundary_candidate")


def test_unwrap_line_coordinates_crossing_eastward_dateline():
    result = unwrap_line_coordinates([[170, 10], [179, 12], [-178, 13]])

    assert result == [[170.0, 10.0], [179.0, 12.0], [182.0, 13.0]]


def test_unwrap_line_coordinates_crossing_westward_dateline():
    result = unwrap_line_coordinates([[-170, 10], [-179, 12], [178, 13]])

    assert result == [[-170.0, 10.0], [-179.0, 12.0], [-182.0, 13.0]]


def test_build_fill_from_standard_boundary_continuous_simple_ring():
    collection = {
        "type": "FeatureCollection",
        "features": [
            _line(
                "tangent_head_closure_local_frame_boundary_candidate",
                [[10, 30], [20, 30], [20, 20], [10, 20]],
            )
        ],
    }

    ring = build_fill_ring_from_standard_boundary_continuous(collection)

    assert ring is not None
    assert ring[0] == ring[-1]


def test_build_fill_from_standard_boundary_continuous_dateline_ring():
    collection = {
        "type": "FeatureCollection",
        "features": [
            _line(
                "tangent_head_closure_local_frame_boundary_candidate",
                [[170, 30], [179, 30], [-178, 20], [170, 20]],
            )
        ],
    }

    ring = build_fill_ring_from_standard_boundary_continuous(collection)

    assert ring is not None
    assert ring[2][0] == 182.0


def test_build_fill_from_standard_boundary_continuous_rejects_wild_extent():
    collection = {
        "type": "FeatureCollection",
        "features": [
            _line(
                "tangent_head_closure_local_frame_boundary_candidate",
                [[-170, 80], [170, -80], [0, 0]],
            )
        ],
    }

    assert build_fill_ring_from_standard_boundary_continuous(collection) is None


def test_build_fill_ring_from_raw_visibility_limits_returns_ring():
    raw = {
        "type": "FeatureCollection",
        "features": [
            _line("dual_boundary_candidate", [[10, 30], [20, 32]], "upper_lat2"),
            _line("dual_boundary_candidate", [[10, 20], [20, 22]], "lower_lat1"),
        ],
    }

    ring = build_fill_ring_from_raw_visibility_limits(raw)

    assert ring is not None
    assert ring[0] == ring[-1]


def test_build_display_envelope_fill_from_open_linestring():
    collection = {
        "type": "FeatureCollection",
        "features": [
            _line(
                "tangent_head_closure_local_frame_boundary_candidate",
                [[10, 30], [12, 32], [15, 31], [18, 25], [16, 20], [12, 21]],
            )
        ],
    }

    fill = build_display_envelope_fill(collection, displayed_boundary="standard")

    assert fill is not None
    assert fill["properties"]["fill_source"] == "display_envelope_fallback"
    assert fill["geometry"]["coordinates"][0][0] == fill["geometry"]["coordinates"][0][-1]


def test_build_display_envelope_fill_uses_bbox_for_sparse_data():
    collection = {
        "type": "FeatureCollection",
        "features": [
            _line(
                "tangent_head_closure_local_frame_boundary_candidate",
                [[10, 30], [20, 20]],
            )
        ],
    }

    fill = build_display_envelope_fill(collection, displayed_boundary="standard")

    assert fill is not None
    assert fill["properties"]["fill_source"] == "display_bbox_fallback"


def test_build_display_envelope_fill_rejects_wild_span():
    collection = {
        "type": "FeatureCollection",
        "features": [
            _line(
                "tangent_head_closure_local_frame_boundary_candidate",
                [[-170, 85], [170, -85], [0, 0]],
            )
        ],
    }

    assert build_display_envelope_fill(collection) is None


def test_add_visibility_fill_polygon_skips_insufficient_coordinates():
    collection = {
        "type": "FeatureCollection",
        "features": [
            _line("tangent_head_closure_local_frame_boundary_candidate", [[10, 30], [20, 32]])
        ],
    }

    result = add_visibility_fill_polygon(collection)

    assert _has_role(result, "visibility_fill_polygon")


def test_add_visibility_fill_polygon_skips_large_longitude_jump():
    collection = {
        "type": "FeatureCollection",
        "features": [
            _line(
                "tangent_head_closure_local_frame_boundary_candidate",
                [[170, 30], [-170, 32], [-160, 22], [170, 20]],
            )
        ],
    }

    result = add_visibility_fill_polygon(collection)

    assert len(result["features"]) == 1


def test_add_visibility_fill_polygon_preserves_original_features():
    original = _line("dual_boundary_candidate", [[10, 30], [20, 32]], "upper_lat2")
    collection = {
        "type": "FeatureCollection",
        "features": [
            original,
            _line("dual_boundary_candidate", [[10, 20], [20, 22]], "lower_lat1"),
        ],
    }

    result = add_visibility_fill_polygon(collection)

    assert original in result["features"]
    assert collection["features"][0] is original


def test_add_world_copy_features_copies_linestring_offsets():
    collection = {
        "type": "FeatureCollection",
        "features": [
            _line("dual_boundary_candidate", [[10, 30], [20, 32]], "upper_lat2")
        ],
    }

    result = add_world_copy_features(collection)

    copies = _world_copy_features(result)
    assert len(copies) == 2
    assert {copy["properties"]["world_copy_offset"] for copy in copies} == {-360.0, 360.0}
    assert copies[0]["properties"]["world_copy"] is True


def test_add_world_copy_features_offsets_polygon_coordinates():
    collection = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[10, 10], [20, 10], [20, 20], [10, 10]]],
                },
                "properties": {
                    "geometry_role": "visibility_fill_polygon",
                },
            }
        ],
    }

    result = add_world_copy_features(collection)

    negative_copy = next(
        feature
        for feature in _world_copy_features(result)
        if feature["properties"]["world_copy_offset"] == -360.0
    )
    assert negative_copy["geometry"]["coordinates"][0][0][0] == -350.0


def test_add_world_copy_features_does_not_copy_markers_or_debug():
    collection = {
        "type": "FeatureCollection",
        "features": [
            _point("first_visibility_marker", [10, 20]),
            _point("sun_position", [20, 20]),
            _line("head_diagnostic_polyline", [[10, 20], [20, 30]]),
        ],
    }

    result = add_world_copy_features(collection)

    assert not _world_copy_features(result)


def test_prepare_web_map_geojson_world_copies_fill_but_not_markers():
    collection = {
        "type": "FeatureCollection",
        "features": [
            _line("dual_boundary_candidate", [[10, 30], [20, 32]], "upper_lat2"),
            _line("dual_boundary_candidate", [[10, 20], [20, 22]], "lower_lat1"),
            _point(
                "first_visibility_marker",
                [15, 25],
                {"time_utc": "2016-01-10T14:21:28.310662Z"},
            ),
        ],
    }

    result = prepare_web_map_geojson(collection, include_fill=True)

    assert _has_role(result, "visibility_fill_polygon")
    assert _role_count(result, "first_visibility_marker") == 1
    assert _role_count(result, "sun_position") == 1
    assert _role_count(result, "moon_position") == 1
    assert _has_world_copy(result)


def test_raw_fill_uses_compatible_segment_pair_without_deleting_lines():
    collection = {
        "type": "FeatureCollection",
        "features": [
            _line("dual_boundary_candidate", [[-170, 40], [-160, 40]], "upper_lat2"),
            _line("dual_boundary_candidate", [[10, 30], [20, 32]], "upper_lat2"),
            _line("dual_boundary_candidate", [[10, 20], [20, 22]], "lower_lat1"),
            _line("dual_boundary_candidate", [[150, 10], [160, 10]], "lower_lat1"),
        ],
    }

    result = add_visibility_fill_polygon(collection)

    assert _has_role(result, "visibility_fill_polygon")
    boundary_features = [
        feature
        for feature in result["features"]
        if feature["properties"]["geometry_role"] == "dual_boundary_candidate"
    ]
    assert len(boundary_features) == 4


def _line(role, coordinates, boundary_role=None):
    properties = {
        "geometry_role": role,
        "segment_index": 0,
        "segment_count": 1,
    }
    if boundary_role is not None:
        properties["boundary_role"] = boundary_role
    return {
        "type": "Feature",
        "geometry": {
            "type": "LineString",
            "coordinates": coordinates,
        },
        "properties": properties,
    }


def _point(role, coordinates, extra_properties=None):
    properties = {"geometry_role": role}
    if extra_properties:
        properties.update(extra_properties)
    return {
        "type": "Feature",
        "geometry": {
            "type": "Point",
            "coordinates": coordinates,
        },
        "properties": properties,
    }


def _has_role(collection, role):
    return any(
        feature.get("properties", {}).get("geometry_role") == role
        for feature in collection.get("features", [])
    )


def _role_count(collection, role):
    return sum(
        1
        for feature in collection.get("features", [])
        if feature.get("properties", {}).get("geometry_role") == role
    )


def _world_copy_features(collection):
    return [
        feature
        for feature in collection.get("features", [])
        if feature.get("properties", {}).get("world_copy") is True
    ]


def _has_world_copy(collection):
    return bool(_world_copy_features(collection))
