"""Adaptive dense sections with finer sampling near first visibility."""

from __future__ import annotations

from datetime import datetime, timedelta
import math

from .astro_adapter import ensure_utc
from .legacy_coordinates import (
    compute_legacy_coordinates_from_state,
    state_with_legacy_meridians,
)


DEFAULT_APEX_MINUTES = (0, 1, 2, 3, 5, 8, 13, 21, 30, 45, 60)


def build_adaptive_apex_offsets_minutes(
    apex_minutes: tuple[int, ...] | list[int] = DEFAULT_APEX_MINUTES,
    regular_interval_minutes: int = 60,
    duration_hours: int = 12,
) -> list[int]:
    """Build minute offsets with finer samples near first visibility."""

    if regular_interval_minutes <= 0:
        raise ValueError("regular_interval_minutes must be positive")
    if duration_hours < 0:
        raise ValueError("duration_hours must be non-negative")

    duration_minutes = int(round(duration_hours * 60))
    offsets = {
        int(offset)
        for offset in apex_minutes
        if int(offset) >= 0 and int(offset) <= duration_minutes
    }
    offsets.add(0)

    start = regular_interval_minutes
    if offsets:
        start = ((max(offsets) // regular_interval_minutes) + 1) * regular_interval_minutes
    for offset in range(start, duration_minutes + 1, regular_interval_minutes):
        offsets.add(offset)
    offsets.add(duration_minutes)
    return sorted(offsets)


def generate_adaptive_apex_sections(
    first_visibility_utc: datetime,
    duration_hours: int = 12,
    regular_interval_minutes: int = 60,
    apex_minutes: tuple[int, ...] | list[int] = DEFAULT_APEX_MINUTES,
) -> list[dict[str, object]]:
    """Generate legacy coordinate sections at adaptive apex offsets."""

    first_time = ensure_utc(first_visibility_utc)
    offsets = build_adaptive_apex_offsets_minutes(
        apex_minutes=apex_minutes,
        regular_interval_minutes=regular_interval_minutes,
        duration_hours=duration_hours,
    )
    sections = []
    for index, offset in enumerate(offsets):
        time_utc = first_time + timedelta(minutes=offset)
        state = state_with_legacy_meridians(time_utc)
        coordinates = compute_legacy_coordinates_from_state(state)
        section = {
            "index": index,
            "label": "first_visibility" if index == 0 else f"adaptive_{index}",
            "offset_minutes": offset,
            "time_utc": time_utc,
            "julian_day": state["julian_day"],
            "sun_ra_deg": state["sun_ra_deg"],
            "sun_dec_deg": state["sun_dec_deg"],
            "moon_ra_deg": state["moon_ra_deg"],
            "moon_dec_deg": state["moon_dec_deg"],
            "moon_horizontal_parallax_deg": state["moon_horizontal_parallax_deg"],
            "distant_deg": state["elongation_deg"],
            "moon_altitude_deg": coordinates["moon_altitude_deg"],
            "lat2_deg": coordinates["lat2_deg"],
            "lat0_deg": coordinates["lat0_deg"],
            "lat1_deg": coordinates["lat1_deg"],
            "lon2_deg_360": coordinates["lon2_deg_360"],
            "lon0_deg_360": coordinates["lon0_deg_360"],
            "lon1_deg_360": coordinates["lon1_deg_360"],
        }
        _validate_section(section)
        sections.append(section)
    return sections


def summarize_adaptive_offsets(offsets: list[int]) -> dict[str, object]:
    """Return a compact offset summary for CLI/debug output."""

    return {
        "count": len(offsets),
        "first": offsets[0] if offsets else None,
        "last": offsets[-1] if offsets else None,
        "offsets": list(offsets),
    }


def _validate_section(section: dict[str, object]) -> None:
    for key in (
        "lat2_deg",
        "lat0_deg",
        "lat1_deg",
        "lon2_deg_360",
        "lon0_deg_360",
        "lon1_deg_360",
        "distant_deg",
        "moon_altitude_deg",
    ):
        if not math.isfinite(float(section[key])):
            raise ValueError(f"section field must be finite: {key}")
