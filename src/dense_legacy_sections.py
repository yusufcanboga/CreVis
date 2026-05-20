"""Dense legacy coordinate samples for map boundary construction."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .astro_adapter import ensure_utc
from .legacy_coordinates import (
    compute_legacy_coordinates_from_state,
    state_with_legacy_meridians,
)
from .reference_first_visibility import find_first_visibility_by_elongation_threshold


def build_dense_legacy_sections(
    conjunction_dt_utc: datetime,
    interval_minutes: int = 60,
    duration_hours: int = 30,
) -> list[dict[str, object]]:
    """Build dense AY_ALGORITMA-style coordinate samples for map boundaries."""

    if interval_minutes <= 0:
        raise ValueError("interval_minutes must be positive")
    if duration_hours < 0:
        raise ValueError("duration_hours must be non-negative")

    first = find_first_visibility_by_elongation_threshold(conjunction_dt_utc)
    if first is None:
        raise RuntimeError("First visibility not found")

    first_time = ensure_utc(first["time_utc"])
    end_time = first_time + timedelta(hours=duration_hours)
    step = timedelta(minutes=interval_minutes)

    times = []
    t = first_time
    while t <= end_time:
        times.append(t)
        t += step
    if times[-1] < end_time:
        times.append(end_time)

    sections = []
    for index, time_utc in enumerate(times):
        state = state_with_legacy_meridians(time_utc)
        coordinates = compute_legacy_coordinates_from_state(state)
        sections.append(
            {
                "index": index,
                "label": "first_visibility" if index == 0 else f"dense_{index}",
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
        )
    return sections


def parse_utc_datetime(value: str) -> datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)
