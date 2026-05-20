"""Nose/tip cap helpers for boundary candidates."""

from __future__ import annotations

import math

from .geojson_exporter import LEGACY_AS_EAST, legacy_lon_to_geojson_lon, unwrap_lon_sequence
from .smooth_boundary import catmull_rom_chain


def quadratic_bezier(
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    samples: int = 24,
) -> list[tuple[float, float]]:
    """Build a quadratic Bezier from p0 to p2 controlled by p1."""

    if samples <= 0:
        raise ValueError("samples must be positive")

    p0 = _clean_point(p0)
    p1 = _clean_point(p1)
    p2 = _clean_point(p2)
    points = []
    for sample in range(samples + 1):
        t = sample / samples
        one_minus_t = 1.0 - t
        lon = one_minus_t * one_minus_t * p0[0] + 2.0 * one_minus_t * t * p1[0] + t * t * p2[0]
        lat = one_minus_t * one_minus_t * p0[1] + 2.0 * one_minus_t * t * p1[1] + t * t * p2[1]
        points.append(_clean_point((lon, lat)))
    points[0] = p0
    points[-1] = p2
    return points


def build_parabolic_nose_cap(
    upper_point: tuple[float, float],
    center_point: tuple[float, float],
    lower_point: tuple[float, float],
    samples: int = 24,
) -> list[tuple[float, float]]:
    return quadratic_bezier(upper_point, center_point, lower_point, samples=samples)


def build_multi_section_nose_cap(
    sections: list[dict[str, object]],
    nose_section_count: int = 3,
    samples: int = 32,
    longitude_convention: str = LEGACY_AS_EAST,
) -> list[tuple[float, float]]:
    """
    Build a local smooth nose using the first dense legacy sections.

    Returned points are in continuous east-positive longitude space, ready for
    dateline-safe export. This is a local geometry operation only; it does not
    change the section coordinate calculations.
    """

    if nose_section_count < 2:
        raise ValueError("nose_section_count must be at least 2")
    if len(sections) < nose_section_count:
        raise ValueError("not enough sections for requested nose_section_count")
    if samples <= 0:
        raise ValueError("samples must be positive")

    nose_sections = sections[:nose_section_count]
    control_points_legacy: list[tuple[float, float]] = []

    for section in reversed(nose_sections):
        control_points_legacy.append(
            (float(section["lon2_deg_360"]), float(section["lat2_deg"]))
        )

    first = nose_sections[0]
    control_points_legacy.append((float(first["lon0_deg_360"]), float(first["lat0_deg"])))
    control_points_legacy.append((float(first["lon1_deg_360"]), float(first["lat1_deg"])))

    for section in nose_sections[1:]:
        control_points_legacy.append(
            (float(section["lon1_deg_360"]), float(section["lat1_deg"]))
        )

    east_lons = [
        legacy_lon_to_geojson_lon(lon, longitude_convention)
        for lon, _lat in control_points_legacy
    ]
    continuous_lons = unwrap_lon_sequence(east_lons)
    control_points = [
        _clean_point((lon, lat))
        for lon, (_legacy_lon, lat) in zip(continuous_lons, control_points_legacy)
    ]

    smoothed = catmull_rom_chain(
        control_points,
        samples_per_segment=samples,
        closed=False,
    )
    smoothed[0] = control_points[0]
    smoothed[-1] = control_points[-1]
    return smoothed


def _clean_point(point: tuple[float, float]) -> tuple[float, float]:
    lon, lat = point
    if not math.isfinite(lon) or not math.isfinite(lat):
        raise ValueError("point coordinates must be finite")
    return lon, max(-90.0, min(90.0, lat))
