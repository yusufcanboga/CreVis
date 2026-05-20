"""Diagnostic quadratic fits through legacy upper/best/lower triplets."""

from __future__ import annotations

import math

from .geojson_exporter import (
    EAST_POSITIVE,
    LEGACY_AS_EAST,
    legacy_lon_to_geojson_lon,
    line_features_dateline_safe_from_east_points,
    point_feature,
)
from .local_longitude_frame import normalize_lon_180, unwrap_lon_near


NEAR_LINEAR_EPSILON = 1e-10


def fit_lon_as_quadratic_of_lat(
    points: list[tuple[float, float]],
) -> tuple[float, float, float]:
    """
    Fit lon = a*lat^2 + b*lat + c through exactly three points.

    Points are `(lat, local_lon)` pairs. Raises ValueError for degenerate
    latitude samples.
    """

    if len(points) != 3:
        raise ValueError("exactly three points are required")
    (x1, y1), (x2, y2), (x3, y3) = [(float(x), float(y)) for x, y in points]
    for value in (x1, y1, x2, y2, x3, y3):
        if not math.isfinite(value):
            raise ValueError("quadratic fit values must be finite")
    denominator = (x1 - x2) * (x1 - x3) * (x2 - x3)
    if abs(denominator) < 1e-12:
        raise ValueError("degenerate latitudes for quadratic fit")

    a = (
        x3 * (y2 - y1)
        + x2 * (y1 - y3)
        + x1 * (y3 - y2)
    ) / denominator
    b = (
        x3 * x3 * (y1 - y2)
        + x2 * x2 * (y3 - y1)
        + x1 * x1 * (y2 - y3)
    ) / denominator
    c = (
        x2 * x3 * (x2 - x3) * y1
        + x3 * x1 * (x3 - x1) * y2
        + x1 * x2 * (x1 - x2) * y3
    ) / denominator
    return a, b, c


def evaluate_quadratic(
    coeffs: tuple[float, float, float],
    lat: float,
) -> float:
    """Evaluate lon = a*lat^2 + b*lat + c."""

    a, b, c = coeffs
    value = a * lat * lat + b * lat + c
    if not math.isfinite(value):
        raise ValueError("quadratic evaluation must be finite")
    return value


def quadratic_vertex(
    coeffs: tuple[float, float, float],
) -> dict[str, float | bool | None]:
    """Return vertex metadata for lon = a*lat^2 + b*lat + c."""

    a, b, _c = coeffs
    if abs(a) < NEAR_LINEAR_EPSILON:
        return {
            "near_linear": True,
            "vertex_lat": None,
            "vertex_lon": None,
        }
    vertex_lat = -b / (2.0 * a)
    vertex_lon = evaluate_quadratic(coeffs, vertex_lat)
    return {
        "near_linear": False,
        "vertex_lat": vertex_lat,
        "vertex_lon": vertex_lon,
    }


