"""Abdurrahman Ozlem crescent visibility criterion."""

from __future__ import annotations

import math


def tan_deg(x: float) -> float:
    """Return tangent of an angle expressed in degrees."""

    return math.tan(math.radians(x))


def visibility_value(
    moon_altitude_deg: float,
    sun_altitude_deg: float,
    crescent_width_arcmin: float,
) -> float:
    """Compute the sea-level Ozlem visibility value.

    V = -0.28 / tan(M + 1.5) - S + 6 * sqrt(W) - 4.9

    M is topocentric Moon altitude in degrees, S is Sun altitude in degrees,
    and W is crescent width in arc-minutes.
    """

    if crescent_width_arcmin < 0:
        raise ValueError("crescent_width_arcmin must be non-negative")

    tangent = tan_deg(moon_altitude_deg + 1.5)
    if abs(tangent) < 1e-12:
        return math.copysign(math.inf, -0.28 / tangent)

    return (
        -0.28 / tangent
        - sun_altitude_deg
        + 6.0 * math.sqrt(crescent_width_arcmin)
        - 4.9
    )


def is_visible(v: float, threshold: float = 0.0) -> bool:
    """Return whether a visibility value reaches the selected threshold."""

    return v >= threshold
