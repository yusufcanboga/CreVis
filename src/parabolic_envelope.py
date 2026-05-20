"""Experimental center-blended parabolic envelope helpers."""

from __future__ import annotations

import math

from .geojson_exporter import LEGACY_AS_EAST, legacy_lon_to_geojson_lon, unwrap_lon_sequence


def smoothstep(t: float) -> float:
    """Return cubic smoothstep interpolation in the [0, 1] interval."""

    t = max(0.0, min(1.0, float(t)))
    return t * t * (3.0 - 2.0 * t)


def section_triplet_to_local_frame(section: dict[str, object]) -> dict[str, object]:
    """
    Extract upper/center/lower triplet information from a legacy section.

    The section center is treated as the local reference. This helper keeps the
    raw legacy longitude values because it is a diagnostic per-section frame.
    """

    upper = (float(section["lon2_deg_360"]), float(section["lat2_deg"]))
    center = (float(section["lon0_deg_360"]), float(section["lat0_deg"]))
    lower = (float(section["lon1_deg_360"]), float(section["lat1_deg"]))
    upper_vector = (upper[0] - center[0], upper[1] - center[1])
    lower_vector = (lower[0] - center[0], lower[1] - center[1])
    width = math.hypot(upper[0] - lower[0], upper[1] - lower[1])
    return {
        "upper": upper,
        "center": center,
        "lower": lower,
        "upper_vector": upper_vector,
        "lower_vector": lower_vector,
        "width": width,
    }


def build_parabolic_envelope_points(
    sections: list[dict[str, object]],
    samples_per_section: int = 8,
    envelope_strength: float = 1.0,
    longitude_convention: str = LEGACY_AS_EAST,
) -> list[tuple[float, float]]:
    """
    Build an experimental center-blended envelope from dense legacy sections.

    Returned coordinates are continuous east-positive lon/lat points. The first
    section's upper/lower envelope collapses to center, then opens smoothly
    toward the real upper/lower controls by the final section.
    """

    if len(sections) < 2:
        raise ValueError("at least two sections are required")
    if samples_per_section <= 0:
        raise ValueError("samples_per_section must be positive")
    if envelope_strength <= 0.0:
        raise ValueError("envelope_strength must be positive")

    triplets = [_continuous_triplet_points(sections, longitude_convention, index) for index in range(len(sections))]
    section_count = len(sections)
    upper_env: list[tuple[float, float]] = []
    lower_env: list[tuple[float, float]] = []

    for index, triplet in enumerate(triplets):
        t = index / (section_count - 1)
        blend = min(1.0, smoothstep(t) * envelope_strength)
        center = triplet["center"]
        upper = triplet["upper"]
        lower = triplet["lower"]
        upper_env.append(_clean_point(_blend_from_center(center, upper, blend)))
        lower_env.append(_clean_point(_blend_from_center(center, lower, blend)))

    nose = triplets[0]["center"]
    envelope_line = list(reversed(upper_env)) + [nose] + lower_env
    envelope_line = _dedupe_adjacent_points(envelope_line)
    envelope_line = _linear_densify(envelope_line, samples_per_section)
    unwrapped_lons = unwrap_lon_sequence([lon for lon, _lat in envelope_line])
    return [
        _clean_point((lon, lat))
        for lon, (_original_lon, lat) in zip(unwrapped_lons, envelope_line)
    ]


def _continuous_triplet_points(
    sections: list[dict[str, object]],
    longitude_convention: str,
    index: int,
) -> dict[str, tuple[float, float]]:
    center_lons = [
        legacy_lon_to_geojson_lon(float(section["lon0_deg_360"]), longitude_convention)
        for section in sections
    ]
    center_continuous_lons = unwrap_lon_sequence(center_lons)
    section = sections[index]
    center = (center_continuous_lons[index], float(section["lat0_deg"]))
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
    return {
        "upper": _clean_point(upper),
        "center": _clean_point(center),
        "lower": _clean_point(lower),
    }


def _align_lon_to_reference(lon: float, reference_lon: float) -> float:
    aligned = float(lon)
    while aligned - reference_lon > 180.0:
        aligned -= 360.0
    while aligned - reference_lon < -180.0:
        aligned += 360.0
    return aligned


def _blend_from_center(
    center: tuple[float, float],
    target: tuple[float, float],
    blend: float,
) -> tuple[float, float]:
    lon = center[0] + blend * (target[0] - center[0])
    lat = center[1] + blend * (target[1] - center[1])
    return lon, lat


def _linear_densify(
    points: list[tuple[float, float]],
    samples_per_segment: int,
) -> list[tuple[float, float]]:
    if len(points) <= 1:
        return [_clean_point(point) for point in points]
    output = [_clean_point(points[0])]
    for start, end in zip(points, points[1:]):
        start = _clean_point(start)
        end = _clean_point(end)
        for sample in range(1, samples_per_segment + 1):
            t = sample / samples_per_segment
            lon = start[0] + (end[0] - start[0]) * t
            lat = start[1] + (end[1] - start[1]) * t
            output.append(_clean_point((lon, lat)))
    return output


def _dedupe_adjacent_points(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    deduped: list[tuple[float, float]] = []
    for point in points:
        clean = _clean_point(point)
        if not deduped or clean != deduped[-1]:
            deduped.append(clean)
    return deduped


def _clean_point(point: tuple[float, float]) -> tuple[float, float]:
    lon, lat = point
    if not math.isfinite(lon) or not math.isfinite(lat):
        raise ValueError("point coordinates must be finite")
    return lon, max(-90.0, min(90.0, lat))
