"""First crescent visibility search."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone

from .best_point import find_best_point
from .reference_first_visibility import find_first_visibility_by_elongation_threshold


def parse_utc_datetime(value: str) -> datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def find_first_visibility(
    conjunction_dt_utc: datetime,
    search_hours: int = 48,
    step_minutes: int = 1,
) -> dict[str, object] | None:
    t = conjunction_dt_utc.astimezone(timezone.utc)
    end = t + timedelta(hours=search_hours)
    step = timedelta(minutes=step_minutes)

    while t < end:
        best = find_best_point(t)
        if float(best["V"]) >= 0.0:
            return {"time_utc": t, "best_point": best}
        t += step
    return None


def find_first_visibility_ozlem_v0(
    conjunction_dt_utc: datetime,
    search_hours: int = 48,
    step_minutes: int = 1,
) -> dict[str, object] | None:
    return find_first_visibility(conjunction_dt_utc, search_hours, step_minutes)


def main() -> None:
    parser = argparse.ArgumentParser(description="Find first crescent visibility with Ozlem criterion.")
    parser.add_argument("--conjunction", required=True, help="UTC conjunction time, e.g. 2016-01-10T01:31:00Z")
    parser.add_argument(
        "--method",
        choices=("elongation-8deg", "ozlem-v0"),
        default="elongation-8deg",
        help="First-visibility definition to use.",
    )
    parser.add_argument("--step-minutes", type=int, default=1)
    args = parser.parse_args()

    conjunction = parse_utc_datetime(args.conjunction)
    if args.method == "elongation-8deg":
        result = find_first_visibility_by_elongation_threshold(
            conjunction,
            coarse_step_minutes=max(1, args.step_minutes),
        )
    else:
        result = find_first_visibility_ozlem_v0(conjunction, step_minutes=args.step_minutes)

    if result is None:
        print("First visibility: not found in search window")
        return

    time_utc = result["time_utc"]
    print(f"First visibility: {time_utc:%Y-%m-%d %H:%M} UTC")
    print(f"Method: {args.method}")

    if args.method == "elongation-8deg":
        print(f"Elongation: {result['elongation_deg']:.5f} deg")
        print(f"Threshold: {result['threshold_deg']:.2f} deg")
    else:
        best = result["best_point"]
        print(f"Best point: lat {best['lat_deg']:.3f}, lon {best['lon_deg']:.3f}")
        print(f"V value: {best['V']:.3f}")
        print(f"Moon altitude: {best['moon_altitude_deg']:.3f} deg")
        print(f"Sun altitude: {best['sun_altitude_deg']:.3f} deg")
        print(f"DAZ: {best['daz_deg']:.3f} deg")
        print(f"Crescent width: {best['crescent_width_arcmin']:.3f} arcmin")


if __name__ == "__main__":
    main()
