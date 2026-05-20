"""Rounded first-visibility head cap helpers."""

from __future__ import annotations

import math


def cubic_bezier(
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    p3: tuple[float, float],
    samples: int = 48,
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
        lon = (
            omt * omt * omt * p0[0]
            + 3.0 * omt * omt * t * p1[0]
            + 3.0 * omt * t * t * p2[0]
            + t * t * t * p3[0]
        )
        lat = (
            omt * omt * omt * p0[1]
            + 3.0 * omt * omt * t * p1[1]
            + 3.0 * omt * t * t * p2[1]
            + t * t * t * p3[1]
        )
        points.append(_clean_point((lon, lat)))
    points[0] = p0
    points[-1] = p3
    return points


def build_rounded_head_cap(
    upper0: tuple[float, float],
    center0: tuple[float, float],
    lower0: tuple[float, float],
    samples: int = 48,
) -> list[tuple[float, float]]:
    """
    Build a rounded cap from section0 upper to section0 lower.

    The two cubic controls are midpoints between upper/center and lower/center,
    avoiding a sharp single apex while keeping the section0 center as the local
    head reference.
    """

    upper0 = _clean_point(upper0)
    center0 = _clean_point(center0)
    lower0 = _clean_point(lower0)
    control1 = _midpoint(upper0, center0)
    control2 = _midpoint(lower0, center0)
    return cubic_bezier(upper0, control1, control2, lower0, samples=samples)


def _midpoint(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float]:
    return _clean_point(((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0))


def _clean_point(point: tuple[float, float]) -> tuple[float, float]:
    lon, lat = point
    if not math.isfinite(lon) or not math.isfinite(lat):
        raise ValueError("point coordinates must be finite")
    return lon, max(-90.0, min(90.0, lat))