def build_section_parabola_fit(
    section: dict[str, object],
    local_frame_reference_lon: float | None = None,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    """Fit a diagnostic lon=f(lat) parabola through one section triplet."""

    raw_points = _section_raw_points(section, longitude_convention)
    reference_lon = (
        float(local_frame_reference_lon)
        if local_frame_reference_lon is not None
        else raw_points["best_lat0"][0]
    )
    local_points = {
        branch: (unwrap_lon_near(lon, reference_lon), lat)
        for branch, (lon, lat) in raw_points.items()
    }
    fit_points = [
        (local_points["upper_lat2"][1], local_points["upper_lat2"][0]),
        (local_points["best_lat0"][1], local_points["best_lat0"][0]),
        (local_points["lower_lat1"][1], local_points["lower_lat1"][0]),
    ]
    coeffs = fit_lon_as_quadratic_of_lat(fit_points)
    vertex = quadratic_vertex(coeffs)
    best_lon = local_points["best_lat0"][0]
    lower_lat = local_points["lower_lat1"][1]
    upper_lat = local_points["upper_lat2"][1]
    vertex_lon = vertex["vertex_lon"]
    vertex_lat = vertex["vertex_lat"]
    vertex_delta = None if vertex_lon is None else float(vertex_lon) - best_lon
    return {
        "section_index": int(section["index"]),
        "time_utc": section["time_utc"].isoformat().replace("+00:00", "Z"),
        "raw_points": raw_points,
        "local_points": local_points,
        "reference_lon": reference_lon,
        "coeffs": coeffs,
        "near_linear": bool(vertex["near_linear"]),
        "vertex_lat": vertex_lat,
        "vertex_local_lon": vertex_lon,
        "vertex_raw_lon": None if vertex_lon is None else normalize_lon_180(float(vertex_lon)),
        "vertex_relative_to_best_lon": _relative_to_best(vertex_delta),
        "vertex_distance_from_best_lon_deg": vertex_delta,
        "inside_upper_lower_lat_range": (
            False
            if vertex_lat is None
            else min(lower_lat, upper_lat) <= float(vertex_lat) <= max(lower_lat, upper_lat)
        ),
    }


def build_parabola_fit_diagnostic_features(
    sections: list[dict[str, object]],
    count: int = 4,
    samples_per_curve: int = 64,
    longitude_convention: str = LEGACY_AS_EAST,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Return diagnostic GeoJSON features and fit rows for first count sections."""

    if count < 1:
        raise ValueError("count must be at least 1")
    if samples_per_curve < 3:
        raise ValueError("samples_per_curve must be at least 3")
    selected = list(sections[:count])
    if not selected:
        return [], []

    reference_lon = legacy_lon_to_geojson_lon(
        float(selected[0]["lon0_deg_360"]),
        longitude_convention,
    )
    features: list[dict[str, object]] = []
    rows = []
    for section in selected:
        row = build_section_parabola_fit(
            section,
            local_frame_reference_lon=reference_lon,
            longitude_convention=longitude_convention,
        )
        rows.append(row)
        features.extend(_original_point_features(row))
        features.extend(_curve_features(row, samples_per_curve))
        features.extend(_vertex_features(row))
        features.extend(_triplet_features(row))
    return features, rows


def _section_raw_points(
    section: dict[str, object],
    longitude_convention: str,
) -> dict[str, tuple[float, float]]:
    return {
        "upper_lat2": (
            legacy_lon_to_geojson_lon(float(section["lon2_deg_360"]), longitude_convention),
            float(section["lat2_deg"]),
        ),
        "best_lat0": (
            legacy_lon_to_geojson_lon(float(section["lon0_deg_360"]), longitude_convention),
            float(section["lat0_deg"]),
        ),
        "lower_lat1": (
            legacy_lon_to_geojson_lon(float(section["lon1_deg_360"]), longitude_convention),
            float(section["lat1_deg"]),
        ),
    }


def _original_point_features(row: dict[str, object]) -> list[dict[str, object]]:
    features = []
    for branch in ("upper_lat2", "best_lat0", "lower_lat1"):
        raw_lon, lat = row["raw_points"][branch]
        local_lon, _local_lat = row["local_points"][branch]
        features.append(
            point_feature(
                raw_lon,
                lat,
                {
                    "geometry_role": "parabola_fit_original_point",
                    "section_index": row["section_index"],
                    "branch": branch,
                    "raw_lon": raw_lon,
                    "local_lon": local_lon,
                    "lat": lat,
                    "experimental": True,
                },
                longitude_convention=EAST_POSITIVE,
            )
        )
    return features


def _curve_features(
    row: dict[str, object],
    samples_per_curve: int,
) -> list[dict[str, object]]:
    lower_lat = row["local_points"]["lower_lat1"][1]
    upper_lat = row["local_points"]["upper_lat2"][1]
    lat_min = min(lower_lat, upper_lat)
    lat_max = max(lower_lat, upper_lat)
    coeffs = row["coeffs"]
    points = []
    for index in range(samples_per_curve):
        t = index / (samples_per_curve - 1)
        lat = lat_min + (lat_max - lat_min) * t
        lon = evaluate_quadratic(coeffs, lat)
        points.append((lon, max(-90.0, min(90.0, lat))))
    a, b, c = coeffs
    return line_features_dateline_safe_from_east_points(
        points,
        {
            "geometry_role": "parabola_fit_curve",
            "section_index": row["section_index"],
            "equation": "lon = a*lat^2 + b*lat + c",
            "a": a,
            "b": b,
            "c": c,
            "near_linear": row["near_linear"],
            "samples": samples_per_curve,
            "experimental": True,
        },
    )


def _vertex_features(row: dict[str, object]) -> list[dict[str, object]]:
    if row["vertex_lat"] is None or row["vertex_local_lon"] is None:
        return []
    vertex_lat = max(-90.0, min(90.0, float(row["vertex_lat"])))
    vertex_lon = float(row["vertex_local_lon"])
    return [
        point_feature(
            normalize_lon_180(vertex_lon),
            vertex_lat,
            {
                "geometry_role": "parabola_fit_vertex",
                "section_index": row["section_index"],
                "vertex_lat": row["vertex_lat"],
                "vertex_local_lon": row["vertex_local_lon"],
                "vertex_raw_lon": row["vertex_raw_lon"],
                "vertex_relative_to_best_lon": row["vertex_relative_to_best_lon"],
                "vertex_distance_from_best_lon_deg": row["vertex_distance_from_best_lon_deg"],
                "inside_upper_lower_lat_range": row["inside_upper_lower_lat_range"],
                "experimental": True,
            },
            longitude_convention=EAST_POSITIVE,
        )
    ]


def _triplet_features(row: dict[str, object]) -> list[dict[str, object]]:
    points = [
        row["local_points"]["upper_lat2"],
        row["local_points"]["best_lat0"],
        row["local_points"]["lower_lat1"],
    ]
    return line_features_dateline_safe_from_east_points(
        points,
        {
            "geometry_role": "parabola_fit_triplet",
            "section_index": row["section_index"],
            "path": "upper_best_lower",
            "experimental": True,
        },
    )


def _relative_to_best(delta: float | None) -> str:
    if delta is None:
        return "near"
    if abs(delta) < 1e-6:
        return "near"
    return "ahead" if delta > 0.0 else "behind"
