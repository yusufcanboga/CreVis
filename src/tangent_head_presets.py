"""Parameter presets for tangent-head local-frame visual comparisons."""

from __future__ import annotations


TANGENT_HEAD_LOCAL_FRAME_PRESETS = {
    "conservative": {
        "tangent_scale": 0.30,
        "nose_forward_scale": 0.25,
        "center_pull": 0.20,
        "max_radius_factor": 1.8,
        "samples": 64,
    },
    "default": {
        "tangent_scale": 0.42,
        "nose_forward_scale": 0.35,
        "center_pull": 0.15,
        "max_radius_factor": 1.8,
        "samples": 64,
    },
    "stronger_nose": {
        "tangent_scale": 0.55,
        "nose_forward_scale": 0.45,
        "center_pull": 0.10,
        "max_radius_factor": 1.8,
        "samples": 64,
    },
}


def get_tangent_head_local_frame_preset(name: str) -> dict[str, float | int]:
    """Return a copy of a tangent-head local-frame preset."""

    if name not in TANGENT_HEAD_LOCAL_FRAME_PRESETS:
        raise ValueError(f"Unknown tangent-head local-frame preset: {name}")
    return dict(TANGENT_HEAD_LOCAL_FRAME_PRESETS[name])
