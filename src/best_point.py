"""Best visibility point search following the Ozlem parabola workflow."""

from __future__ import annotations

from datetime import datetime
import math

from .astro_adapter import cos_deg, normalize_deg, normalize_signed_deg, sin_deg, sun_moon_state
from .topocentric import greenwich_sidereal_time_deg
from .visibility import visibility_at

TARGET_MOON_ALTITUDE_DEG = 2.5


def _candidate_longitudes_for_moon_altitude(
    dt_utc: datetime, lat_deg: float, target_altitude_deg: float
) -> list[float]:
    state = sun_moon_state(dt_utc)
    dec = state["moon_dec_deg"]
    geocentric_target_altitude = target_altitude_deg + state["moon_horizontal_parallax_deg"] * cos_deg(target_altitude_deg)
    denom = cos_deg(lat_deg) * cos_deg(dec)
    if abs(denom) < 1e-12:
        return []
    cos_h = (sin_deg(geocentric_target_altitude) - sin_deg(lat_deg) * sin_deg(dec)) / denom
    if cos_h < -1.0 or cos_h > 1.0:
        return []

    h = math.degrees(math.acos(max(-1.0, min(1.0, cos_h))))
    gst = greenwich_sidereal_time_deg(dt_utc)
    longitudes = []
    for hour_angle in (-h, h):
        lon = normalize_signed_deg(state["moon_ra_deg"] + hour_angle - gst)
        longitudes.append(lon)
    return longitudes


def _score(point: dict[str, float | bool]) -> float:
    return abs(float(point["daz_deg"])) + abs(float(point["moon_altitude_deg"]) - TARGET_MOON_ALTITUDE_DEG) * 0.25 - float(point["V"]) * 0.05


def find_best_point(dt_utc: datetime) -> dict[str, float | bool]:
    """Find the best visibility point near DAZ=0 and Moon altitude=2.5 deg."""

    best: dict[str, float | bool] | None = None
    best_score = float("inf")

    # Initial latitude scan: not a full visibility map, only the Ozlem best-point locus.
    lat = -80.0
    while lat <= 80.0001:
        for lon in _candidate_longitudes_for_moon_altitude(dt_utc, lat, TARGET_MOON_ALTITUDE_DEG):
            point = visibility_at(dt_utc, lat, lon)
            score = _score(point)
            if score < best_score:
                best_score = score
                best = {"lat_deg": lat, "lon_deg": lon, **point}
        lat += 1.0

    if best is None:
        raise RuntimeError("No best-point candidate found")

    # Local refinement around the best latitude/longitude.
    center_lat = float(best["lat_deg"])
    center_lon = float(best["lon_deg"])
    for step in (0.25, 0.1):
        for i in range(-4, 5):
            trial_lat = max(-89.0, min(89.0, center_lat + i * step))
            for lon in _candidate_longitudes_for_moon_altitude(
                dt_utc, trial_lat, TARGET_MOON_ALTITUDE_DEG
            ):
                # Prefer the branch close to the current longitude.
                if abs(normalize_signed_deg(lon - center_lon)) > 20:
                    continue
                point = visibility_at(dt_utc, trial_lat, lon)
                score = _score(point)
                if score < best_score:
                    best_score = score
                    best = {"lat_deg": trial_lat, "lon_deg": lon, **point}
                    center_lat = trial_lat
                    center_lon = lon

    assert best is not None
    best["lon_deg"] = normalize_signed_deg(float(best["lon_deg"]))
    return best
