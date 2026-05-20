import json
from datetime import datetime, timezone

from src.batch_geojson import (
    build_batch_geojson,
    build_boundary_alternatives_batch_geojson,
    build_dual_boundary_batch_geojson,
    build_parabolic_envelope_batch_geojson,
    build_apex_closure_batch_geojson,
    build_head_cap_batch_geojson,
    build_soft_head_batch_geojson,
    build_local_head_cap_batch_geojson,
    build_tangent_head_closure_batch_geojson,
    build_parabola_sampled_batch_geojson,
    build_parabola_envelope_batch_geojson,
    build_head_diagnostic_batch_geojson,
    build_separator_diagnostic_batch_geojson,
    build_cumulative_mask_diagnostic_batch_geojson,
    build_parabola_fit_diagnostic_batch_geojson,
    build_local_frame_diagnostic_batch_geojson,
    build_tangent_head_closure_local_frame_batch_geojson,
    build_tangent_head_local_frame_presets_batch_geojson,
    build_adaptive_apex_batch_geojson,
)
from src.geojson_exporter import max_linestring_longitude_jump


def test_batch_geojson_builds_expected_dense_outputs(tmp_path):
    summaries = build_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 7
    for summary in summaries:
        path = tmp_path / summary["output_path"].split("\\")[-1]
        if not path.exists():
            path = tmp_path / summary["output_path"].split("/")[-1]
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["type"] == "FeatureCollection"
        assert data["properties"]["longitude_convention"] == "legacy-as-east"
        assert any(
            feature["properties"].get("geometry_role") == "first_visibility_marker"
            for feature in data["features"]
        )
        assert any(
            feature["properties"].get("geometry_role") == "dense_boundary_perimeter_candidate"
            for feature in data["features"]
        )
        assert max_linestring_longitude_jump(data) <= 180.0


def test_boundary_alternatives_batch_geojson_builds_expected_outputs(tmp_path):
    summaries = build_boundary_alternatives_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 7
    for summary in summaries:
        path = tmp_path / summary["output_path"].split("\\")[-1]
        if not path.exists():
            path = tmp_path / summary["output_path"].split("/")[-1]
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["type"] == "FeatureCollection"
        assert data["properties"]["mode"] == "boundary-alternatives"
        assert data["properties"]["longitude_convention"] == "legacy-as-east"
        assert any(
            feature["properties"].get("geometry_role") == "first_visibility_marker"
            for feature in data["features"]
        )
        assert max_linestring_longitude_jump(data) <= 180.0


def test_dual_boundary_batch_geojson_builds_expected_outputs(tmp_path):
    summaries = build_dual_boundary_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 2
    for summary in summaries:
        path = tmp_path / summary["output_path"].split("\\")[-1]
        if not path.exists():
            path = tmp_path / summary["output_path"].split("/")[-1]
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["type"] == "FeatureCollection"
        assert data["properties"]["mode"] == "dual-boundary"
        assert data["properties"]["longitude_convention"] == "legacy-as-east"
        assert any(
            feature["properties"].get("geometry_role") == "first_visibility_marker"
            for feature in data["features"]
        )
        assert any(
            feature["properties"].get("geometry_role") == "dual_boundary_candidate"
            for feature in data["features"]
        )
        if data["properties"]["include_center_debug"]:
            assert any(
                feature["properties"].get("boundary_role") == "center_lat0"
                for feature in data["features"]
            )
        assert max_linestring_longitude_jump(data) <= 180.0


def test_parabolic_envelope_batch_geojson_builds_expected_output(tmp_path):
    summaries = build_parabolic_envelope_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 1
    path = tmp_path / summaries[0]["output_path"].split("\\")[-1]
    if not path.exists():
        path = tmp_path / summaries[0]["output_path"].split("/")[-1]
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["type"] == "FeatureCollection"
    assert data["properties"]["mode"] == "parabolic-envelope-boundary"
    assert data["properties"]["longitude_convention"] == "legacy-as-east"
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in data["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "parabolic_envelope_boundary_candidate"
        for feature in data["features"]
    )
    assert max_linestring_longitude_jump(data) <= 180.0


