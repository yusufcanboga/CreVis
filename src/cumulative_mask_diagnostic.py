"""Coarse cumulative mask diagnostic from legacy separator latitude limits."""

from __future__ import annotations

import math

from .geojson_exporter import LEGACY_AS_EAST, legacy_lon_to_geojson_lon
from .local_longitude_frame import normalize_lon_180


DEFAULT_MASK_LON_STEP = 2.0
DEFAULT_MASK_LAT_STEP = 2.0
DEFAULT_MASK_MIN_LAT = -80.0
DEFAULT_MASK_MAX_LAT = 80.0
DEFAULT_PAIR_INTERPOLATION_STEPS = 8


def build_mask_grid(
    lon_step: float = DEFAULT_MASK_LON_STEP,
    lat_step: float = DEFAULT_MASK_LAT_STEP,
    min_lat: float = DEFAULT_MASK_MIN_LAT,
    max_lat: float = DEFAULT_MASK_MAX_LAT,
) -> dict[str, object]:
    """Build center coordinates for a coarse lon/lat diagnostic grid."""

    _validate_grid_args(lon_step, lat_step, min_lat, max_lat)
    lon_count = int(round(360.0 / lon_step))
    lat_count = int(math.floor((max_lat - min_lat) / lat_step))
    lon_centers = [
        -180.0 + lon_step / 2.0 + index * lon_step
        for index in range(lon_count)
    ]
    lat_centers = [
        min_lat + lat_step / 2.0 + index * lat_step
        for index in range(lat_count)
    ]
    return {
        "lon_step": lon_step,
        "lat_step": lat_step,
        "min_lat": min_lat,
        "max_lat": max_lat,
        "lon_centers": lon_centers,
        "lat_centers": lat_centers,
        "lon_count": lon_count,
        "lat_count": lat_count,
    }


def interpolate_section_pair_samples(
    sections: list[dict[str, object]],
    interpolation_steps: int = DEFAULT_PAIR_INTERPOLATION_STEPS,
    longitude_convention: str = LEGACY_AS_EAST,
) -> list[dict[str, float | int]]:
    """Interpolate center longitude and upper/lower latitude between sections."""

    if interpolation_steps < 1:
        raise ValueError("interpolation_steps must be at least 1")
    if not sections:
        return []

    center_lons = _continuous_center_lons(sections, longitude_convention)
    samples: list[dict[str, float | int]] = []
    for index in range(len(sections) - 1):
        current = sections[index]
        nxt = sections[index + 1]
        for step in range(interpolation_steps):
            t = step / interpolation_steps
            samples.append(
                {
                    "section_index": int(current["index"]),
                    "next_section_index": int(nxt["index"]),
                    "interpolation_t": t,
                    "lon_center": _lerp(center_lons[index], center_lons[index + 1], t),
                    "lat_upper": _lerp(float(current["lat2_deg"]), float(nxt["lat2_deg"]), t),
                    "lat_lower": _lerp(float(current["lat1_deg"]), float(nxt["lat1_deg"]), t),
                }
            )

    last = sections[-1]
    samples.append(
        {
            "section_index": int(last["index"]),
            "next_section_index": int(last["index"]),
            "interpolation_t": 1.0,
            "lon_center": center_lons[-1],
            "lat_upper": float(last["lat2_deg"]),
            "lat_lower": float(last["lat1_deg"]),
        }
    )
    _assert_sample_finite(samples)
    return samples


def paint_visible_cells(
    samples: list[dict[str, float | int]],
    grid: dict[str, object],
) -> set[tuple[int, int]]:
    """Paint grid cells between each sample's lower and upper latitude."""

    visible: set[tuple[int, int]] = set()
    lon_step = float(grid["lon_step"])
    lat_centers = list(grid["lat_centers"])
    lon_count = int(grid["lon_count"])
    for sample in samples:
        lon = normalize_lon_180(float(sample["lon_center"]))
        lon_index = _nearest_lon_index(lon, lon_step, lon_count)
        lower = min(float(sample["lat_lower"]), float(sample["lat_upper"]))
        upper = max(float(sample["lat_lower"]), float(sample["lat_upper"]))
        for lat_index, lat in enumerate(lat_centers):
            if lower <= lat <= upper:
                visible.add((lon_index, lat_index))
    return visible


