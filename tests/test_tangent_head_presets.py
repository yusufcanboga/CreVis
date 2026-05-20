import pytest

from src.tangent_head_presets import get_tangent_head_local_frame_preset


def test_get_conservative_preset():
    preset = get_tangent_head_local_frame_preset("conservative")

    assert preset["tangent_scale"] == pytest.approx(0.30)
    assert preset["nose_forward_scale"] == pytest.approx(0.25)
    assert preset["center_pull"] == pytest.approx(0.20)
    assert preset["max_radius_factor"] == pytest.approx(1.8)
    assert preset["samples"] == 64


def test_get_default_and_stronger_nose_presets():
    default = get_tangent_head_local_frame_preset("default")
    stronger = get_tangent_head_local_frame_preset("stronger_nose")

    assert default["tangent_scale"] == pytest.approx(0.42)
    assert stronger["tangent_scale"] == pytest.approx(0.55)
    assert stronger["nose_forward_scale"] > default["nose_forward_scale"]


def test_unknown_preset_raises_value_error():
    with pytest.raises(ValueError):
        get_tangent_head_local_frame_preset("nope")


def test_preset_copy_is_mutation_safe():
    preset = get_tangent_head_local_frame_preset("conservative")
    preset["tangent_scale"] = 9.0

    fresh = get_tangent_head_local_frame_preset("conservative")
    assert fresh["tangent_scale"] == pytest.approx(0.30)
