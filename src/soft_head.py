"""Experimental soft convergence head cap helpers."""

from __future__ import annotations

import math


def normalize_vector(v: tuple[float, float]) -> tuple[float, float]:
    """Return a unit vector, or (0, 0) for a zero/invalid vector."""

    dx, dy = v
    if not math.isfinite(dx) or not math.isfinite(dy):
        return (0.0, 0.0)
    length = math.hypot(dx, dy)
    if length == 0.0:
        return (0.0, 0.0)
    return dx / length, dy / length


def estimate_head_tangent(
    points: list[tuple[float, float]],
    head_count: int = 3,
) -> tuple[tuple[float, float], tuple[float, float]]:
    """
    Estimate the outward head tangent from the first head_count trajectory points.

    The trajectory direction is section0 -> section1 -> section2. The head
    closure direction is the reverse of that trend.
    """

    if head_count < 2:
        raise ValueError("head_count must be at least 2")
    if len(points) < 2:
        raise ValueError("at least two points are required")
    count = min(head_count, len(points))
    p0 = _clean_point(points[0])
    p_tail = _clean_point(points[count - 1])
    direction = normalize_vector((p0[0] - p_tail[0], p0[1] - p_tail[1]))
    if direction == (0.0, 0.0):
        p1 = _clean_point(points[1])
        direction = normalize_vector((p0[0] - p1[0], p0[1] - p1[1]))
    if direction == (0.0, 0.0):
        raise ValueError("head points do not define a tangent")
    return p0, direction


def closest_point_to_lines_least_squares(
    lines: list[tuple[tuple[float, float], tuple[float, float]]],
) -> tuple[float, float] | None:
    """
    Find the least-squares closest point to multiple 2D lines.

    Each line is (p, d), where d is a unit direction vector. The normal
    equations use A = sum(I - d d^T), b = sum((I - d d^T) p).
    """

    if len(lines) < 2:
        return None
    a00 = a01 = a11 = 0.0
    b0 = b1 = 0.0
    for point, direction in lines:
        point = _clean_point(point)
        direction = normalize_vector(direction)
        if direction == (0.0, 0.0):
            return None
        dx, dy = direction
        m00 = 1.0 - dx * dx
        m01 = -dx * dy
        m11 = 1.0 - dy * dy
        a00 += m00
        a01 += m01
        a11 += m11
        b0 += m00 * point[0] + m01 * point[1]
        b1 += m01 * point[0] + m11 * point[1]

    determinant = a00 * a11 - a01 * a01
    if abs(determinant) < 1e-12:
        return None
    x = (b0 * a11 - b1 * a01) / determinant
    y = (a00 * b1 - a01 * b0) / determinant
    return _clean_point((x, y))


def estimate_soft_head_point(
    upper_points: list[tuple[float, float]],
    center_points: list[tuple[float, float]],
    lower_points: list[tuple[float, float]],
    head_count: int = 3,
    max_distance_factor: float = 4.0,
) -> tuple[tuple[float, float], str]:
    """Estimate a soft head point from upper/center/lower head tangents."""

    if max_distance_factor <= 0.0:
        raise ValueError("max_distance_factor must be positive")
    upper0, upper_dir = estimate_head_tangent(upper_points, head_count=head_count)
    center0, center_dir = estimate_head_tangent(center_points, head_count=head_count)
    lower0, lower_dir = estimate_head_tangent(lower_points, head_count=head_count)
    base_width = max(_distance(upper0, lower0), 1e-9)
    point = closest_point_to_lines_least_squares(
        [
            (upper0, upper_dir),
            (center0, center_dir),
            (lower0, lower_dir),
        ]
    )
    if point is not None and _distance(point, center0) <= base_width * max_distance_factor:
        return point, "least_squares_three_tangent"
    fallback = (
        center0[0] + center_dir[0] * base_width,
        center0[1] + center_dir[1] * base_width,
    )
    return _clean_point(fallback), "center_tangent_fallback"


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


def build_soft_head_cap(
    upper0: tuple[float, float],
    upper1: tuple[float, float],
    center0: tuple[float, float],
    soft_head: tuple[float, float],
    lower0: tuple[float, float],
    lower1: tuple[float, float],
    samples: int = 64,
    tangent_scale: float = 0.35,
) -> list[tuple[float, float]]:
    """Build a tangent-aware cap from upper0 to lower0 guided by soft_head."""

    if samples <= 0:
        raise ValueError("samples must be positive")
    if tangent_scale <= 0.0:
        raise ValueError("tangent_scale must be positive")
    upper0 = _clean_point(upper0)
    upper1 = _clean_point(upper1)
    center0 = _clean_point(center0)
    soft_head = _clean_point(soft_head)
    lower0 = _clean_point(lower0)
    lower1 = _clean_point(lower1)
    base_width = max(_distance(upper0, lower0), 1e-9)
    upper_head_dir = normalize_vector((upper0[0] - upper1[0], upper0[1] - upper1[1]))
    lower_head_dir = normalize_vector((lower0[0] - lower1[0], lower0[1] - lower1[1]))
    center_pull = normalize_vector((center0[0] - soft_head[0], center0[1] - soft_head[1]))
    if upper_head_dir == (0.0, 0.0):
        upper_head_dir = normalize_vector((soft_head[0] - upper0[0], soft_head[1] - upper0[1]))
    if lower_head_dir == (0.0, 0.0):
        lower_head_dir = normalize_vector((soft_head[0] - lower0[0], soft_head[1] - lower0[1]))
    if center_pull == (0.0, 0.0):
        center_pull = normalize_vector((center0[0] - upper0[0], center0[1] - upper0[1]))

    control_distance = base_width * tangent_scale
    soft_control_distance = control_distance * 0.5
    first_count = max(1, samples // 2)
    second_count = max(1, samples - first_count)
    curve1 = cubic_bezier(
        upper0,
        (
            upper0[0] + upper_head_dir[0] * control_distance,
            upper0[1] + upper_head_dir[1] * control_distance,
        ),
        (
            soft_head[0] + center_pull[0] * soft_control_distance,
            soft_head[1] + center_pull[1] * soft_control_distance,
        ),
        soft_head,
        samples=first_count,
    )
    curve2 = cubic_bezier(
        soft_head,
        (
            soft_head[0] + center_pull[0] * soft_control_distance,
            soft_head[1] + center_pull[1] * soft_control_distance,
        ),
        (
            lower0[0] + lower_head_dir[0] * control_distance,
            lower0[1] + lower_head_dir[1] * control_distance,
        ),
        lower0,
        samples=second_count,
    )
    return curve1 + curve2[1:]


def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _clean_point(point: tuple[float, float]) -> tuple[float, float]:
    lon, lat = point
    if not math.isfinite(lon) or not math.isfinite(lat):
        raise ValueError("point coordinates must be finite")
    return lon, max(-90.0, min(90.0, lat))
