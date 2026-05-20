from datetime import datetime, timezone

from src.dense_legacy_sections import build_dense_legacy_sections
from src.reference_first_visibility import find_first_visibility_by_elongation_threshold


def test_january_dense_legacy_sections_count_and_first_time():
    conjunction = datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc)
    sections = build_dense_legacy_sections(
        conjunction,
        interval_minutes=60,
        duration_hours=30,
    )
    first = find_first_visibility_by_elongation_threshold(conjunction)

    assert len(sections) >= 30
    assert sections[0]["time_utc"] == first["time_utc"]


def test_january_dense_legacy_sections_distant_generally_increases():
    sections = build_dense_legacy_sections(
        datetime(2016, 1, 10, 1, 31, tzinfo=timezone.utc),
        interval_minutes=60,
        duration_hours=30,
    )
    distances = [section["distant_deg"] for section in sections]

    assert distances[-1] > distances[0]
    assert sum(
        1 for previous, current in zip(distances, distances[1:]) if current >= previous
    ) >= len(distances) - 2
