from datetime import datetime, timezone

from src.reference_first_visibility import find_first_visibility_by_elongation_threshold


def minutes_from_reference(actual, reference):
    return abs((actual - reference).total_seconds()) / 60.0


def test_january_2016_elongation_8deg_reference_time():
    result = find_first_visibility_by_elongation_threshold(
        datetime(2016, 1, 10, 1, 31, 0, tzinfo=timezone.utc)
    )

    assert result is not None
    reference = datetime(2016, 1, 10, 14, 21, 36, tzinfo=timezone.utc)
    assert minutes_from_reference(result["time_utc"], reference) <= 20


def test_february_2016_elongation_8deg_reference_time():
    result = find_first_visibility_by_elongation_threshold(
        datetime(2016, 2, 8, 14, 39, 0, tzinfo=timezone.utc)
    )

    assert result is not None
    reference = datetime(2016, 2, 9, 4, 28, 0, tzinfo=timezone.utc)
    assert minutes_from_reference(result["time_utc"], reference) <= 20
