from datetime import datetime, timezone
import math

import pytest

from src.parabola_fit_diagnostic import (
    build_parabola_fit_diagnostic_features,
    build_section_parabola_fit,
    evaluate_quadratic,
    fit_lon_as_quadratic_of_lat,
    quadratic_vertex,
)


def _section(index=0, upper_lon=10.0, best_lon=0.0, lower_lon=10.0):
    return {
        "index": index,
        "time_utc": datetime(2016, 1, 10, 14, 21, tzinfo=timezone.utc),
        "lat2_deg": 10.0,
        "lat0_deg": 0.0,
        "lat1_deg": -10.0,
        "lon2_deg_360": upper_lon,
        "lon0_deg_360": best_lon,
        "lon1_deg_360": lower_lon,
    }


def test_fit_lon_as_quadratic_of_lat_recovers_known_coefficients():
    coeffs = fit_lon_as_quadratic_of_lat([(-1.0, 6.0), (0.0, 3.0), (2.0, 9.0)])

    assert coeffs[0] == pytest.approx(2.0)
    assert coeffs[1] == pytest.approx(-1.0)
    assert coeffs[2] == pytest.approx(3.0)


def test_evaluate_quadratic_and_vertex_work():
    coeffs = (2.0, -4.0, 5.0)

    assert evaluate_quadratic(coeffs, 3.0) == pytest.approx(11.0)
    vertex = quadratic_vertex(coeffs)
    assert vertex["near_linear"] is False
    assert vertex["vertex_lat"] == pytest.approx(1.0)
    assert vertex["vertex_lon"] == pytest.approx(3.0)


def test_quadratic_vertex_marks_near_linear():
    vertex = quadratic_vertex((1e-12, 2.0, 3.0))

    assert vertex["near_linear"] is True
    assert vertex["vertex_lat"] is None
    assert vertex["vertex_lon"] is None


def test_dateline_crossing_section_fits_in_local_frame():
    row = build_section_parabola_fit(
        _section(upper_lon=176.0, best_lon=198.0, lower_lon=207.0),
        local_frame_reference_lon=-162.0,
    )

    local_lons = [point[0] for point in row["local_points"].values()]
    assert max(local_lons) - min(local_lons) < 40.0
    assert row["near_linear"] is False


def test_build_parabola_fit_diagnostic_features_outputs_finite_features():
    features, rows = build_parabola_fit_diagnostic_features(
        [_section(0), _section(1)],
        count=2,
        samples_per_curve=16,
    )

    assert len(rows) == 2
    roles = {feature["properties"].get("geometry_role") for feature in features}
    assert "parabola_fit_original_point" in roles
    assert "parabola_fit_curve" in roles
    assert "parabola_fit_vertex" in roles
    assert "parabola_fit_triplet" in roles
    for feature in features:
        geometry = feature["geometry"]
        coordinates = geometry["coordinates"]
        if geometry["type"] == "Point":
            coordinates = [coordinates]
        elif geometry["type"] == "LineString":
            pass
        for lon, lat in coordinates:
            assert math.isfinite(lon)
            assert math.isfinite(lat)
            assert -180.0 <= lon <= 180.0
            assert -90.0 <= lat <= 90.0


def test_degenerate_latitudes_raise_value_error():
    with pytest.raises(ValueError):
        fit_lon_as_quadratic_of_lat([(0.0, 1.0), (0.0, 2.0), (1.0, 3.0)])
