import math

from src.parabola_boundary import build_parabola_sample_grid, section_triplet_to_parabola_samples


def mock_section():
    return {
        "index": 0,
        "time_utc": "mock",
        "lat2_deg": 10.0,
        "lon2_deg_360": 20.0,
        "lat0_deg": 0.0,
        "lon0_deg_360": 10.0,
        "lat1_deg": -10.0,
        "lon1_deg_360": 20.0,
    }


def test_section_triplet_to_parabola_samples_preserves_controls():
    samples = section_triplet_to_parabola_samples(mock_section(), samples=21)

    assert samples[0] == (20.0, 10.0)
    assert samples[len(samples) // 2] == (10.0, 0.0)
    assert samples[-1] == (20.0, -10.0)


def test_section_triplet_to_parabola_samples_count_changes():
    assert len(section_triplet_to_parabola_samples(mock_section(), samples=11)) == 11
    assert len(section_triplet_to_parabola_samples(mock_section(), samples=31)) == 31


def test_section_triplet_to_parabola_samples_are_finite_and_valid_latitudes():
    samples = section_triplet_to_parabola_samples(mock_section(), samples=21)

    for lon, lat in samples:
        assert math.isfinite(lon)
        assert math.isfinite(lat)
        assert -90.0 <= lat <= 90.0


def test_build_parabola_sample_grid_builds_rows():
    section = mock_section()
    grid = build_parabola_sample_grid([section, section], samples_per_section=21)

    assert len(grid) == 2
    assert grid[0]["section_index"] == 0
    assert len(grid[0]["samples"]) == 21
    assert grid[0]["upper"] == (20.0, 10.0)
    assert grid[0]["center"] == (10.0, 0.0)
    assert grid[0]["lower"] == (20.0, -10.0)
