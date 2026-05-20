"""Port of AY_ALGORITMA GOSUB 3500 coordinate generation."""

from __future__ import annotations

from datetime import datetime
import math

from .astro_adapter import (
    cos_deg,
    ensure_utc,
    normalize_deg,
    sin_deg,
    sun_moon_state,
)
from .topocentric import greenwich_sidereal_time_deg


def state_with_legacy_meridians(dt_utc: datetime) -> dict[str, float]:
    """Return `sun_moon_state()` enriched with AY_ALGORITMA meridian fields."""

    dt = ensure_utc(dt_utc)
    state = dict(sun_moon_state(dt))
    gst = greenwich_sidereal_time_deg(dt)
    state["sun_meridian_deg"] = normalize_deg(state["sun_ra_deg"] - gst)
    state["moon_meridian_deg"] = normalize_deg(state["moon_ra_deg"] - gst)
    state["greenwich_sidereal_time_deg"] = gst
    return state


def compute_legacy_coordinates_for_time(dt_utc: datetime) -> dict[str, float]:
    return compute_legacy_coordinates_from_state(state_with_legacy_meridians(dt_utc))


def compute_legacy_coordinates_from_state(state: dict[str, float]) -> dict[str, float]:
    """AY_ALGORITMA GOSUB 3500 Python port.

    Required input fields:
    - `sun_ra_deg`        -> A8
    - `sun_dec_deg`       -> D8
    - `moon_ra_deg`       -> A0
    - `moon_dec_deg`      -> D0
    - `moon_horizontal_parallax_deg` -> P2
    - `moon_meridian_deg` -> B5, retained for state compatibility
    - `sun_meridian_deg`  -> B4
    - `elongation_deg`    -> D11
    """

    sun_ra = float(state["sun_ra_deg"])
    sun_dec = float(state["sun_dec_deg"])
    moon_ra = float(state["moon_ra_deg"])
    moon_dec = float(state["moon_dec_deg"])
    horizontal_parallax = float(state["moon_horizontal_parallax_deg"])
    sun_meridian = float(state["sun_meridian_deg"])
    elongation = float(state["elongation_deg"])

    ra_diff = moon_ra - sun_ra
    z0 = 91.83 - elongation
    z = (
        90.0
        - z0
        + horizontal_parallax
        - sin_deg(z0)
        + math.tan(math.radians(z0)) * 0.01678
        - 0.000019 * math.tan(math.radians(z0)) ** 3
    )

    j1 = sin_deg(5.83) / cos_deg(moon_dec)
    j2 = cos_deg(90.83) / cos_deg(sun_dec)
    j3 = (
        _tan_deg(moon_dec) ** 2
        + _tan_deg(sun_dec) ** 2
        - 2.0 * cos_deg(ra_diff) * _tan_deg(moon_dec) * _tan_deg(sun_dec)
    )
    j4 = _tan_deg(moon_dec) * (j2 * cos_deg(ra_diff) - j1)
    j4 += _tan_deg(sun_dec) * (j1 * cos_deg(ra_diff) - j2)
    j5 = j1 * j1 + j2 * j2 - 2.0 * cos_deg(ra_diff) * j1 * j2
    j6 = cos_deg(ra_diff) * cos_deg(ra_diff) - 1.0
    j7 = j6 - j3
    j8 = 2.0 * j4
    j9 = j5 + j6
    discriminant = j8 * j8 + 4.0 * j7 * j9
    if discriminant < 0 and discriminant > -1e-12:
        discriminant = 0.0
    e6 = math.sqrt(discriminant)

    e8_raw = (j8 + e6) / (2.0 * j7)
    e8 = _asin_from_tan_value(e8_raw)
    e9_raw = (j8 - e6) / (2.0 * j7)
    e9 = _asin_from_tan_value(e9_raw)
    e0 = (e8 + e9) / 2.0

    e9, b9 = _longitude_for_latitude_with_guard(e9, sun_dec, sun_meridian, 89.0 - sun_dec)
    b0 = _longitude_for_latitude(e0, sun_dec, sun_meridian)
    e8, b8 = _longitude_for_latitude_with_guard(e8, sun_dec, sun_meridian, -89.0 - sun_dec)

    return {
        "moon_altitude_deg": z,
        "lat2_deg": e9,
        "lat0_deg": e0,
        "lat1_deg": e8,
        "lon2_deg_360": b9,
        "lon0_deg_360": b0,
        "lon1_deg_360": b8,
    }


def _tan_deg(angle: float) -> float:
    return math.tan(math.radians(angle))


def _asin_from_tan_value(value: float) -> float:
    sign = 1.0 if value >= 0.0 else -1.0
    ratio = (value * value) / (1.0 - value * value)
    angle_tan = math.sqrt(ratio) * sign
    return math.degrees(math.atan(angle_tan))


def _longitude_for_latitude_with_guard(
    latitude_deg: float,
    sun_dec_deg: float,
    sun_meridian_deg: float,
    fallback_latitude_deg: float,
) -> tuple[float, float]:
    latitude = latitude_deg
    while True:
        cosine_h = _legacy_cosine_hour_angle(latitude, sun_dec_deg)
        if abs(cosine_h) <= 1.0:
            return latitude, _longitude_from_cosine(cosine_h, sun_meridian_deg)
        latitude = fallback_latitude_deg


def _longitude_for_latitude(
    latitude_deg: float,
    sun_dec_deg: float,
    sun_meridian_deg: float,
) -> float:
    cosine_h = _legacy_cosine_hour_angle(latitude_deg, sun_dec_deg)
    return _longitude_from_cosine(cosine_h, sun_meridian_deg)


def _legacy_cosine_hour_angle(latitude_deg: float, sun_dec_deg: float) -> float:
    return (
        -0.014544 - sin_deg(latitude_deg) * sin_deg(sun_dec_deg)
    ) / (cos_deg(latitude_deg) * cos_deg(sun_dec_deg))


def _longitude_from_cosine(cosine_h: float, sun_meridian_deg: float) -> float:
    sign = 1.0 if cosine_h >= 0.0 else -1.0
    # BASIC transforms cosine into an atan-based arccos branch, then folds by 180.
    folded_hour_angle = math.degrees(
        math.atan(math.sqrt((1.0 - cosine_h * cosine_h) / (cosine_h * cosine_h)) * sign)
    ) + 180.0
    folded_hour_angle = folded_hour_angle - math.trunc(folded_hour_angle / 180.0) * 180.0
    longitude = folded_hour_angle + sun_meridian_deg
    longitude = longitude - math.trunc(longitude / 360.0) * 360.0
    if longitude < 0.0:
        longitude += 360.0
    return longitude
