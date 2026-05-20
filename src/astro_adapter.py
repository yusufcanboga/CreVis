"""Astronomical adapter for Sun/Moon state used by the Ozlem engine.

This module deliberately exposes one small state dictionary to the rest of the
project.  The first implementation uses compact Meeus/Schlyter-style formulae
for geocentric apparent coordinates; the public shape is ready to be replaced
by a fuller port of ``AY_ALGORITMA.txt`` without touching the visibility code.
"""

from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
import math

J2000 = 2451545.0
MOON_RADIUS_KM = 1737.4
EARTH_RADIUS_KM = 6378.14

_SKYFIELD = None
_TIMESCALE = None


def normalize_deg(angle: float) -> float:
    return angle % 360.0


def normalize_signed_deg(angle: float) -> float:
    return ((angle + 180.0) % 360.0) - 180.0


def sin_deg(angle: float) -> float:
    return math.sin(math.radians(angle))


def cos_deg(angle: float) -> float:
    return math.cos(math.radians(angle))


def atan2_deg(y: float, x: float) -> float:
    return math.degrees(math.atan2(y, x))


def asin_deg(x: float) -> float:
    return math.degrees(math.asin(max(-1.0, min(1.0, x))))


def datetime_to_julian_day(dt_utc: datetime) -> float:
    """Convert a UTC datetime to Julian Day."""

    dt = ensure_utc(dt_utc)
    year = dt.year
    month = dt.month
    day = dt.day + (
        dt.hour + (dt.minute + (dt.second + dt.microsecond / 1_000_000) / 60) / 60
    ) / 24

    if month <= 2:
        year -= 1
        month += 12

    a = year // 100
    b = 2 - a + a // 4
    return (
        math.floor(365.25 * (year + 4716))
        + math.floor(30.6001 * (month + 1))
        + day
        + b
        - 1524.5
    )


def ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def ecliptic_to_equatorial(lon_deg: float, lat_deg: float, obliquity_deg: float):
    lon = math.radians(lon_deg)
    lat = math.radians(lat_deg)
    eps = math.radians(obliquity_deg)

    x = math.cos(lon) * math.cos(lat)
    y = math.sin(lon) * math.cos(lat)
    z = math.sin(lat)

    xeq = x
    yeq = y * math.cos(eps) - z * math.sin(eps)
    zeq = y * math.sin(eps) + z * math.cos(eps)

    ra = normalize_deg(math.degrees(math.atan2(yeq, xeq)))
    dec = math.degrees(math.atan2(zeq, math.hypot(xeq, yeq)))
    return ra, dec


def _sun_ecliptic(jd: float) -> dict[str, float]:
    n = jd - J2000
    mean_long = normalize_deg(280.460 + 0.9856474 * n)
    anomaly = normalize_deg(357.528 + 0.9856003 * n)
    true_long = normalize_deg(
        mean_long + 1.915 * sin_deg(anomaly) + 0.020 * sin_deg(2 * anomaly)
    )
    radius_au = 1.00014 - 0.01671 * cos_deg(anomaly) - 0.00014 * cos_deg(2 * anomaly)
    return {"lon_deg": true_long, "lat_deg": 0.0, "radius_au": radius_au}


def _moon_ecliptic(jd: float) -> dict[str, float]:
    """Low-precision Moon ecliptic longitude, latitude, and distance."""

    d = jd - J2000
    n = normalize_deg(125.1228 - 0.0529538083 * d)
    inc = 5.1454
    arg_perigee = normalize_deg(318.0634 + 0.1643573223 * d)
    semi_major = 60.2666
    eccentricity = 0.054900
    mean_anomaly = normalize_deg(115.3654 + 13.0649929509 * d)

    eccentric_anomaly = mean_anomaly + math.degrees(
        eccentricity * math.sin(math.radians(mean_anomaly)) * (1 + eccentricity * cos_deg(mean_anomaly))
    )
    xv = semi_major * (cos_deg(eccentric_anomaly) - eccentricity)
    yv = semi_major * math.sqrt(1 - eccentricity * eccentricity) * sin_deg(eccentric_anomaly)
    true_anomaly = atan2_deg(yv, xv)
    distance_earth_radii = math.hypot(xv, yv)

    xh = distance_earth_radii * (
        cos_deg(n) * cos_deg(true_anomaly + arg_perigee)
        - sin_deg(n) * sin_deg(true_anomaly + arg_perigee) * cos_deg(inc)
    )
    yh = distance_earth_radii * (
        sin_deg(n) * cos_deg(true_anomaly + arg_perigee)
        + cos_deg(n) * sin_deg(true_anomaly + arg_perigee) * cos_deg(inc)
    )
    zh = distance_earth_radii * sin_deg(true_anomaly + arg_perigee) * sin_deg(inc)

    lon = normalize_deg(atan2_deg(yh, xh))
    lat = atan2_deg(zh, math.hypot(xh, yh))

    # Main evection/variation corrections from Schlyter, enough for this draft adapter.
    sun = _sun_ecliptic(jd)
    sun_mean_anomaly = normalize_deg(357.529 + 0.98560028 * d)
    moon_mean_long = normalize_deg(n + arg_perigee + mean_anomaly)
    sun_mean_long = normalize_deg(280.459 + 0.98564736 * d)
    elong = normalize_deg(moon_mean_long - sun_mean_long)
    lon = normalize_deg(
        lon
        - 1.274 * sin_deg(mean_anomaly - 2 * elong)
        + 0.658 * sin_deg(2 * elong)
        - 0.186 * sin_deg(sun_mean_anomaly)
        - 0.059 * sin_deg(2 * mean_anomaly - 2 * elong)
        - 0.057 * sin_deg(mean_anomaly - 2 * elong + sun_mean_anomaly)
        + 0.053 * sin_deg(mean_anomaly + 2 * elong)
        + 0.046 * sin_deg(2 * elong - sun_mean_anomaly)
        + 0.041 * sin_deg(mean_anomaly - sun_mean_anomaly)
    )
    lat = lat - 0.173 * sin_deg(lat - 2 * elong)

    return {
        "lon_deg": lon,
        "lat_deg": lat,
        "distance_km": distance_earth_radii * 6378.14,
        "sun_lon_deg": sun["lon_deg"],
    }


