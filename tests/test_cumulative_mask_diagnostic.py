from datetime import datetime, timezone
import math

from src.cumulative_mask_diagnostic import (
    build_cumulative_mask_diagnostic,
    build_mask_grid,
    cell_polygon_coordinates,
    extract_boundary_cells,
    interpolate_section_pair_samples,
    paint_visible_cells,
)


def _section(index, lon0, lat2=20.0, lat0=0.0, lat1=-20.0):
    return {
        "index": index,
        "time_utc": datetime(2016, 1, 10, 14, 0, tzinfo=timezone.utc),
        "lon2_deg_360": lon0 - 5.0,
        "lon0_deg_360": lon0,
        "lon1_deg_360": lon0 + 5.0,
        "lat2_deg": lat2,
        "lat0_deg": lat0,
        "lat1_deg": lat1,
    }


def test_build_mask_grid_creates_centers():
    grid = build_mask_grid(lon_step=10.0, lat_step=10.0, min_lat=-20.0, max_lat=20.0)

    assert grid["lon_count"] == 36
    assert grid["lat_count"] == 4
    assert grid["lon_centers"][0] == -175.0
    assert grid["lat_centers"][0] == -15.0


def test_interpolate_section_pair_samples_uses_local_unwrapped_longitudes():
    sections = [_section(0, 176.0), _section(1, 207.0)]
    samples = interpolate_section_pair_samples(sections, interpolation_steps=4)
    lons = [float(sample["lon_center"]) for sample in samples]

    assert lons[0] == 176.0
    assert lons[-1] == 207.0
    assert max(abs(b - a) for a, b in zip(lons, lons[1:])) < 10.0


def test_paint_visible_cells_marks_latitude_range():
    grid = build_mask_grid(lon_step=10.0, lat_step=10.0, min_lat=-30.0, max_lat=30.0)
    samples = [
        {
            "lon_center": 0.0,
            "lat_upper": 15.0,
            "lat_lower": -15.0,
            "section_index": 0,
            "next_section_index": 0,
            "interpolation_t": 0.0,
        }
    ]
    visible = paint_visible_cells(samples, grid)
    painted_lats = {grid["lat_centers"][lat_index] for _lon_index, lat_index in visible}

    assert painted_lats == {-15.0, -5.0, 5.0, 15.0}


def test_extract_boundary_cells_marks_cells_touching_invisible_neighbors():
    visible = {(1, 1), (1, 2), (2, 1), (2, 2)}
    boundary = extract_boundary_cells(visible, lon_count=4, lat_count=4)

    assert boundary == visible


def test_build_cumulative_mask_diagnostic_outputs_finite_cells():
    sections = [_section(0, 10.0), _section(1, 20.0), _section(2, 30.0)]
    result = build_cumulative_mask_diagnostic(
        sections,
        lon_step=10.0,
        lat_step=10.0,
        min_lat=-40.0,
        max_lat=40.0,
        interpolation_steps=2,
    )

    assert result["visible_cells"]
    assert result["boundary_cells"]
    ring = cell_polygon_coordinates(next(iter(result["visible_cells"])), result["grid"])
    for lon, lat in ring:
        assert math.isfinite(lon)
        assert math.isfinite(lat)
        assert -180.0 <= lon <= 180.0
        assert -90.0 <= lat <= 90.0
