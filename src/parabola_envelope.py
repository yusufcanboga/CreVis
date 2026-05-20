"""Experimental envelope extraction from parabola-sampled section families."""

from __future__ import annotations

import math

from .geojson_exporter import LEGACY_AS_EAST
from .parabola_boundary import build_parabola_sample_grid


def collect_parabola_sample_points(
    section_sample_grid: list[dict[str, object]],
) -> list[dict[str, object]]:
    """Flatten parabola sample-grid rows into point records."""

    points: list[dict[str, object]] = []
    for row in section_sample_grid:
        section_index = int(row["section_index"])
        for sample_index, sample in enumerate(row["samples"]):
            lon, lat = _clean_point(sample)
            points.append(
                {
                    "section_index": section_index,
                    "sample_index": sample_index,
                    "lon": lon,
                    "lat": lat,
                    "role": "sample",
                }
            )
    return points


def build_longitude_binned_envelope(
    section_sample_grid: list[dict[str, object]],
    lon_bin_degrees: float = 2.0,
) -> dict[str, list[tuple[float, float]]]:
    """
    Build a simple max/min-latitude envelope from parabola sample points.

    This v1 experimental envelope groups all sample points by longitude bin and
    keeps the highest and lowest latitude point in each bin.
    """

    if lon_bin_degrees <= 0.0:
        raise ValueError("lon_bin_degrees must be positive")

    bins: dict[int, dict[str, tuple[float, float]]] = {}
    for point in collect_parabola_sample_points(section_sample_grid):
        lon = float(point["lon"])
        lat = float(point["lat"])
        _clean_point((lon, lat))
        bin_index = math.floor(lon / lon_bin_degrees)
        slot = bins.setdefault(bin_index, {})
        if "upper" not in slot or lat > slot["upper"][1]:
            slot["upper"] = (lon, lat)
        if "lower" not in slot or lat < slot["lower"][1]:
            slot["lower"] = (lon, lat)

    upper: list[tuple[float, float]] = []
    lower: list[tuple[float, float]] = []
    for _bin_index, slot in sorted(bins.items()):
        if "upper" in slot and "lower" in slot:
            upper.append(_clean_point(slot["upper"]))
            lower.append(_clean_point(slot["lower"]))
    return {"upper": upper, "lower": lower}


def build_parabola_envelope_boundary(
    sections: list[dict[str, object]],
    samples_per_section: int = 21,
    lon_bin_degrees: float = 2.0,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, list[tuple[float, float]]]:
    """Build upper/lower longitude-binned envelope candidates."""

    sample_grid = build_parabola_sample_grid(
        sections,
        samples_per_section=samples_per_section,
        longitude_convention=longitude_convention,
    )
    return build_longitude_binned_envelope(
        sample_grid,
        lon_bin_degrees=lon_bin_degrees,
    )


def _clean_point(point: tuple[float, float]) -> tuple[float, float]:
    lon, lat = point
    if not math.isfinite(lon) or not math.isfinite(lat):
        raise ValueError("point coordinates must be finite")
    return lon, max(-90.0, min(90.0, lat))
