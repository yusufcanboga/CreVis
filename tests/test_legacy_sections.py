from datetime import datetime, timezone

from src.legacy_sections import build_legacy_sections
from src.visibility import normalized_angle_difference


JAN_2016_SECTION_REFERENCES = [
    {
        "time_utc": datetime(2016, 1, 10, 14, 21, 36, tzinfo=timezone.utc),
        "distant_deg": 8.00005,
        "moon_altitude_deg": 6.28465,
        "lat2_deg": 63.82821,
        "lat0_deg": 35.30903,
        "lat1_deg": 6.78984,
        "lon2_deg_360": 4.65355,
        "lon0_deg_360": 40.97273,
        "lon1_deg_360": 54.58847,
    },
    {
        "time_utc": datetime(2016, 1, 10, 18, 0, 0, tzinfo=timezone.utc),
        "distant_deg": 9.64524,
        "moon_altitude_deg": 7.90941,
        "lat2_deg": 66.84678,
        "lat0_deg": 27.92215,
        "lat1_deg": -11.00248,
        "lon2_deg_360": 297.31940,
        "lon0_deg_360": 350.55564,
        "lon1_deg_360": 7.26739,
    },
    {
        "time_utc": datetime(2016, 1, 11, 0, 0, 0, tzinfo=timezone.utc),
        "distant_deg": 12.54522,
        "moon_altitude_deg": 10.79064,
        "lat2_deg": 68.33729,
        "lat0_deg": 20.21275,
        "lat1_deg": -27.91180,
        "lon2_deg_360": 195.80932,
        "lon0_deg_360": 264.32550,
        "lon1_deg_360": 285.22834,
    },
]


FEB_2016_SECTION_0_REFERENCE = {
    "time_utc": datetime(2016, 2, 9, 4, 27, 34, tzinfo=timezone.utc),
    "distant_deg": 7.99996,
    "moon_altitude_deg": 6.31205,
    "lat2_deg": 63.85238,
    "lat0_deg": 32.26749,
    "lat1_deg": 0.68260,
    "lon2_deg_360": 176.22920,
    "lon0_deg_360": 198.03810,
    "lon1_deg_360": 207.33070,
}


def assert_section_close(actual, expected):
    assert abs((actual["time_utc"] - expected["time_utc"]).total_seconds()) <= 60
    assert abs(actual["distant_deg"] - expected["distant_deg"]) <= 0.05
    assert abs(actual["moon_altitude_deg"] - expected["moon_altitude_deg"]) <= 0.05
    for key in ("lat2_deg", "lat0_deg", "lat1_deg"):
        assert abs(actual[key] - expected[key]) <= 0.5
    for key in ("lon2_deg_360", "lon0_deg_360", "lon1_deg_360"):
        assert abs(normalized_angle_difference(actual[key], expected[key])) <= 0.7


def test_january_2016_first_three_legacy_sections_match_pdf_reference():
    sections = build_legacy_sections(datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc))

    for actual, expected in zip(sections[:3], JAN_2016_SECTION_REFERENCES):
        assert_section_close(actual, expected)


def test_february_2016_first_legacy_section_matches_pdf_reference():
    sections = build_legacy_sections(datetime(2016, 2, 8, 14, 39, tzinfo=timezone.utc))

    assert_section_close(sections[0], FEB_2016_SECTION_0_REFERENCE)