def extract_boundary_cells(
    visible_cells: set[tuple[int, int]],
    lon_count: int,
    lat_count: int,
) -> set[tuple[int, int]]:
    """Return visible cells touching an invisible neighbor or latitude edge."""

    boundary: set[tuple[int, int]] = set()
    for lon_index, lat_index in visible_cells:
        neighbors = (
            ((lon_index - 1) % lon_count, lat_index),
            ((lon_index + 1) % lon_count, lat_index),
            (lon_index, lat_index - 1),
            (lon_index, lat_index + 1),
        )
        for neighbor_lon, neighbor_lat in neighbors:
            if neighbor_lat < 0 or neighbor_lat >= lat_count:
                boundary.add((lon_index, lat_index))
                break
            if (neighbor_lon, neighbor_lat) not in visible_cells:
                boundary.add((lon_index, lat_index))
                break
    return boundary


def build_cumulative_mask_diagnostic(
    sections: list[dict[str, object]],
    lon_step: float = DEFAULT_MASK_LON_STEP,
    lat_step: float = DEFAULT_MASK_LAT_STEP,
    min_lat: float = DEFAULT_MASK_MIN_LAT,
    max_lat: float = DEFAULT_MASK_MAX_LAT,
    interpolation_steps: int = DEFAULT_PAIR_INTERPOLATION_STEPS,
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    """Build coarse visible and boundary cell sets from separator limits."""

    grid = build_mask_grid(lon_step, lat_step, min_lat, max_lat)
    samples = interpolate_section_pair_samples(
        sections,
        interpolation_steps=interpolation_steps,
        longitude_convention=longitude_convention,
    )
    visible = paint_visible_cells(samples, grid)
    boundary = extract_boundary_cells(
        visible,
        lon_count=int(grid["lon_count"]),
        lat_count=int(grid["lat_count"]),
    )
    return {
        "grid": grid,
        "samples": samples,
        "visible_cells": visible,
        "boundary_cells": boundary,
    }


def cell_polygon_coordinates(
    cell: tuple[int, int],
    grid: dict[str, object],
) -> list[list[float]]:
    """Return one GeoJSON polygon ring for a grid cell."""

    lon_index, lat_index = cell
    lon_step = float(grid["lon_step"])
    lat_step = float(grid["lat_step"])
    lon_center = float(grid["lon_centers"][lon_index])
    lat_center = float(grid["lat_centers"][lat_index])
    west = normalize_lon_180(lon_center - lon_step / 2.0)
    east = normalize_lon_180(lon_center + lon_step / 2.0)
    south = max(-90.0, lat_center - lat_step / 2.0)
    north = min(90.0, lat_center + lat_step / 2.0)
    return [
        [west, south],
        [east, south],
        [east, north],
        [west, north],
        [west, south],
    ]


def _continuous_center_lons(
    sections: list[dict[str, object]],
    longitude_convention: str,
) -> list[float]:
    raw_lons = [
        legacy_lon_to_geojson_lon(float(section["lon0_deg_360"]), longitude_convention)
        for section in sections
    ]
    if not raw_lons:
        return []
    continuous = [raw_lons[0]]
    for lon in raw_lons[1:]:
        candidate = lon
        previous = continuous[-1]
        while candidate - previous > 180.0:
            candidate -= 360.0
        while candidate - previous < -180.0:
            candidate += 360.0
        continuous.append(candidate)
    return continuous


def _nearest_lon_index(lon: float, lon_step: float, lon_count: int) -> int:
    raw_index = int(round((lon - (-180.0 + lon_step / 2.0)) / lon_step))
    return raw_index % lon_count


def _validate_grid_args(
    lon_step: float,
    lat_step: float,
    min_lat: float,
    max_lat: float,
) -> None:
    if lon_step <= 0.0 or lat_step <= 0.0:
        raise ValueError("grid steps must be positive")
    if max_lat <= min_lat:
        raise ValueError("max_lat must be greater than min_lat")
    if min_lat < -90.0 or max_lat > 90.0:
        raise ValueError("latitude bounds must be within [-90, 90]")
    lon_count = 360.0 / lon_step
    if abs(lon_count - round(lon_count)) > 1e-9:
        raise ValueError("lon_step must divide 360 evenly")


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _assert_sample_finite(samples: list[dict[str, float | int]]) -> None:
    for sample in samples:
        for key in ("lon_center", "lat_upper", "lat_lower"):
            if not math.isfinite(float(sample[key])):
                raise ValueError("mask sample values must be finite")
