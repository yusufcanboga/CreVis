"""Tangent head closure computed in a local unwrapped longitude frame."""

from __future__ import annotations

from .geojson_exporter import LEGACY_AS_EAST
from .local_longitude_frame import (
    max_adjacent_lon_jump,
    unwrap_sections_for_local_head,
)
from .tangent_head_closure import build_tangent_head_closure


def build_tangent_head_closure_local_frame(
    sections: list[dict[str, object]],
    samples: int = 64,
    tangent_scale: float = 0.42,
    nose_forward_scale: float = 0.35,
    center_pull: float = 0.15,
    max_radius_factor: float = 1.8,
    local_frame_reference: str = "center0",
    longitude_convention: str = LEGACY_AS_EAST,
) -> dict[str, object]:
    """
    Build tangent-head closure after moving points to a local longitude frame.

    Returned boundary points are in continuous east-positive longitude space and
    should be passed to the dateline-safe exporter.
    """

    if len(sections) < 3:
        raise ValueError("at least three sections are required")

    rows = unwrap_sections_for_local_head(
        sections,
        reference=local_frame_reference,
        count=len(sections),
        longitude_convention=longitude_convention,
    )
    upper_points = [row["upper"] for row in rows]
    center_points = [row["center"] for row in rows]
    lower_points = [row["lower"] for row in rows]

    cap = build_tangent_head_closure(
        upper_points[0],
        upper_points[1],
        upper_points[2],
        center_points[0],
        lower_points[0],
        lower_points[1],
        lower_points[2],
        samples=samples,
        tangent_scale=tangent_scale,
        nose_forward_scale=nose_forward_scale,
        center_pull=center_pull,
        max_radius_factor=max_radius_factor,
    )
    boundary_points = _dedupe_adjacent_points(
        list(reversed(upper_points))[:-1] + cap + lower_points[1:]
    )
    diagnostic_rows = rows[: min(4, len(rows))]
    return {
        "points": boundary_points,
        "reference_lon": rows[0]["reference_lon"],
        "raw_max_adjacent_lon_jump": _branch_jumps(diagnostic_rows, "raw"),
        "local_max_adjacent_lon_jump": _branch_jumps(diagnostic_rows, "local"),
    }


def _branch_jumps(rows: list[dict[str, object]], frame: str) -> dict[str, float]:
    keys = {
        "upper_lat2": "raw_upper" if frame == "raw" else "upper",
        "center_lat0": "raw_center" if frame == "raw" else "center",
        "lower_lat1": "raw_lower" if frame == "raw" else "lower",
    }
    return {
        branch: max_adjacent_lon_jump([row[key] for row in rows])
        for branch, key in keys.items()
    }


def _dedupe_adjacent_points(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    deduped: list[tuple[float, float]] = []
    for point in points:
        if not deduped or point != deduped[-1]:
            deduped.append(point)
    return deduped
