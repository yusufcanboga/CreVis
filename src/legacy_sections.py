"""Build AY_ALGORITMA-style first visibility and 6-hour section tables."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone

from .astro_adapter import ensure_utc
from .legacy_coordinates import (
    compute_legacy_coordinates_from_state,
    state_with_legacy_meridians,
)
from .reference_first_visibility import find_first_visibility_by_elongation_threshold


def build_legacy_sections(conjunction_dt_utc: datetime, count: int = 6) -> list[dict[str, object]]:
    """Return first visibility plus subsequent 6-hour clock-boundary sections."""

    if count <= 0:
        return []

    first = find_first_visibility_by_elongation_threshold(conjunction_dt_utc)
    if first is None:
        raise RuntimeError("First visibility not found")

    first_time = ensure_utc(first["time_utc"])
    section_times = [first_time]
    if count > 1:
        boundary = next_six_hour_boundary(first_time)
        section_times.append(boundary)
        while len(section_times) < count:
            section_times.append(section_times[-1] + timedelta(hours=6))

    sections = []
    for index, time_utc in enumerate(section_times):
        state = state_with_legacy_meridians(time_utc)
        coordinates = compute_legacy_coordinates_from_state(state)
        sections.append(
            {
                "index": index,
                "label": "first_visibility" if index == 0 else f"section_{index}",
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


def next_six_hour_boundary(dt_utc: datetime) -> datetime:
    dt = ensure_utc(dt_utc)
    current_boundary_hour = (dt.hour // 6) * 6
    boundary = dt.replace(hour=current_boundary_hour, minute=0, second=0, microsecond=0)
    if boundary <= dt:
        boundary += timedelta(hours=6)
    return boundary


def parse_utc_datetime(value: str) -> datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build legacy 6-hour crescent coordinate sections.")
    parser.add_argument("--conjunction", required=True)
    parser.add_argument("--count", type=int, default=6)
    args = parser.parse_args()

    sections = build_legacy_sections(parse_utc_datetime(args.conjunction), args.count)
    print(
        "idx  time UTC              distant  moon_alt    lat2     lat0     lat1     lon2     lon0     lon1"
    )
    for row in sections:
        print(
            f"{row['index']:>3}  "
            f"{row['time_utc']:%Y-%m-%d %H:%M:%S}  "
            f"{row['distant_deg']:>8.5f}  "
            f"{row['moon_altitude_deg']:>8.5f}  "
            f"{row['lat2_deg']:>7.3f}  "
            f"{row['lat0_deg']:>7.3f}  "
            f"{row['lat1_deg']:>7.3f}  "
            f"{row['lon2_deg_360']:>7.3f}  "
            f"{row['lon0_deg_360']:>7.3f}  "
            f"{row['lon1_deg_360']:>7.3f}"
        )


if __name__ == "__main__":
    main()
