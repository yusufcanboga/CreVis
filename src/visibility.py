"""Central point visibility function."""

from __future__ import annotations

from datetime import datetime

from .astro_adapter import normalize_signed_deg
from .ozlem_criterion import is_visible, visibility_value
from .topocentric import sun_moon_altaz


def normalized_angle_difference(a_deg: float, b_deg: float) -> float:
    return normalize_signed_deg(a_deg - b_deg)


def visibility_at(dt_utc: datetime, lat_deg: float, lon_deg: float) -> dict[str, float | bool]:
    data = sun_moon_altaz(dt_utc, lat_deg, lon_deg)
    v = visibility_value(
        moon_altitude_deg=data["moon_altitude_deg"],
        sun_altitude_deg=data["sun_altitude_deg"],
        crescent_width_arcmin=data["crescent_width_arcmin"],
    )
    return {
        "V": v,
        "visible": is_visible(v),
        "moon_altitude_deg": data["moon_altitude_deg"],
        "sun_altitude_deg": data["sun_altitude_deg"],
        "moon_azimuth_deg": data["moon_azimuth_deg"],
        "sun_azimuth_deg": data["sun_azimuth_deg"],
        "daz_deg": normalized_angle_difference(
            data["moon_azimuth_deg"], data["sun_azimuth_deg"]
        ),
        "crescent_width_arcmin": data["crescent_width_arcmin"],
    }
