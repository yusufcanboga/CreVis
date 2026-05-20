"""Experimental local parabola samples from legacy upper/center/lower triplets."""

from __future__ import annotations

import math

from .geojson_exporter import LEGACY_AS_EAST, legacy_lon_to_geojson_lon


def section_triplet_to_parabola_samples(
    section: dict[str, object],
    samples: int = 21,
    longitude_convention: str = LEGACY_AS_EAST,
) -> list[tuple[float, float]]:
    """
    Build local quadratic samples through a section's upper/center/lower triplet.

    Returned points are in continuous east-positive lon/lat space. This is an
    experimental debug helper and does not alter the original control points.
    """

    if samples < 3:
        raise ValueError("samples must be at least 3")
    upper, center, lower = _section_triplet_points(section, longitude_convention)
    points: list[tuple[float, float]] = []
    for index in range(samples):
        s = -1.0 + 2.0 * index / (samples - 1)
        points.append(_clean_point(_quadratic_triplet_point(upper, center, lower, s)))
    points[0] = upper
    points[samples // 2] = center
    points[-1] = lower
    return points


def build_parabola_sample_grid(
    sections: list[dict[str, object]],
    samples_per_section: int = 21,
    longitude_convention: str = LEGACY_AS_EAST,
) -> list[dict[str, object]]:
    """Build parabola sample rows for every dense legacy section."""

    grid = []
    for index, section in enumerate(sections):
        upper, center, lower = _section_triplet_points(section, longitude_convention)
        grid.append(
            {
                "section_index": int(section.get("index", index)),
                "time_utc": section.get("time_utc"),
                "samples": section_triplet_to_parabola_samples(
                    section,
                    samples=samples_per_section,
                    longitude_convention=longitude_convention,
                ),
                "upper": upper,
                "center": center,
                "lower": lower,
            }
        )
    return grid


def _section_triplet_points(
    section: dict[str, object],
    longitude_convention: str,
) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float]]:
    center = (
        legacy_lon_to_geojson_lon(float(section["lon0_deg_360"]), longitude_convention),
        float(section["lat0_deg"]),
    )
    upper = (
        _align_lon_to_reference(
            legacy_lon_to_geojson_lon(float(section["lon2_deg_360"]), longitude_convention),
            center[0],
        ),
        float(section["lat2_deg"]),
    )
    lower = (
        _align_lon_to_reference(
            legacy_lon_to_geojson_lon(float(section["lon1_deg_360"]), longitude_convention),
            center[0],
        ),
        float(section["lat1_deg"]),
    )
    return _clean_point(upper), _clean_point(center), _clean_point(lower)


def _quadratic_triplet_point(
    upper: tuple[float, float],
    center: tuple[float, float],
    lower: tuple[float, float],
    s: float,
) -> tuple[float, float]:
    # Fit P(s) = a*s^2 + b*s + c through s=-1 upper, s=0 center, s=1 lower.
    lon = center[0] + 0.5 * (lower[0] - upper[0]) * s + 0.5 * (upper[0] + lower[0] - 2.0 * center[0]) * s * s
    lat = center[1] + 0.5 * (lower[1] - upper[1]) * s + 0.5 * (upper[1] + lower[1] - 2.0 * center[1]) * s * s
    return lon, lat


def _align_lon_to_reference(lon: float, reference_lon: float) -> float:
    aligned = float(lon)
    while aligned - reference_lon > 180.0:
        aligned -= 360.0
    while aligned - reference_lon < -180.0:
        aligned += 360.0
    return aligned


def _clean_point(point: tuple[float, float]) -> tuple[float, float]:
    lon, lat = point
    if not math.isfinite(lon) or not math.isfinite(lat):
        raise ValueError("point coordinates must be finite")
    return lon, max(-90.0, min(90.0, lat))
