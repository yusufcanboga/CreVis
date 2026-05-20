import pytest

from src.reference_coordinates import (
    JAN_2016_FIRST_VISIBILITY_REFERENCE,
    compute_reference_debug,
    lon360_to_180,
)


def test_lon360_to_180():
    assert lon360_to_180(297.31940) == pytest.approx(-62.68060)


def test_january_reference_debug_runs():
    debug = compute_reference_debug(JAN_2016_FIRST_VISIBILITY_REFERENCE)

    assert "computed_best" in debug
    assert "diffs" in debug


def test_january_computed_elongation_matches_reference_distant():
    debug = compute_reference_debug(JAN_2016_FIRST_VISIBILITY_REFERENCE)

    diff = debug["diffs"]["best_point"]["elongation_minus_distant"]
    assert abs(diff) <= 0.05
