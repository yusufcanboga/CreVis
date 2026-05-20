"""Experimental tail-tangent apex closure helpers."""

from __future__ import annotations

import math


def estimate_tangent_from_tail(
    points: list[tuple[float, float]],
    tail_count: int = 3,
) -> tuple[float, float]:
    """
    Estimate a normalized tangent from the last tail_count points.

    Points must already be in continuous east-positive coordinate space.
    """

    if tail_count < 2:
        raise ValueError("tail_count must be at least 2")
    if len(points) < 2:
        raise ValueError("at least two points are required")

    tail = points[-min(tail_count, len(points)) :]
    start = tail[0]
    end = tail[-1]
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    length = math.hypot(dx, dy)
    if length == 0.0:
        for previous, current in zip(reversed(tail[:-1]), reversed(tail[1:])):
            dx = current[0] - previous[0]
            dy = current[1] - previous[1]
            length = math.hypot(dx, dy)
            if length > 0.0:
                break
    if length == 0.0:
        raise ValueError("tail points do not define a tangent")
    return dx / length, dy / length


def line_intersection(
    p1: tuple[float, float],
    d1: tuple[float, float],
    p2: tuple[float, float],
    d2: tuple[float, float],
) -> tuple[float, float] | None:
    """Return the intersection of p1 + t*d1 and p2 + u*d2, or None."""

    _check_finite_point(p1)
    _check_finite_point(d1)
    _check_finite_point(p2)
    _check_finite_point(d2)
    det = d2[0] * d1[1] - d1[0] * d2[1]
    if abs(det) < 1e-12:
        return None
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    t = (d2[0] * dy - d2[1] * dx) / det
    return _clean_point((p1[0] + t * d1[0], p1[1] + t * d1[1]))


def estimate_apex_from_upper_lower(
    upper_points: list[tuple[float, float]],
    lower_points: list[tuple[float, float]],
    tail_count: int = 3,
    fallback_scale: float = 1.0,
) -> tuple[tuple[float, float], str]:
    """
    Estimate an apex from upper/lower tail tangents.

    Returns (apex, method), where method is either "intersection" or
    "fallback". Overly distant intersections are rejected in favor of fallback.
    """

    if fallback_scale <= 0.0:
        raise ValueError("fallback_scale must be positive")
    if len(upper_points) < 2 or len(lower_points) < 2:
        raise ValueError("upper and lower trajectories require at least two points")

    upper_end = _clean_point(upper_points[-1])
    lower_end = _clean_point(lower_points[-1])
    upper_tangent = estimate_tangent_from_tail(upper_points, tail_count=tail_count)
    lower_tangent = estimate_tangent_from_tail(lower_points, tail_count=tail_count)
    apex = line_intersection(upper_end, upper_tangent, lower_end, lower_tangent)
    end_distance = max(_distance(upper_end, lower_end), 1e-9)

    if apex is not None:
        upper_apex_distance = _distance(upper_end, apex)
        lower_apex_distance = _distance(lower_end, apex)
        if (
            upper_apex_distance <= end_distance * 5.0
            and lower_apex_distance <= end_distance * 5.0
            and _forward_enough(upper_end, upper_tangent, apex)
            and _forward_enough(lower_end, lower_tangent, apex)
        ):
            return apex, "intersection"

    midpoint = ((upper_end[0] + lower_end[0]) / 2.0, (upper_end[1] + lower_end[1]) / 2.0)
    average_tangent = (
        upper_tangent[0] + lower_tangent[0],
        upper_tangent[1] + lower_tangent[1],
    )
    length = math.hypot(*average_tangent)
    if length < 1e-12:
        average_tangent = (
            (upper_tangent[1] - lower_tangent[1]),
            (-upper_tangent[0] + lower_tangent[0]),
        )
        length = math.hypot(*average_tangent)
    if length < 1e-12:
        average_tangent = (1.0, 0.0)
        length = 1.0
    direction = (average_tangent[0] / length, average_tangent[1] / length)
    fallback_distance = end_distance * fallback_scale
    return _clean_point(
        (
            midpoint[0] + direction[0] * fallback_distance,
            midpoint[1] + direction[1] * fallback_distance,
        )
    ), "fallback"


def quadratic_or_cubic_apex_cap(
    upper_end: tuple[float, float],
    upper_tangent_point: tuple[float, float],
    apex: tuple[float, float],
    lower_tangent_point: tuple[float, float],
    lower_end: tuple[float, float],
    samples: int = 48,
) -> list[tuple[float, float]]:
    """Build a smooth two-quadratic cap from upper_end to lower_end via apex."""

    if samples <= 0:
        raise ValueError("samples must be positive")
    first_count = max(1, samples // 2)
    second_count = max(1, samples - first_count)
    first = _quadratic_bezier(
        upper_end,
        upper_tangent_point,
        apex,
        samples=first_count,
    )
    second = _quadratic_bezier(
        apex,
        lower_tangent_point,
        lower_end,
        samples=second_count,
    )
    return first + second[1:]


def _quadratic_bezier(
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    samples: int,
) -> list[tuple[float, float]]:
    p0 = _clean_point(p0)
    p1 = _clean_point(p1)
    p2 = _clean_point(p2)
    points: list[tuple[float, float]] = []
    for sample in range(samples + 1):
        t = sample / samples
        omt = 1.0 - t
        points.append(
            _clean_point(
                (
                    omt * omt * p0[0] + 2.0 * omt * t * p1[0] + t * t * p2[0],
                    omt * omt * p0[1] + 2.0 * omt * t * p1[1] + t * t * p2[1],
                )
            )
        )
    points[0] = p0
    points[-1] = p2
    return points


def _forward_enough(
    origin: tuple[float, float],
    direction: tuple[float, float],
    point: tuple[float, float],
) -> bool:
    dx = point[0] - origin[0]
    dy = point[1] - origin[1]
    return dx * direction[0] + dy * direction[1] >= -1e-9


def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _check_finite_point(point: tuple[float, float]) -> None:
    if not math.isfinite(point[0]) or not math.isfinite(point[1]):
        raise ValueError("point coordinates must be finite")


def _clean_point(point: tuple[float, float]) -> tuple[float, float]:
    lon, lat = point
    if not math.isfinite(lon) or not math.isfinite(lat):
        raise ValueError("point coordinates must be finite")
    return lon, max(-90.0, min(90.0, lat))
