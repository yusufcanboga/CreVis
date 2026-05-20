"""Local continuous longitude frames for head-geometry diagnostics."""

from __future__ import annotations

from statistics import mean

from .geojson_exporter import LEGACY_AS_EAST, legacy_lon_to_geojson_lon


def normalize_lon_180(lon: float) -> float:
    """Normalize east-positive longitude to [-180, 180)."""

    return ((float(lon) + 180.0) % 360.0) - 180.0


def unwrap_lon_near(lon: float, reference_lon: float) -> float:
    """Return the longitude representation closest to reference_lon."""

    unwrapped = float(lon)
    reference = float(reference_lon)
    while unwrapped - reference > 180.0:
        unwrapped -= 360.0
    while unwrapped - reference < -180.0:
        unwrapped += 360.0
    return unwrapped


def unwrap_points_near_reference(
    points: list[tuple[float, float]],
    reference_lon: float,
) -> list[tuple[float, float]]:
    """Unwrap every point longitude near a common reference longitude."""

    return [
        (unwrap_lon_near(lon, reference_lon), lat)
        for lon, lat in points
    ]


def unwrap_sections_for_local_head(
    sections: list[dict[str, object]],
    reference: str = "center0",
    count: int = 4,
    longitude_convention: str = LEGACY_AS_EAST,
) -> list[dict[str, object]]:
    """Return first head sections in a local continuous longitude frame."""

    if count < 1:
        raise ValueError("count must be at least 1")
    selected = list(sections[:count])
    if not selected:
        return []

    first = selected[0]
    raw_upper0 = _raw_point(first, "lon2_deg_360", "lat2_deg", longitude_convention)
    raw_center0 = _raw_point(first, "lon0_deg_360", "lat0_deg", longitude_convention)
    raw_lower0 = _raw_point(first, "lon1_deg_360", "lat1_deg", longitude_convention)
    reference_lon = _reference_lon(reference, raw_upper0[0], raw_center0[0], raw_lower0[0])

    rows = []
    for section in selected:
        raw = {
            "upper": _raw_point(section, "lon2_deg_360", "lat2_deg", longitude_convention),
            "center": _raw_point(section, "lon0_deg_360", "lat0_deg", longitude_convention),
            "lower": _raw_point(section, "lon1_deg_360", "lat1_deg", longitude_convention),
        }
        rows.append(
            {
                "section_index": int(section["index"]),
                "time_utc": section["time_utc"],
                "reference_lon": reference_lon,
                "upper": (unwrap_lon_near(raw["upper"][0], reference_lon), raw["upper"][1]),
                "center": (unwrap_lon_near(raw["center"][0], reference_lon), raw["center"][1]),
                "lower": (unwrap_lon_near(raw["lower"][0], reference_lon), raw["lower"][1]),
                "raw_upper": raw["upper"],
                "raw_center": raw["center"],
                "raw_lower": raw["lower"],
            }
        )
    return rows


def max_adjacent_lon_jump(points: list[tuple[float, float]]) -> float:
    """Return max adjacent longitude jump for a polyline."""

    if len(points) < 2:
        return 0.0
    return max(
        abs(float(current[0]) - float(previous[0]))
        for previous, current in zip(points, points[1:])
    )


def _raw_point(
    section: dict[str, object],
    lon_key: str,
    lat_key: str,
    longitude_convention: str,
) -> tuple[float, float]:
    return (
        legacy_lon_to_geojson_lon(float(section[lon_key]), longitude_convention),
        float(section[lat_key]),
    )


def _reference_lon(reference: str, upper0: float, center0: float, lower0: float) -> float:
    if reference == "center0":
        return center0
    if reference == "upper0":
        return upper0
    if reference == "auto":
        unwrapped = [
            upper0,
            unwrap_lon_near(center0, upper0),
            unwrap_lon_near(lower0, upper0),
        ]
        return mean(unwrapped)
    raise ValueError(f"Unknown local frame reference: {reference}")
