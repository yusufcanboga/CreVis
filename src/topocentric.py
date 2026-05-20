"""Topocentric altitude/azimuth helpers."""

from __future__ import annotations

from datetime import datetime
import math

from .astro_adapter import (
    cos_deg,
    datetime_to_julian_day,
    ensure_utc,
    normalize_deg,
    normalize_signed_deg,
    sin_deg,
    sun_moon_state,
)


def greenwich_sidereal_time_deg(dt_utc: datetime) -> float:
    jd = datetime_to_julian_day(ensure_utc(dt_utc))
    t = (jd - 2451545.0) / 36525.0
    gst = (
        280.46061837
        + 360.98564736629 * (jd - 2451545.0)
        + 0.000387933 * t * t
        - (t * t * t) / 38710000.0
    )
    return normalize_deg(gst)


def alt_az(
    ra_deg: float,
    dec_deg: float,
    lat_deg: float,
    lon_deg: float,
    dt_utc: datetime,
) -> dict[str, float]:
    """Compute geocentric altitude and azimuth for east-positive longitude."""

    lst = normalize_deg(greenwich_sidereal_time_deg(dt_utc) + lon_deg)
    hour_angle = normalize_signed_deg(lst - ra_deg)

    sin_alt = (
        sin_deg(dec_deg) * sin_deg(lat_deg)
        + cos_deg(dec_deg) * cos_deg(lat_deg) * cos_deg(hour_angle)
    )
    altitude = math.degrees(math.asin(max(-1.0, min(1.0, sin_alt))))

    az_y = -sin_deg(hour_angle)
    az_x = math.tan(math.radians(dec_deg)) * cos_deg(lat_deg) - sin_deg(lat_deg) * cos_deg(hour_angle)
    azimuth = normalize_deg(math.degrees(math.atan2(az_y, az_x)))

    return {"altitude_deg": altitude, "azimuth_deg": azimuth}


def apply_moon_parallax(geocentric_altitude_deg: float, horizontal_parallax_deg: float) -> float:
    """Approximate topocentric lunar altitude from geocentric altitude."""

    return geocentric_altitude_deg - horizontal_parallax_deg * cos_deg(geocentric_altitude_deg)


def sun_moon_altaz(dt_utc: datetime, lat_deg: float, lon_deg: float) -> dict[str, float]:
    state = sun_moon_state(dt_utc)
    sun = alt_az(state["sun_ra_deg"], state["sun_dec_deg"], lat_deg, lon_deg, dt_utc)
    moon_geo = alt_az(state["moon_ra_deg"], state["moon_dec_deg"], lat_deg, lon_deg, dt_utc)
    moon_altitude = apply_moon_parallax(
        moon_geo["altitude_deg"], state["moon_horizontal_parallax_deg"]
    )

    return {
        "sun_altitude_deg": sun["altitude_deg"],
        "sun_azimuth_deg": sun["azimuth_deg"],
        "moon_altitude_deg": moon_altitude,
        "moon_azimuth_deg": moon_geo["azimuth_deg"],
        "crescent_width_arcmin": state["crescent_width_arcmin"],
        "elongation_deg": state["elongation_deg"],
    }