def test_apex_closure_batch_geojson_builds_expected_output(tmp_path):
    summaries = build_apex_closure_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 1
    path = tmp_path / summaries[0]["output_path"].split("\\")[-1]
    if not path.exists():
        path = tmp_path / summaries[0]["output_path"].split("/")[-1]
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["type"] == "FeatureCollection"
    assert data["properties"]["mode"] == "apex-closure-boundary"
    assert data["properties"]["longitude_convention"] == "legacy-as-east"
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in data["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "apex_closure_boundary_candidate"
        for feature in data["features"]
    )
    assert max_linestring_longitude_jump(data) <= 180.0


def test_head_cap_batch_geojson_builds_expected_output(tmp_path):
    summaries = build_head_cap_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 1
    path = tmp_path / summaries[0]["output_path"].split("\\")[-1]
    if not path.exists():
        path = tmp_path / summaries[0]["output_path"].split("/")[-1]
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["type"] == "FeatureCollection"
    assert data["properties"]["mode"] == "head-cap-boundary"
    assert data["properties"]["longitude_convention"] == "legacy-as-east"
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in data["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "head_cap_boundary_candidate"
        for feature in data["features"]
    )
    assert max_linestring_longitude_jump(data) <= 180.0


def test_soft_head_batch_geojson_builds_expected_output(tmp_path):
    summaries = build_soft_head_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 1
    path = tmp_path / summaries[0]["output_path"].split("\\")[-1]
    if not path.exists():
        path = tmp_path / summaries[0]["output_path"].split("/")[-1]
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["type"] == "FeatureCollection"
    assert data["properties"]["mode"] == "soft-head-boundary"
    assert data["properties"]["longitude_convention"] == "legacy-as-east"
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in data["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "soft_head_boundary_candidate"
        for feature in data["features"]
    )
    assert max_linestring_longitude_jump(data) <= 180.0


def test_local_head_cap_batch_geojson_builds_expected_output(tmp_path):
    summaries = build_local_head_cap_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 1
    path = tmp_path / summaries[0]["output_path"].split("\\")[-1]
    if not path.exists():
        path = tmp_path / summaries[0]["output_path"].split("/")[-1]
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["type"] == "FeatureCollection"
    assert data["properties"]["mode"] == "local-head-cap-boundary"
    assert data["properties"]["longitude_convention"] == "legacy-as-east"
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in data["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "local_head_cap_boundary_candidate"
        for feature in data["features"]
    )
    assert max_linestring_longitude_jump(data) <= 180.0


def test_tangent_head_closure_batch_geojson_builds_expected_output(tmp_path):
    summaries = build_tangent_head_closure_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 1
    path = tmp_path / summaries[0]["output_path"].split("\\")[-1]
    if not path.exists():
        path = tmp_path / summaries[0]["output_path"].split("/")[-1]
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["type"] == "FeatureCollection"
    assert data["properties"]["mode"] == "tangent-head-closure-boundary"
    assert data["properties"]["longitude_convention"] == "legacy-as-east"
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in data["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "tangent_head_closure_boundary_candidate"
        for feature in data["features"]
    )
    assert max_linestring_longitude_jump(data) <= 180.0


def test_parabola_sampled_batch_geojson_builds_expected_outputs(tmp_path):
    summaries = build_parabola_sampled_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 2
    modes = {summary["mode"] for summary in summaries}
    assert {"parabola-sampled-debug", "parabola-sampled-boundary"} == modes
    for summary in summaries:
        path = tmp_path / summary["output_path"].split("\\")[-1]
        if not path.exists():
            path = tmp_path / summary["output_path"].split("/")[-1]
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["type"] == "FeatureCollection"
        assert data["properties"]["longitude_convention"] == "legacy-as-east"
        assert any(
            feature["properties"].get("geometry_role") == "first_visibility_marker"
            for feature in data["features"]
        )
        assert max_linestring_longitude_jump(data) <= 180.0


