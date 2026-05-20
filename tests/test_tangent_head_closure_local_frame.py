from datetime import datetime, timezone
import math

from src.dense_legacy_sections import build_dense_legacy_sections
from src.local_longitude_frame import normalize_lon_180, unwrap_sections_for_local_head
from src.tangent_head_closure_local_frame import build_tangent_head_closure_local_frame


def _feb_sections():
    return build_dense_legacy_sections(
        datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=12,
    )


def test_february_raw_jump_large_but_local_jump_small():
    result = build_tangent_head_closure_local_frame(_feb_sections())

    assert result["raw_max_adjacent_lon_jump"]["center_lat0"] > 180.0
    assert result["raw_max_adjacent_lon_jump"]["lower_lat1"] > 180.0
    assert result["local_max_adjacent_lon_jump"]["center_lat0"] < 30.0
    assert result["local_max_adjacent_lon_jump"]["lower_lat1"] < 30.0


def test_build_tangent_head_closure_local_frame_outputs_finite_points():
    result = build_tangent_head_closure_local_frame(_feb_sections())

    assert result["points"]
    for lon, lat in result["points"]:
        assert math.isfinite(lon)
        assert math.isfinite(lat)
        assert -90.0 <= lat <= 90.0
        assert -180.0 <= normalize_lon_180(lon) <= 180.0


def test_boundary_start_and_end_match_outer_upper_lower_local_frame():
    sections = _feb_sections()
    rows = unwrap_sections_for_local_head(sections, reference="center0", count=len(sections))
    result = build_tangent_head_closure_local_frame(sections)

    assert result["points"][0] == rows[-1]["upper"]
    assert result["points"][-1] == rows[-1]["lower"]


def test_parameter_change_changes_cap_shape():
    sections = _feb_sections()
    default = build_tangent_head_closure_local_frame(sections)
    changed = build_tangent_head_closure_local_frame(
        sections,
        tangent_scale=0.1,
        nose_forward_scale=0.1,
    )

    assert default["points"] != changed["points"]
