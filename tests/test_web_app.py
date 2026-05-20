import json
import subprocess

from app import app


def test_index_returns_html_without_default_conjunction():
    client = app.test_client()

    response = client.get("/")

    assert response.status_code == 200
    assert "Hilal".encode("utf-8") in response.data
    assert b'value="2016-01-10T01:31:00Z"' not in response.data
    assert b'id="day"' in response.data
    assert b'id="month"' in response.data
    assert b'id="year"' in response.data
    assert b'id="hour"' in response.data
    assert b'id="minute"' in response.data


def test_visibility_map_standard_returns_presentation_feature_collection():
    client = app.test_client()

    response = client.post(
        "/api/visibility-map",
        json={
            "conjunction": "2016-01-10T01:31:00Z",
            "mode": "standard",
            "fill": True,
        },
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["type"] == "FeatureCollection"
    assert _has_role(payload, "first_visibility_marker")
    assert _has_role(payload, "sun_position")
    assert _has_role(payload, "moon_position")
    assert _has_role(payload, "visibility_fill_polygon")
    assert payload["properties"]["backend_mode"] == "tangent-head-closure-local-frame"
    assert payload["properties"].get("floating_boundary_segments_removed", 0) == 0
    assert _role_count(payload, "tangent_head_closure_local_frame_boundary_candidate") >= 2
    fill = _first_role(payload, "visibility_fill_polygon")
    assert fill["properties"]["fill_source"] in {
        "standard_boundary_continuous",
        "raw_visibility_limits",
    }
    assert fill["properties"]["displayed_boundary"] == "tangent-head-closure-local-frame"
    assert _has_world_copy(payload)
    assert _role_count(payload, "first_visibility_marker") == 1
    assert _role_count(payload, "sun_position") == 1
    assert _role_count(payload, "moon_position") == 1


def test_visibility_map_raw_returns_feature_collection():
    client = app.test_client()

    response = client.post(
        "/api/visibility-map",
        json={
            "conjunction": "2016-01-10T01:31:00Z",
            "mode": "raw",
            "fill": True,
        },
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["type"] == "FeatureCollection"
    assert _has_role(payload, "first_visibility_marker")
    assert _has_role(payload, "dual_boundary_candidate")
    assert _has_role(payload, "sun_position")
    assert _has_role(payload, "moon_position")
    assert payload["properties"]["backend_mode"] == "dual-boundary"
    assert _has_world_copy(payload)


def test_visibility_map_standard_july_gets_presentation_fill():
    client = app.test_client()

    response = client.post(
        "/api/visibility-map",
        json={
            "conjunction": "2016-07-29T14:21:00Z",
            "mode": "standard",
            "fill": True,
        },
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert _has_role(payload, "visibility_fill_polygon")
    fill = _first_role(payload, "visibility_fill_polygon")
    assert fill["properties"]["fill_source"] in {
        "standard_boundary_continuous",
        "raw_visibility_limits",
        "display_envelope_fallback",
        "display_bbox_fallback",
    }
    assert _has_role(payload, "first_visibility_marker")
    assert _has_role(payload, "sun_position")
    assert _has_role(payload, "moon_position")
    assert _role_count(payload, "tangent_head_closure_local_frame_boundary_candidate") >= 1


def test_visibility_map_fill_false_does_not_add_fill_polygon():
    client = app.test_client()

    response = client.post(
        "/api/visibility-map",
        json={
            "conjunction": "2016-01-10T01:31:00Z",
            "mode": "raw",
            "fill": False,
        },
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert not _has_role(payload, "visibility_fill_polygon")
    assert payload["properties"]["visibility_fill_polygon_added"] is False


def test_visibility_map_invalid_conjunction_returns_400():
    client = app.test_client()

    response = client.post(
        "/api/visibility-map",
        json={
            "conjunction": "not-a-date",
            "mode": "standard",
            "fill": True,
        },
    )

    assert response.status_code == 400
    assert "error" in response.get_json()


def test_visibility_map_invalid_mode_returns_400():
    client = app.test_client()

    response = client.post(
        "/api/visibility-map",
        json={
            "conjunction": "2016-01-10T01:31:00Z",
            "mode": "unknown",
            "fill": True,
        },
    )

    assert response.status_code == 400
    assert "error" in response.get_json()


def test_frontend_iso_builder_zero_pads_values():
    script = r"""
const fs = require('fs');
global.window = {};
global.document = { addEventListener: () => {} };
const source = fs.readFileSync('static/js/main.js', 'utf8');
eval(source);
console.log(JSON.stringify([
  window.buildIsoUtcString('10', '1', '2016', '1', '31'),
  window.buildIsoUtcString('8', '2', '2016', '14', '39')
]));
"""
    result = subprocess.run(
        ["node", "-e", script],
        check=True,
        capture_output=True,
        text=True,
    )
    assert json.loads(result.stdout) == [
        "2016-01-10T01:31:00Z",
        "2016-02-08T14:39:00Z",
    ]


def test_frontend_iso_builder_rejects_empty_values_before_api_call():
    script = r"""
const fs = require('fs');
global.window = {};
global.document = { addEventListener: () => {} };
const source = fs.readFileSync('static/js/main.js', 'utf8');
eval(source);
try {
  window.buildIsoUtcString('', '2', '2016', '14', '39');
} catch (error) {
  console.log(error.message);
}
"""
    result = subprocess.run(
        ["node", "-e", script],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "Lutfen gun, ay, yil, saat ve dakika alanlarini doldurun." in result.stdout


def _has_role(collection, role):
    return any(
        feature.get("properties", {}).get("geometry_role") == role
        for feature in collection.get("features", [])
    )


def _first_role(collection, role):
    return next(
        feature
        for feature in collection.get("features", [])
        if feature.get("properties", {}).get("geometry_role") == role
    )


def _role_count(collection, role):
    return sum(
        1
        for feature in collection.get("features", [])
        if feature.get("properties", {}).get("geometry_role") == role
    )


def _has_world_copy(collection):
    return any(
        feature.get("properties", {}).get("world_copy") is True
        for feature in collection.get("features", [])
    )
