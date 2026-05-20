import math

from src.smooth_boundary import catmull_rom_chain, densify_polyline


def test_catmull_rom_two_points_linear_densify():
    output = catmull_rom_chain([(0.0, 0.0), (10.0, 10.0)], samples_per_segment=5)

    assert output[0] == (0.0, 0.0)
    assert output[-1] == (10.0, 10.0)
    assert len(output) == 6


def test_catmull_rom_preserves_first_and_last_points():
    points = [(0.0, 0.0), (5.0, 10.0), (10.0, 0.0)]
    output = catmull_rom_chain(points, samples_per_segment=6)

    assert output[0] == points[0]
    assert output[-1] == points[-1]


def test_samples_per_segment_increases_output_count():
    points = [(0.0, 0.0), (5.0, 10.0), (10.0, 0.0)]

    assert len(densify_polyline(points, 12)) > len(densify_polyline(points, 3))


def test_catmull_rom_outputs_finite_latitudes_in_range():
    points = [(0.0, -80.0), (10.0, 85.0), (20.0, -85.0), (30.0, 80.0)]
    output = catmull_rom_chain(points, samples_per_segment=8)

    for lon, lat in output:
        assert math.isfinite(lon)
        assert math.isfinite(lat)
        assert -90.0 <= lat <= 90.0