def test_parabola_envelope_batch_geojson_builds_expected_outputs(tmp_path):
    summaries = build_parabola_envelope_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 2
    modes = {summary["mode"] for summary in summaries}
    assert {"parabola-envelope-boundary", "parabola-envelope-debug"} == modes
    for summary in summaries:
        path = tmp_path / summary["output_path"].split("\\")[-1]
        if not path.exists():
            path = tmp_path / summary["output_path"].split("/")[-1]
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["type"] == "FeatureCollection"
        assert data["properties"]["longitude_convention"] == "legacy-as-east"
        assert any(
            feature["properties"].get("geometry_role") == "first_visibility_marker"
            for feature in data["features"]
        )
        assert max_linestring_longitude_jump(data) <= 180.0


def test_head_diagnostic_batch_geojson_builds_expected_outputs(tmp_path):
    summaries = build_head_diagnostic_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 2
    assert {summary["include_head_tangents"] for summary in summaries} == {False, True}
    for summary in summaries:
        path = tmp_path / summary["output_path"].split("\\")[-1]
        if not path.exists():
            path = tmp_path / summary["output_path"].split("/")[-1]
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["type"] == "FeatureCollection"
        assert data["properties"]["mode"] == "head-diagnostic"
        assert data["properties"]["longitude_convention"] == "legacy-as-east"
        assert any(
            feature["properties"].get("geometry_role") == "first_visibility_marker"
            for feature in data["features"]
        )
        assert any(
            feature["properties"].get("geometry_role") == "head_diagnostic_point"
            for feature in data["features"]
        )
        assert max_linestring_longitude_jump(data) <= 180.0


def test_local_frame_diagnostic_batch_geojson_builds_expected_outputs(tmp_path):
    summaries = build_local_frame_diagnostic_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 2
    assert {summary["include_local_frame_tangents"] for summary in summaries} == {False, True}
    for summary in summaries:
        path = tmp_path / summary["output_path"].split("\\")[-1]
        if not path.exists():
            path = tmp_path / summary["output_path"].split("/")[-1]
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["type"] == "FeatureCollection"
        assert data["properties"]["mode"] == "local-frame-diagnostic"
        assert data["properties"]["longitude_convention"] == "legacy-as-east"
        assert any(
            feature["properties"].get("geometry_role") == "first_visibility_marker"
            for feature in data["features"]
        )
        assert any(
            feature["properties"].get("geometry_role") == "local_frame_diagnostic_point"
            for feature in data["features"]
        )
        assert max_linestring_longitude_jump(data) <= 180.0


