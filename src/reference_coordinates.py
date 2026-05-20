"""Debug comparisons against Koordinat ve Harita reference coordinate rows."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pprint import pformat

from .astro_adapter import sun_moon_state
from .best_point import find_best_point
from .legacy_coordinates import compute_legacy_coordinates_for_time
from .visibility import normalized_angle_difference


JAN_2016_FIRST_VISIBILITY_REFERENCE = {
    "time_utc": "2016-01-10T14:21:36Z",
    "lat2_deg": 63.82821,
    "lat0_deg": 35.30903,
    "lat1_deg": 6.78984,
    "lon2_deg_360": 4.65355,
    "lon0_deg_360": 40.97273,
    "lon1_deg_360": 54.58847,
    "distant_deg": 8.00005,
    "moon_altitude_deg": 6.28465,
}


FEB_2016_FIRST_VISIBILITY_REFERENCE = {
    "time_utc": "2016-02-09T04:27:34Z",
    "lat2_deg": 63.85238,
    "lat0_deg": 32.26749,
    "lat1_deg": 0.68260,
    "lon2_deg_360": 176.22920,
    "lon0_deg_360": 198.03810,
    "lon1_deg_360": 207.33070,
    "distant_deg": 7.99996,
    "moon_altitude_deg": 6.31205,
}


REFERENCE_CASES = {
    "jan-2016": JAN_2016_FIRST_VISIBILITY_REFERENCE,
    "feb-2016": FEB_2016_FIRST_VISIBILITY_REFERENCE,
}


def lon360_to_180(lon: float) -> float:
    return ((lon + 180.0) % 360.0) - 180.0


def parse_utc_datetime(value: str) -> datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_reference_debug(reference: dict[str, float | str]) -> dict[str, object]:
    time_utc = parse_utc_datetime(str(reference["time_utc"]))
    computed_best = find_best_point(time_utc)
    state = sun_moon_state(time_utc)
    legacy_coordinates = compute_legacy_coordinates_for_time(time_utc)

    reference_with_normalized_lon = dict(reference)
    reference_with_normalized_lon["lon2_deg_180"] = lon360_to_180(
        float(reference["lon2_deg_360"])
    )
    reference_with_normalized_lon["lon0_deg_180"] = lon360_to_180(
        float(reference["lon0_deg_360"])
    )
    reference_with_normalized_lon["lon1_deg_180"] = lon360_to_180(
        float(reference["lon1_deg_360"])
    )

    best_diffs = {
        "best_lat_minus_lat0": float(computed_best["lat_deg"]) - float(reference["lat0_deg"]),
        "best_lon_minus_lon0": normalized_angle_difference(
            float(computed_best["lon_deg"]),
            float(reference_with_normalized_lon["lon0_deg_180"]),
        ),
        "elongation_minus_distant": float(state["elongation_deg"])
        - float(reference["distant_deg"]),
        "moon_altitude_minus_ref": float(computed_best["moon_altitude_deg"])
        - float(reference["moon_altitude_deg"]),
    }
    legacy_diffs = {
        "lat2": legacy_coordinates["lat2_deg"] - float(reference["lat2_deg"]),
        "lat0": legacy_coordinates["lat0_deg"] - float(reference["lat0_deg"]),
        "lat1": legacy_coordinates["lat1_deg"] - float(reference["lat1_deg"]),
        "lon2": normalized_angle_difference(
            legacy_coordinates["lon2_deg_360"],
            float(reference["lon2_deg_360"]),
        ),
        "lon0": normalized_angle_difference(
            legacy_coordinates["lon0_deg_360"],
            float(reference["lon0_deg_360"]),
        ),
        "lon1": normalized_angle_difference(
            legacy_coordinates["lon1_deg_360"],
            float(reference["lon1_deg_360"]),
        ),
        "moon_altitude": legacy_coordinates["moon_altitude_deg"]
        - float(reference["moon_altitude_deg"]),
    }

    return {
        "time_utc": time_utc,
        "computed_best": computed_best,
        "legacy_coordinates": legacy_coordinates,
        "computed_state": {
            "elongation_deg": float(state["elongation_deg"]),
            "crescent_width_arcmin": float(state["crescent_width_arcmin"]),
        },
        "reference": reference_with_normalized_lon,
        "diffs": {
            "best_point": best_diffs,
            "legacy_coordinates": legacy_diffs,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare computed best point with PDF reference coordinates.")
    parser.add_argument("--case", choices=sorted(REFERENCE_CASES), required=True)
    parser.add_argument("--dump", action="store_true", help="Print the full debug dictionary.")
    args = parser.parse_args()

    debug = compute_reference_debug(REFERENCE_CASES[args.case])
    best = debug["computed_best"]
    legacy = debug["legacy_coordinates"]
    reference = debug["reference"]
    state = debug["computed_state"]
    best_diffs = debug["diffs"]["best_point"]
    legacy_diffs = debug["diffs"]["legacy_coordinates"]

    print(f"Reference time: {debug['time_utc']:%Y-%m-%d %H:%M:%S} UTC")
    print(
        "Legacy computed coordinates: "
        f"lat2 {legacy['lat2_deg']:.5f}, lat0 {legacy['lat0_deg']:.5f}, "
        f"lat1 {legacy['lat1_deg']:.5f}, lon2 {legacy['lon2_deg_360']:.5f}, "
        f"lon0 {legacy['lon0_deg_360']:.5f}, lon1 {legacy['lon1_deg_360']:.5f}"
    )
    print(
        "PDF reference coordinates: "
        f"lat2 {reference['lat2_deg']:.5f}, lat0 {reference['lat0_deg']:.5f}, "
        f"lat1 {reference['lat1_deg']:.5f}, lon2 {reference['lon2_deg_360']:.5f}, "
        f"lon0 {reference['lon0_deg_360']:.5f}, lon1 {reference['lon1_deg_360']:.5f}"
    )
    print(
        "Legacy differences: "
        f"lat2 {legacy_diffs['lat2']:.5f}, lat0 {legacy_diffs['lat0']:.5f}, "
        f"lat1 {legacy_diffs['lat1']:.5f}, lon2 {legacy_diffs['lon2']:.5f}, "
        f"lon0 {legacy_diffs['lon0']:.5f}, lon1 {legacy_diffs['lon1']:.5f}"
    )
    print(f"Computed moon altitude Z: {legacy['moon_altitude_deg']:.5f} deg")
    print(f"PDF moon altitude: {reference['moon_altitude_deg']:.5f} deg")
    print(
        f"Computed best point: lat {best['lat_deg']:.5f}, lon {best['lon_deg']:.5f}"
    )
    print(
        f"Reference lat0/lon0: lat {reference['lat0_deg']:.5f}, "
        f"lon {reference['lon0_deg_180']:.5f}"
    )
    print(
        f"Best-point diff vs lat0/lon0: lat {best_diffs['best_lat_minus_lat0']:.5f} deg, "
        f"lon {best_diffs['best_lon_minus_lon0']:.5f} deg"
    )
    print(f"Computed elongation: {state['elongation_deg']:.5f} deg")
    print(f"Reference distant: {reference['distant_deg']:.5f} deg")

    if args.dump:
        print(pformat(debug))


if __name__ == "__main__":
    main()
