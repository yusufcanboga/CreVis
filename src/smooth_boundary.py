"""Polyline densification and Catmull-Rom smoothing helpers."""

from __future__ import annotations

import math


def catmull_rom_chain(
    points: list[tuple[float, float]],
    samples_per_segment: int = 12,
    closed: bool = False,
) -> list[tuple[float, float]]:
    """Return a Catmull-Rom chain that passes through the control points."""

    if samples_per_segment <= 0:
        raise ValueError("samples_per_segment must be positive")
    if len(points) <= 1:
        return [_clean_point(point) for point in points]
    if len(points) == 2:
        return _linear_densify(points, samples_per_segment)

    cleaned = [_clean_point(point) for point in points]
    if closed:
        controls = [cleaned[-1], *cleaned, cleaned[0], cleaned[1]]
        segment_count = len(cleaned)
        start_offset = 1
    else:
        controls = [cleaned[0], *cleaned, cleaned[-1]]
        segment_count = len(cleaned) - 1
        start_offset = 1

    output: list[tuple[float, float]] = [cleaned[0]]
    for segment_index in range(segment_count):
        p0 = controls[start_offset + segment_index - 1]
        p1 = controls[start_offset + segment_index]
        p2 = controls[start_offset + segment_index + 1]
        p3 = controls[start_offset + segment_index + 2]
        for sample in range(1, samples_per_segment + 1):
            t = sample / samples_per_segment
            output.append(_catmull_rom_point(p0, p1, p2, p3, t))

    if not closed:
        output[0] = cleaned[0]
        output[-1] = cleaned[-1]
    return output


def densify_polyline(
    points: list[tuple[float, float]],
    samples_per_segment: int = 12,
) -> list[tuple[float, float]]:
    return catmull_rom_chain(points, samples_per_segment=samples_per_segment, closed=False)


def _linear_densify(
    points: list[tuple[float, float]],
    samples_per_segment: int,
) -> list[tuple[float, float]]:
    p0 = _clean_point(points[0])
    p1 = _clean_point(points[1])
    output = [p0]
    for sample in range(1, samples_per_segment + 1):
        t = sample / samples_per_segment
        lon = p0[0] + (p1[0] - p0[0]) * t
        lat = p0[1] + (p1[1] - p0[1]) * t
        output.append(_clean_point((lon, lat)))
    output[-1] = p1
    return output


def _catmull_rom_point(
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    p3: tuple[float, float],
    t: float,
) -> tuple[float, float]:
    t2 = t * t
    t3 = t2 * t
    lon = 0.5 * (
        (2.0 * p1[0])
        + (-p0[0] + p2[0]) * t
        + (2.0 * p0[0] - 5.0 * p1[0] + 4.0 * p2[0] - p3[0]) * t2
        + (-p0[0] + 3.0 * p1[0] - 3.0 * p2[0] + p3[0]) * t3
    )
    lat = 0.5 * (
        (2.0 * p1[1])
        + (-p0[1] + p2[1]) * t
        + (2.0 * p0[1] - 5.0 * p1[1] + 4.0 * p2[1] - p3[1]) * t2
        + (-p0[1] + 3.0 * p1[1] - 3.0 * p2[1] + p3[1]) * t3
    )
    return _clean_point((lon, lat))


def _clean_point(point: tuple[float, float]) -> tuple[float, float]:
    lon, lat = point
    if not math.isfinite(lon) or not math.isfinite(lat):
        raise ValueError("point coordinates must be finite")
    return lon, max(-90.0, min(90.0, lat))