def test_separator_diagnostic_batch_geojson_builds_expected_output(tmp_path):
    summaries = build_separator_diagnostic_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 1
    path = tmp_path / summaries[0]["output_path"].split("\\")[-1]
    if not path.exists():
        path = tmp_path / summaries[0]["output_path"].split("/")[-1]
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["type"] == "FeatureCollection"
    assert data["properties"]["mode"] == "separator-diagnostic"
    assert data["properties"]["longitude_convention"] == "legacy-as-east"
    assert data["properties"]["include_vertical_scan"] is True
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in data["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "separator_diagnostic_point"
        for feature in data["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "separator_vertical_scan_candidate"
        for feature in data["features"]
    )
    assert max_linestring_longitude_jump(data) <= 180.0


def test_cumulative_mask_diagnostic_batch_geojson_builds_expected_output(tmp_path):
    summaries = build_cumulative_mask_diagnostic_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 1
    path = tmp_path / summaries[0]["output_path"].split("\\")[-1]
    if not path.exists():
        path = tmp_path / summaries[0]["output_path"].split("/")[-1]
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["type"] == "FeatureCollection"
    assert data["properties"]["mode"] == "cumulative-mask-diagnostic"
    assert data["properties"]["longitude_convention"] == "legacy-as-east"
    assert data["properties"]["visible_cell_count"] > 0
    assert data["properties"]["boundary_cell_count"] > 0
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in data["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "cumulative_mask_visible_cell"
        for feature in data["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "cumulative_mask_boundary_cell"
        for feature in data["features"]
    )
    assert max_linestring_longitude_jump(data) <= 180.0


def test_parabola_fit_diagnostic_batch_geojson_builds_expected_output(tmp_path):
    summaries = build_parabola_fit_diagnostic_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 1
    path = tmp_path / summaries[0]["output_path"].split("\\")[-1]
    if not path.exists():
        path = tmp_path / summaries[0]["output_path"].split("/")[-1]
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["type"] == "FeatureCollection"
    assert data["properties"]["mode"] == "parabola-fit-diagnostic"
    assert data["properties"]["longitude_convention"] == "legacy-as-east"
    assert data["properties"]["diagnostic_section_count"] == 4
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in data["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "parabola_fit_original_point"
        for feature in data["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "parabola_fit_curve"
        for feature in data["features"]
    )
    assert max_linestring_longitude_jump(data) <= 180.0


def test_tangent_head_closure_local_frame_batch_geojson_builds_expected_output(tmp_path):
    summaries = build_tangent_head_closure_local_frame_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 1
    path = tmp_path / summaries[0]["output_path"].split("\\")[-1]
    if not path.exists():
        path = tmp_path / summaries[0]["output_path"].split("/")[-1]
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["type"] == "FeatureCollection"
    assert data["properties"]["mode"] == "tangent-head-closure-local-frame"
    assert data["properties"]["longitude_convention"] == "legacy-as-east"
    assert any(
        feature["properties"].get("geometry_role") == "first_visibility_marker"
        for feature in data["features"]
    )
    assert any(
        feature["properties"].get("geometry_role") == "tangent_head_closure_local_frame_boundary_candidate"
        for feature in data["features"]
    )
    assert max_linestring_longitude_jump(data) <= 180.0


def test_tangent_head_local_frame_presets_batch_geojson_builds_outputs_and_manifest(tmp_path):
    summaries = build_tangent_head_local_frame_presets_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 3
    assert {summary["preset"] for summary in summaries} == {
        "conservative",
        "default",
        "stronger_nose",
    }
    manifest_path = tmp_path / "jan_test_tangent_head_local_frame_presets_manifest.json"
    assert manifest_path.exists()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert len(manifest["presets"]) == 3
    for summary in summaries:
        path = tmp_path / summary["output_path"].split("\\")[-1]
        if not path.exists():
            path = tmp_path / summary["output_path"].split("/")[-1]
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["type"] == "FeatureCollection"
        assert data["properties"]["mode"] == "tangent-head-closure-local-frame"
        assert data["properties"]["tangent_head_preset"] == summary["preset"]
        assert any(
            feature["properties"].get("geometry_role") == "tangent_head_closure_local_frame_boundary_candidate"
            for feature in data["features"]
        )
        assert max_linestring_longitude_jump(data) <= 180.0


def test_adaptive_apex_batch_geojson_builds_expected_outputs(tmp_path):
    summaries = build_adaptive_apex_batch_geojson(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        "jan_test",
        tmp_path,
    )

    assert len(summaries) == 2
    assert {summary["mode"] for summary in summaries} == {
        "adaptive-apex-boundary",
        "adaptive-apex-debug",
    }
    for summary in summaries:
        path = tmp_path / summary["output_path"].split("\\")[-1]
        if not path.exists():
            path = tmp_path / summary["output_path"].split("/")[-1]
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["type"] == "FeatureCollection"
        assert data["properties"]["mode"] == summary["mode"]
        assert data["properties"]["longitude_convention"] == "legacy-as-east"
        assert any(
            feature["properties"].get("geometry_role") == "first_visibility_marker"
            for feature in data["features"]
        )
        assert max_linestring_longitude_jump(data) <= 180.0
