"""Bounded local first-visibility head cap helpers."""

from __future__ import annotations

import math


def normalize_vector(v: tuple[float, float]) -> tuple[float, float]:
    dx, dy = v
    if not math.isfinite(dx) or not math.isfinite(dy):
        return (0.0, 0.0)
    length = math.hypot(dx, dy)
    if length == 0.0:
        return (0.0, 0.0)
    return dx / length, dy / length


def cubic_bezier(
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    p3: tuple[float, float],
    samples: int = 64,
) -> list[tuple[float, float]]:
    """Build a cubic Bezier from p0 to p3."""

    if samples <= 0:
        raise ValueError("samples must be positive")
    p0 = _clean_point(p0)
    p1 = _clean_point(p1)
    p2 = _clean_point(p2)
    p3 = _clean_point(p3)
    points: list[tuple[float, float]] = []
    for sample in range(samples + 1):
        t = sample / samples
        omt = 1.0 - t
        points.append(
            _clean_point(
                (
                    omt * omt * omt * p0[0]
                    + 3.0 * omt * omt * t * p1[0]
                    + 3.0 * omt * t * t * p2[0]
                    + t * t * t * p3[0],
                    omt * omt * omt * p0[1]
                    + 3.0 * omt * omt * t * p1[1]
                    + 3.0 * omt * t * t * p2[1]
                    + t * t * t * p3[1],
                )
            )
        )
    points[0] = p0
    points[-1] = p3
    return points


def build_local_head_cap(
    upper0: tuple[float, float],
    upper1: tuple[float, float],
    center0: tuple[float, float],
    lower0: tuple[float, float],
    lower1: tuple[float, float],
    samples: int = 64,
    tangent_scale: float = 0.25,
    center_pull: float = 0.35,
    max_radius_factor: float = 1.5,
) -> list[tuple[float, float]]:
    """Build a bounded rounded cap around section0."""

    if samples <= 0:
        raise ValueError("samples must be positive")
    if tangent_scale < 0.0:
        raise ValueError("tangent_scale must be non-negative")
    if not 0.0 <= center_pull <= 1.0:
        raise ValueError("center_pull must be in [0, 1]")
    if max_radius_factor <= 0.0:
        raise ValueError("max_radius_factor must be positive")

    upper0 = _clean_point(upper0)
    upper1 = _clean_point(upper1)
    center0 = _clean_point(center0)
    lower0 = _clean_point(lower0)
    lower1 = _clean_point(lower1)
    base_width = max(_distance(upper0, lower0), 1e-9)
    max_radius = base_width * max_radius_factor
    upper_tangent = normalize_vector((upper0[0] - upper1[0], upper0[1] - upper1[1]))
    lower_tangent = normalize_vector((lower0[0] - lower1[0], lower0[1] - lower1[1]))
    p1 = (
        upper0[0] + upper_tangent[0] * base_width * tangent_scale,
        upper0[1] + upper_tangent[1] * base_width * tangent_scale,
    )
    p2 = (
        lower0[0] + lower_tangent[0] * base_width * tangent_scale,
        lower0[1] + lower_tangent[1] * base_width * tangent_scale,
    )
    p1 = _pull_toward_center(p1, center0, center_pull)
    p2 = _pull_toward_center(p2, center0, center_pull)
    p1 = clamp_point_to_radius(p1, center0, max_radius)
    p2 = clamp_point_to_radius(p2, center0, max_radius)
    cap = cubic_bezier(upper0, p1, p2, lower0, samples=samples)
    return [clamp_point_to_radius(point, center0, max_radius) for point in cap]


def clamp_point_to_radius(
    point: tuple[float, float],
    center: tuple[float, float],
    max_radius: float,
) -> tuple[float, float]:
    if max_radius <= 0.0:
        raise ValueError("max_radius must be positive")
    point = _clean_point(point)
    center = _clean_point(center)
    dx = point[0] - center[0]
    dy = point[1] - center[1]
    distance = math.hypot(dx, dy)
    if distance <= max_radius or distance == 0.0:
        return point
    scale = max_radius / distance
    return _clean_point((center[0] + dx * scale, center[1] + dy * scale))


def _pull_toward_center(
    point: tuple[float, float],
    center: tuple[float, float],
    center_pull: float,
) -> tuple[float, float]:
    return _clean_point(
        (
            point[0] * (1.0 - center_pull) + center[0] * center_pull,
            point[1] * (1.0 - center_pull) + center[1] * center_pull,
        )
    )


def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _clean_point(point: tuple[float, float]) -> tuple[float, float]:
    lon, lat = point
    if not math.isfinite(lon) or not math.isfinite(lat):
        raise ValueError("point coordinates must be finite")
    return lon, max(-90.0, min(90.0, lat))
