"""Local tangent-continuous first-visibility head closure helpers."""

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
    if distance == 0.0 or distance <= max_radius:
        return point
    scale = max_radius / distance
    return _clean_point((center[0] + dx * scale, center[1] + dy * scale))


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


def estimate_head_tangent(
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float] | None = None,
) -> tuple[float, float]:
    """Estimate the outward tangent at the head side."""

    p0 = _clean_point(p0)
    p1 = _clean_point(p1)
    if p2 is None:
        reference = p1
    else:
        p2 = _clean_point(p2)
        reference = ((p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0)
    tangent = normalize_vector((p0[0] - reference[0], p0[1] - reference[1]))
    if tangent == (0.0, 0.0):
        tangent = normalize_vector((p0[0] - p1[0], p0[1] - p1[1]))
    return tangent


def build_tangent_head_closure(
    upper0: tuple[float, float],
    upper1: tuple[float, float],
    upper2: tuple[float, float],
    center0: tuple[float, float],
    lower0: tuple[float, float],
    lower1: tuple[float, float],
    lower2: tuple[float, float],
    samples: int = 64,
    tangent_scale: float = 0.42,
    nose_forward_scale: float = 0.35,
    center_pull: float = 0.15,
    max_radius_factor: float = 1.8,
) -> list[tuple[float, float]]:
    """Build a local tangent-continuous rounded closure from upper0 to lower0."""

    if samples <= 0:
        raise ValueError("samples must be positive")
    if tangent_scale < 0.0 or nose_forward_scale < 0.0:
        raise ValueError("scale values must be non-negative")
    if not 0.0 <= center_pull <= 1.0:
        raise ValueError("center_pull must be in [0, 1]")
    if max_radius_factor <= 0.0:
        raise ValueError("max_radius_factor must be positive")

    upper0 = _clean_point(upper0)
    upper1 = _clean_point(upper1)
    upper2 = _clean_point(upper2)
    center0 = _clean_point(center0)
    lower0 = _clean_point(lower0)
    lower1 = _clean_point(lower1)
    lower2 = _clean_point(lower2)
    base_width = max(_distance(upper0, lower0), 1e-9)
    max_radius = base_width * max_radius_factor
    upper_tangent = estimate_head_tangent(upper0, upper1, upper2)
    lower_tangent = estimate_head_tangent(lower0, lower1, lower2)
    midpoint_ul = ((upper0[0] + lower0[0]) / 2.0, (upper0[1] + lower0[1]) / 2.0)
    nose_direction = normalize_vector(
        (upper_tangent[0] + lower_tangent[0], upper_tangent[1] + lower_tangent[1])
    )
    if nose_direction == (0.0, 0.0):
        nose_direction = normalize_vector((center0[0] - midpoint_ul[0], center0[1] - midpoint_ul[1]))
    if nose_direction == (0.0, 0.0):
        nose_direction = _normal_from_chord(upper0, lower0)
    nose_point = (
        midpoint_ul[0] + nose_direction[0] * base_width * nose_forward_scale,
        midpoint_ul[1] + nose_direction[1] * base_width * nose_forward_scale,
    )
    nose_point = clamp_point_to_radius(nose_point, center0, max_radius)
    anchor = (
        nose_point[0] * (1.0 - center_pull) + center0[0] * center_pull,
        nose_point[1] * (1.0 - center_pull) + center0[1] * center_pull,
    )
    p1 = (
        upper0[0] + upper_tangent[0] * base_width * tangent_scale,
        upper0[1] + upper_tangent[1] * base_width * tangent_scale,
    )
    p2 = (
        lower0[0] + lower_tangent[0] * base_width * tangent_scale,
        lower0[1] + lower_tangent[1] * base_width * tangent_scale,
    )
    p1 = (p1[0] * 0.75 + anchor[0] * 0.25, p1[1] * 0.75 + anchor[1] * 0.25)
    p2 = (p2[0] * 0.75 + anchor[0] * 0.25, p2[1] * 0.75 + anchor[1] * 0.25)
    p1 = clamp_point_to_radius(p1, center0, max_radius)
    p2 = clamp_point_to_radius(p2, center0, max_radius)
    cap = cubic_bezier(upper0, p1, p2, lower0, samples=samples)
    return [clamp_point_to_radius(point, center0, max_radius) for point in cap]


def _normal_from_chord(
    upper0: tuple[float, float],
    lower0: tuple[float, float],
) -> tuple[float, float]:
    chord = (lower0[0] - upper0[0], lower0[1] - upper0[1])
    return normalize_vector((-chord[1], chord[0]))


def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _clean_point(point: tuple[float, float]) -> tuple[float, float]:
    lon, lat = point
    if not math.isfinite(lon) or not math.isfinite(lat):
        raise ValueError("point coordinates must be finite")
    return lon, max(-90.0, min(90.0, lat))