def angular_separation_deg(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    c = sin_deg(dec1) * sin_deg(dec2) + cos_deg(dec1) * cos_deg(dec2) * cos_deg(ra1 - ra2)
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def crescent_width_arcmin(elongation_deg: float, moon_distance_km: float) -> float:
    """Return crescent width in arc-minutes.

    The width is the apparent lunar semidiameter times ``1 - cos(elongation)``.
    This follows the common geometric crescent-width definition and is kept as
    its own function so it can be swapped for a PDF-specific refinement.
    """

    semidiameter_arcmin = math.degrees(math.asin(MOON_RADIUS_KM / moon_distance_km)) * 60.0
    return semidiameter_arcmin * (1.0 - cos_deg(elongation_deg))


@lru_cache(maxsize=4096)
def sun_moon_state(dt_utc: datetime) -> dict[str, float]:
    """Return geocentric Sun/Moon state in the standard engine format."""

    skyfield_state = _sun_moon_state_skyfield(dt_utc)
    if skyfield_state is not None:
        return skyfield_state

    jd = datetime_to_julian_day(dt_utc)
    t = (jd - J2000) / 36525.0
    obliquity = 23.439291 - 0.0130042 * t

    sun_ecl = _sun_ecliptic(jd)
    moon_ecl = _moon_ecliptic(jd)
    sun_ra, sun_dec = ecliptic_to_equatorial(sun_ecl["lon_deg"], 0.0, obliquity)
    moon_ra, moon_dec = ecliptic_to_equatorial(
        moon_ecl["lon_deg"], moon_ecl["lat_deg"], obliquity
    )
    elongation = angular_separation_deg(sun_ra, sun_dec, moon_ra, moon_dec)
    hp = math.degrees(math.asin(EARTH_RADIUS_KM / moon_ecl["distance_km"]))
    width = crescent_width_arcmin(elongation, moon_ecl["distance_km"])

    return {
        "sun_ra_deg": sun_ra,
        "sun_dec_deg": sun_dec,
        "moon_ra_deg": moon_ra,
        "moon_dec_deg": moon_dec,
        "moon_horizontal_parallax_deg": hp,
        "crescent_width_arcmin": width,
        "elongation_deg": elongation,
        "julian_day": jd,
    }


def _load_skyfield():
    global _SKYFIELD, _TIMESCALE
    if _SKYFIELD is not None and _TIMESCALE is not None:
        return _SKYFIELD, _TIMESCALE
    try:
        from skyfield.api import load

        _SKYFIELD = load("de421.bsp")
        _TIMESCALE = load.timescale()
        return _SKYFIELD, _TIMESCALE
    except Exception:
        return None, None


def _sun_moon_state_skyfield(dt_utc: datetime) -> dict[str, float] | None:
    """High-quality adapter path using JPL DE421 when Skyfield is installed."""

    eph, ts = _load_skyfield()
    if eph is None or ts is None:
        return None

    dt = ensure_utc(dt_utc)
    t = ts.utc(dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second + dt.microsecond / 1_000_000)
    earth = eph["earth"]
    sun = eph["sun"]
    moon = eph["moon"]

    sun_app = earth.at(t).observe(sun).apparent()
    moon_app = earth.at(t).observe(moon).apparent()
    sun_ra, sun_dec, _ = sun_app.radec()
    moon_ra, moon_dec, moon_distance = moon_app.radec()

    sun_ra_deg = sun_ra.hours * 15.0
    moon_ra_deg = moon_ra.hours * 15.0
    sun_dec_deg = sun_dec.degrees
    moon_dec_deg = moon_dec.degrees
    moon_distance_km = moon_distance.km
    elongation = angular_separation_deg(sun_ra_deg, sun_dec_deg, moon_ra_deg, moon_dec_deg)
    hp = math.degrees(math.asin(EARTH_RADIUS_KM / moon_distance_km))
    width = crescent_width_arcmin(elongation, moon_distance_km)

    return {
        "sun_ra_deg": normalize_deg(sun_ra_deg),
        "sun_dec_deg": sun_dec_deg,
        "moon_ra_deg": normalize_deg(moon_ra_deg),
        "moon_dec_deg": moon_dec_deg,
        "moon_horizontal_parallax_deg": hp,
        "crescent_width_arcmin": width,
        "elongation_deg": elongation,
        "julian_day": datetime_to_julian_day(dt),
    }
