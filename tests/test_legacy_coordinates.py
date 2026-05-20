from src.reference_coordinates import (
    FEB_2016_FIRST_VISIBILITY_REFERENCE,
    JAN_2016_FIRST_VISIBILITY_REFERENCE,
    parse_utc_datetime,
)
from src.legacy_coordinates import compute_legacy_coordinates_for_time
from src.visibility import normalized_angle_difference


def assert_legacy_close(reference):
    computed = compute_legacy_coordinates_for_time(parse_utc_datetime(reference["time_utc"]))

    assert abs(computed["lat2_deg"] - reference["lat2_deg"]) <= 2.0
    assert abs(computed["lat0_deg"] - reference["lat0_deg"]) <= 2.0
    assert abs(computed["lat1_deg"] - reference["lat1_deg"]) <= 2.0
    assert abs(
        normalized_angle_difference(computed["lon2_deg_360"], reference["lon2_deg_360"])
    ) <= 3.0
    assert abs(
        normalized_angle_difference(computed["lon0_deg_360"], reference["lon0_deg_360"])
    ) <= 3.0
    assert abs(
        normalized_angle_difference(computed["lon1_deg_360"], reference["lon1_deg_360"])
    ) <= 3.0


def test_january_2016_legacy_coordinates_match_pdf_reference():
    assert_legacy_close(JAN_2016_FIRST_VISIBILITY_REFERENCE)


def test_february_2016_legacy_coordinates_match_pdf_reference():
    assert_legacy_close(FEB_2016_FIRST_VISIBILITY_REFERENCE)
