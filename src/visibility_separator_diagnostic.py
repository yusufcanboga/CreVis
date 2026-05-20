"""Diagnostic helpers for interpreting legacy triplets as separator samples."""

from __future__ import annotations

import math


def compute_separator_formula_values(section: dict[str, object]) -> dict[str, object]:
    """
    Return a diagnostic upper/best/lower interpretation of one legacy section.

    This does not evaluate the visibility function. It only exposes the legacy
    LAT2/LAT0/LAT1 and LON2/LON0/LON1 rows with separator terminology.
    """

    upper = {
        "lon": float(section["lon2_deg_360"]),
        "lat": float(section["lat2_deg"]),
        "interpreted_role": "upper_visibility_limit",
    }
    best = {
        "lon": float(section["lon0_deg_360"]),
        "lat": float(section["lat0_deg"]),
        "interpreted_role": "best_visibility_point",
    }
    lower = {
        "lon": float(section["lon1_deg_360"]),
        "lat": float(section["lat1_deg"]),
        "interpreted_role": "lower_visibility_limit",
    }
    _assert_finite_points(upper, best, lower)
    return {
        "section_index": section["index"],
        "time_utc": _format_time(section),
        "best": best,
        "upper": upper,
        "lower": lower,
        "upper_delta_lat_from_best": upper["lat"] - best["lat"],
        "lower_delta_lat_from_best": best["lat"] - lower["lat"],
        "upper_lower_span": upper["lat"] - lower["lat"],
    }


def build_separator_diagnostic_grid(
    sections: list[dict[str, object]],
) -> list[dict[str, object]]:
    """Return separator diagnostic rows for all sections."""

    return [compute_separator_formula_values(section) for section in sections]


def estimate_vertical_limit_scan_from_triplet(
    section: dict[str, object],
    samples: int = 41,
) -> list[tuple[float, float]]:
    """
    Produce diagnostic vertical-scan candidate points from lower to upper.

    This is not a canonical visibility calculation. It samples the legacy
    lower-center-upper triplet so the paper's vertical scan idea can be viewed
    without changing any boundary algorithm.
    """

    if samples < 3:
        raise ValueError("samples must be at least 3")

    lower = (float(section["lon1_deg_360"]), float(section["lat1_deg"]))
    center = (float(section["lon0_deg_360"]), float(section["lat0_deg"]))
    upper = (float(section["lon2_deg_360"]), float(section["lat2_deg"]))
    midpoint_index = samples // 2
    points: list[tuple[float, float]] = []
    for index in range(samples):
        if index <= midpoint_index:
            t = 0.0 if midpoint_index == 0 else index / midpoint_index
            point = _lerp_point(lower, center, t)
        else:
            denominator = samples - 1 - midpoint_index
            t = (index - midpoint_index) / denominator
            point = _lerp_point(center, upper, t)
        points.append((_clean_lon(point[0]), _clamp_lat(point[1])))

    _assert_finite_tuples(points)
    return points


def build_vertical_scan_diagnostic(
    sections: list[dict[str, object]],
    samples_per_section: int = 41,
) -> list[dict[str, object]]:
    """Return diagnostic vertical scan rows for the provided sections."""

    return [
        {
            "section_index": section["index"],
            "time_utc": _format_time(section),
            "samples": estimate_vertical_limit_scan_from_triplet(
                section,
                samples=samples_per_section,
            ),
        }
        for section in sections
    ]


def _lerp_point(
    a: tuple[float, float],
    b: tuple[float, float],
    t: float,
) -> tuple[float, float]:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def _clean_lon(lon: float) -> float:
    if not math.isfinite(lon):
        raise ValueError("longitude must be finite")
    return lon


def _clamp_lat(lat: float) -> float:
    if not math.isfinite(lat):
        raise ValueError("latitude must be finite")
    return max(-90.0, min(90.0, lat))


def _assert_finite_points(*points: dict[str, float | str]) -> None:
    for point in points:
        lon = float(point["lon"])
        lat = float(point["lat"])
        if not math.isfinite(lon) or not math.isfinite(lat):
            raise ValueError("separator point coordinates must be finite")


def _assert_finite_tuples(points: list[tuple[float, float]]) -> None:
    for lon, lat in points:
        if not math.isfinite(lon) or not math.isfinite(lat):
            raise ValueError("vertical scan coordinates must be finite")


def _format_time(section: dict[str, object]) -> str:
    value = section["time_utc"]
    return value.isoformat().replace("+00:00", "Z")
