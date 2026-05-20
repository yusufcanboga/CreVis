import math

from src.ozlem_criterion import is_visible, tan_deg, visibility_value


def test_tan_deg_uses_degrees():
    assert tan_deg(45.0) == pytest_approx(1.0)


def test_visibility_value_formula():
    value = visibility_value(2.5, -5.0, 0.5)
    expected = -0.28 / math.tan(math.radians(4.0)) + 5.0 + 6.0 * math.sqrt(0.5) - 4.9
    assert value == pytest_approx(expected)


def test_is_visible_threshold():
    assert is_visible(0.0)
    assert is_visible(0.1)
    assert not is_visible(-0.1)


def pytest_approx(value):
    import pytest

    return pytest.approx(value, rel=1e-12, abs=1e-12)
